"""Search, menus, cart, preview/place/track/cancel through the HTTP routes.

Uses a tiny hand-made menu so every expected number is visible here.
The user is at the Bengaluru city centre (12.9716, 77.5946).
"""

from datetime import timedelta

import pytest
from sqlalchemy import select

from app.models import Confirmation, Dish, Restaurant, utcnow

CENTRE = (12.9716, 77.5946)


# Make a test restaurant.
def restaurant(id, *, city="Bengaluru", north_km=0.0, is_open=True, cuisine="Chinese",
               rating=4.0, price_band=2):
    return Restaurant(
        id=id, name=f"Place {id}", city=city, cuisine=cuisine, description="Food.",
        lat=CENTRE[0] + north_km / 111.2, lng=CENTRE[1], rating=rating,
        open_hours="10:00-23:00", is_open=is_open, price_band=price_band,
    )


# Make a test dish.
def dish(id, restaurant_id, *, price=100, prep=10, veg_type="veg", spice=1):
    return Dish(
        id=id, restaurant_id=restaurant_id, name=f"Dish {id}", veg_type=veg_type,
        jain_friendly=False, spice_level=spice, allergens=[], price=price,
        prep_minutes=prep, rating=4.0,
    )


# Test food, added before each test.
@pytest.fixture(autouse=True)
def menu(session):
    session.add_all([
        restaurant("R1", rating=4.5),                      # open, next door
        restaurant("R2", north_km=10, cuisine="Biryani"),  # open, 24 minutes away
        restaurant("R3", is_open=False),                   # closed
        restaurant("R4", city="Mumbai"),                   # another city
    ])
    session.add_all([
        dish("D1", "R1", price=200, spice=4), dish("D2", "R1", price=350, veg_type="nonveg"),
        dish("D3", "R2", price=150, prep=30), dish("D4", "R3"), dish("D5", "R4"),
    ])
    session.commit()


# Make a test user.
def new_user(client, **profile) -> dict:
    body = {"diet": "nonveg", "city": "Bengaluru", "budget": 500, **profile}
    token = client.post("/api/eval/token", json=body).json()["token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def auth(client):
    return new_user(client)


def add(client, auth, dish_id="D1", quantity=1, **extra):
    return client.post("/api/cart/items", headers=auth,
                       json={"dish_id": dish_id, "quantity": quantity, **extra})


def preview(client, auth) -> str:
    response = client.post("/api/orders/preview", headers=auth)
    assert response.status_code == 200, response.text
    return response.json()["confirmation_id"]


def place(client, auth, confirmation_id):
    return client.post("/api/orders", headers=auth, json={"confirmation_id": confirmation_id})


def order(client, auth) -> int:
    add(client, auth)
    return place(client, auth, preview(client, auth)).json()["id"]


def ids(response) -> list[str]:
    assert response.status_code == 200, response.text
    return [row["id"] for row in response.json()]


# --- search and menus ---

# Each filter gives the right places.
@pytest.mark.parametrize("query, expected", [
    ("", ["R1", "R2", "R3"]),              # own city only, open ones first
    ("?open_only=true", ["R1", "R2"]),
    ("?cuisine=biryani", ["R2"]),
    ("?min_rating=4.2", ["R1"]),
    ("?max_eta=20&open_only=true", ["R1"]),
    ("?max_price=160&open_only=true", ["R2"]),
    ("?veg=true&min_spice=3", ["R1"]),
    ("?max_price=160&max_eta=20&open_only=true", []),  # one dish must meet both
])
def test_search_filters(client, auth, query, expected):
    assert ids(client.get(f"/api/restaurants{query}", headers=auth)) == expected


def test_search_reports_delivery_eta(client, auth):
    results = client.get("/api/restaurants?open_only=true", headers=auth).json()
    assert [r["eta_minutes"] for r in results] == [10, 54]  # prep + 2.4 min per km


def test_menu_filters_and_eta(client, auth):
    menu = client.get("/api/restaurants/R1/menu?veg=true", headers=auth).json()
    assert [d["id"] for d in menu["dishes"]] == ["D1"]
    assert menu["dishes"][0]["eta_minutes"] == 10
    assert menu["description"] == "Food."
    assert client.get("/api/restaurants/R99/menu", headers=auth).status_code == 404


# --- cart ---

def test_add_accumulates_and_set_replaces_or_removes(client, auth):
    add(client, auth, quantity=1)
    assert add(client, auth, quantity=2).json()["items"][0]["quantity"] == 3
    assert add(client, auth, quantity=2, mode="set").json()["total"] == 400

    empty = add(client, auth, quantity=0, mode="set").json()

    assert (empty["items"], empty["total"], empty["restaurant_id"]) == ([], 0, None)


# No mixing restaurants.
def test_cart_holds_one_restaurant_unless_replaced(client, auth):
    add(client, auth, "D1")
    refused = add(client, auth, "D3")
    assert (refused.status_code, refused.json()["code"]) == (409, "other_restaurant")

    replaced = add(client, auth, "D3", replace_cart=True).json()

    assert [i["dish_id"] for i in replaced["items"]] == ["D3"]


@pytest.mark.parametrize("dish_id, code", [
    ("D4", "restaurant_closed"), ("D5", "not_deliverable"), ("D999", "dish_not_found"),
])
def test_what_cannot_be_added(client, auth, dish_id, code):
    assert add(client, auth, dish_id).json()["code"] == code


@pytest.mark.parametrize("quantity, mode", [(0, "add"), (-1, "set"), (51, "add")])
def test_bad_quantities(client, auth, quantity, mode):
    assert add(client, auth, quantity=quantity, mode=mode).status_code == 422


def test_quantity_limit_counts_what_is_already_there(client, auth):
    add(client, auth, quantity=40)
    assert add(client, auth, quantity=20).json()["code"] == "too_many"


# --- preview and place ---

def test_order_happy_path_copies_prices_and_empties_cart(client, auth):
    add(client, auth, quantity=2)

    response = place(client, auth, preview(client, auth))

    assert response.status_code == 201, response.text
    placed = response.json()
    assert (placed["status"], placed["total"], placed["eta_minutes"]) == ("PLACED", 400, 10)
    assert placed["items"] == [
        {"dish_id": "D1", "name": "Dish D1", "unit_price": 200, "quantity": 2}]
    assert client.get("/api/cart", headers=auth).json()["items"] == []


# A fake approval id fails.
@pytest.mark.parametrize("confirmation_id", ["", "made-up"])
def test_no_order_without_a_real_confirmation(client, auth, confirmation_id):
    add(client, auth)
    assert place(client, auth, confirmation_id).status_code in (409, 422)
    assert client.get("/api/orders", headers=auth).json() == []


def test_empty_cart_cannot_be_previewed(client, auth):
    assert client.post("/api/orders/preview", headers=auth).json()["code"] == "cart_empty"


# An approval cannot be reused.
def test_confirmation_works_once(client, auth):
    add(client, auth)
    confirmation_id = preview(client, auth)
    assert place(client, auth, confirmation_id).status_code == 201
    add(client, auth)  # same cart again
    assert place(client, auth, confirmation_id).json()["code"] == "confirmation_used"


def test_placing_cancels_the_other_open_confirmations(client, auth):
    add(client, auth)
    spare, used = preview(client, auth), preview(client, auth)
    place(client, auth, used)
    add(client, auth)
    assert place(client, auth, spare).json()["code"] == "confirmation_used"


# An approval times out.
def test_confirmation_expires(client, auth, session):
    add(client, auth)
    confirmation_id = preview(client, auth)
    row = session.scalars(select(Confirmation)).one()
    assert timedelta(minutes=4) < row.expires_at - utcnow() <= timedelta(minutes=5)
    row.expires_at = utcnow() - timedelta(seconds=1)
    session.commit()

    assert place(client, auth, confirmation_id).json()["code"] == "confirmation_expired"


# Changing anything cancels the approval.
@pytest.mark.parametrize("change", ["quantity", "price", "address"])
def test_confirmation_is_bound_to_what_was_previewed(client, auth, session, change):
    add(client, auth)
    confirmation_id = preview(client, auth)
    if change == "quantity":
        add(client, auth)
    elif change == "price":
        session.get(Dish, "D1").price = 999
        session.commit()
    else:
        client.patch("/api/profile", headers=auth, json={"address": "Somewhere else"})

    assert place(client, auth, confirmation_id).json()["code"] == "cart_changed"


def test_restaurant_closing_after_preview_blocks_the_order(client, auth, session):
    add(client, auth)
    confirmation_id = preview(client, auth)
    session.get(Restaurant, "R1").is_open = False
    session.commit()

    assert place(client, auth, confirmation_id).json()["code"] == "restaurant_closed"
    assert client.post("/api/orders/preview", headers=auth).json()["code"] == "restaurant_closed"


# --- isolation ---

# Users are kept apart.
def test_users_cannot_see_or_use_each_others_things(client, auth):
    other = new_user(client)
    add(client, auth)
    confirmation_id = preview(client, auth)

    assert client.get("/api/cart", headers=other).json()["items"] == []
    add(client, other)
    assert place(client, other, confirmation_id).json()["code"] == "confirmation_invalid"

    order_id = place(client, auth, confirmation_id).json()["id"]
    assert client.get(f"/api/orders/{order_id}", headers=other).status_code == 404
    assert client.post(f"/api/orders/{order_id}/cancel", headers=other).status_code == 404
    assert client.post(f"/api/orders/{order_id}/advance", headers=other).status_code == 404
    assert client.get("/api/orders", headers=other).json() == []


def test_commerce_needs_a_token(client):
    for method, path in [("get", "/api/restaurants"), ("get", "/api/cart"),
                         ("post", "/api/orders/preview"), ("get", "/api/orders/1")]:
        assert getattr(client, method)(path).status_code == 401


# --- lifecycle ---

# An order goes through every step.
def test_advance_walks_the_whole_lifecycle(client, auth):
    order_id = order(client, auth)
    seen = [client.post(f"/api/orders/{order_id}/advance", headers=auth).json()["status"]
            for _ in range(4)]
    assert seen == ["ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]
    again = client.post(f"/api/orders/{order_id}/advance", headers=auth)
    assert again.json()["code"] == "order_finished"


# Cancel only early.
@pytest.mark.parametrize("steps, allowed", [(0, True), (1, True), (2, False), (4, False)])
def test_cancel_only_before_cooking(client, auth, steps, allowed):
    order_id = order(client, auth)
    for _ in range(steps):
        client.post(f"/api/orders/{order_id}/advance", headers=auth)

    response = client.post(f"/api/orders/{order_id}/cancel", headers=auth)

    assert response.status_code == (200 if allowed else 409)
    if allowed:
        assert response.json()["status"] == "CANCELLED"


def test_simulator_moves_only_orders_that_have_waited(client, auth, session):
    from app.services.simulator import advance_due_orders

    order_id = order(client, auth)
    assert advance_due_orders(session, step=timedelta(minutes=1)) == 0
    assert advance_due_orders(session, step=timedelta(0)) == 1
    assert client.get(f"/api/orders/{order_id}", headers=auth).json()["status"] == "ACCEPTED"


def test_clear_cart(client, auth):
    add(client, auth)
    assert client.delete("/api/cart", headers=auth).json()["items"] == []


# Search by dish name.
@pytest.mark.parametrize("query, expected", [
    ("?dish=d3", ["R2"]), ("?dish=Dish D1", ["R1"]), ("?dish=biryani", []),
])
def test_search_by_dish_name(client, auth, query, expected):
    assert ids(client.get(f"/api/restaurants{query}", headers=auth)) == expected


def test_cart_from_the_old_city_cannot_be_ordered(client, auth):
    client.post("/api/cart/items", headers=auth, json={"dish_id": "D1"})
    client.patch("/api/profile", headers=auth, json={"city": "Mumbai"})

    cart = client.get("/api/cart", headers=auth).json()
    assert cart["eta_minutes"] is None
    assert any("cannot deliver to Mumbai" in warning for warning in cart["warnings"])
    assert client.post("/api/orders/preview", headers=auth).json()["code"] == "not_deliverable"


def test_reorder_refills_the_cart_but_places_nothing(client, auth):
    client.post("/api/cart/items", headers=auth, json={"dish_id": "D1", "quantity": 2})
    preview = client.post("/api/orders/preview", headers=auth).json()
    order = client.post("/api/orders", headers=auth,
                        json={"confirmation_id": preview["confirmation_id"]}).json()

    cart = client.post(f"/api/orders/{order['id']}/reorder", headers=auth).json()

    assert cart["total"] == 400 and len(client.get("/api/orders", headers=auth).json()) == 1
    # A second time the cart is not empty, so it asks instead of overwriting.
    again = client.post(f"/api/orders/{order['id']}/reorder", headers=auth).json()
    assert again["code"] == "cart_not_empty"
    # Somebody else's order cannot be copied.
    assert client.post(f"/api/orders/{order['id']}/reorder",
                       headers=new_user(client)).status_code == 404


@pytest.mark.parametrize("query, found", [
    ("cuisine=Indian", {"R6"}),                  # covers North and South Indian
    ("dish=jain food", {"R6"}),                  # a diet, not a name
    ("dish=gluten free", {"R1", "R2"}),          # an allergen to leave out, not a name
    ("dish=gluten-free jain dishes", set()),
])
def test_searching_by_diet_words_finds_food_not_names(client, session, query, found):
    session.add(restaurant("R6", cuisine="South Indian"))
    session.add(Dish(id="D6", restaurant_id="R6", name="Curd Rice", veg_type="veg", jain_friendly=True,
                     spice_level=1, allergens=["gluten"], price=100, prep_minutes=10, rating=4.0))
    session.commit()
    headers = new_user(client)

    results = client.get(f"/api/restaurants?{query}&open_only=true", headers=headers).json()

    assert {r["id"] for r in results} == found
