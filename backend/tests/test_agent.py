"""The agent through POST /api/chat, with a scripted model in place of a real LLM.

The script plays a model that may behave badly: what matters is what the code allows.
"""

import json

import pytest
from sqlalchemy import select

from app.agent.llm import LLMReply, ToolCall
from app.models import Confirmation, Dish, Order, Restaurant, User


# A pretend AI that says what the test tells it.
class FakeLLM:
    def __init__(self):
        self.script = []  # each item: a str (final text) or [(tool name, arguments), ...]
        self.requests = []

    async def stream(self, messages, tools):
        self.requests.append((messages, tools))
        step = self.script.pop(0)
        if isinstance(step, str):
            yield step
            yield LLMReply(text=step)
        else:
            yield LLMReply(tool_calls=[
                ToolCall(f"call{len(self.requests)}_{i}", name, json.dumps(args))
                for i, (name, args) in enumerate(step)])


@pytest.fixture(autouse=True)
def menu(session):
    session.add(Restaurant(
        id="R1", name="Test Kitchen", city="Bengaluru", cuisine="Chinese", description="Food.",
        lat=12.9716, lng=77.5946, rating=4.0, open_hours="10:00-23:00", is_open=True,
        price_band=2))

    def dish(id, price, allergens=()):
        return Dish(id=id, restaurant_id="R1", name=f"Dish {id}", veg_type="veg",
                    jain_friendly=True, spice_level=3, allergens=list(allergens), price=price,
                    prep_minutes=10, rating=4.0)

    session.add_all([dish("D1", 200), dish("D2", 250, ["peanut"])])
    session.commit()


@pytest.fixture
def llm(client):
    client.app.state.llm = FakeLLM()
    return client.app.state.llm


@pytest.fixture
def auth(client):
    body = {"diet": "veg", "city": "Bengaluru", "budget": 500}
    token = client.post("/api/eval/token", json=body).json()["token"]
    return {"Authorization": f"Bearer {token}"}


def say(client, auth, message) -> list[dict]:
    response = client.post("/api/chat", headers=auth, json={"message": message})
    assert response.status_code == 200, response.text
    return [json.loads(line[6:]) for line in response.text.splitlines()
            if line.startswith("data: ")]


def reply(events) -> str:
    return next(e["text"] for e in events if e["type"] == "reply")


def tool_names(events) -> list[str]:
    return [e["name"] for e in events if e["type"] == "tool_call"]


def orders(session) -> list[Order]:
    session.expire_all()
    return list(session.scalars(select(Order)))


def order_a_dish(llm, client, auth, quantity=1):
    llm.script = [[("add_to_cart", {"dish_id": "D1", "quantity": quantity})],
                  [("preview_order", {})]]
    return say(client, auth, "order dish D1")


# No yes, no order.
def test_preview_is_shown_and_nothing_is_placed_without_yes(client, llm, auth, session):
    events = order_a_dish(llm, client, auth)

    assert tool_names(events) == ["add_to_cart", "preview_order"]
    assert "Dish D1" in reply(events) and "200" in reply(events) and "yes" in reply(events)
    assert orders(session) == []


# Yes places it, without the AI.
def test_yes_places_the_order_without_asking_the_model(client, llm, auth, session):
    order_a_dish(llm, client, auth)

    events = say(client, auth, "yes")

    assert tool_names(events) == ["place_order"]
    assert len(llm.requests) == 2  # only the two calls from the first turn
    assert [o.total for o in orders(session)] == [200]
    assert "placed" in reply(events).lower()


# The AI cannot order by itself.
def test_the_model_never_gets_place_order_or_the_confirmation_id(client, llm, auth, session):
    order_a_dish(llm, client, auth)
    llm.script = [[("place_order", {"confirmation_id": "guess"})], "done"]

    events = say(client, auth, "what is in it?")

    for messages, tools in llm.requests:
        assert "place_order" not in [t["function"]["name"] for t in tools]
        real_id = session.scalars(select(Confirmation.id)).one()
        assert real_id not in json.dumps(messages)
    assert [e["ok"] for e in events if e["type"] == "tool_result"] == [False]
    assert orders(session) == []


def test_any_other_message_cancels_the_pending_confirmation(client, llm, auth, session):
    order_a_dish(llm, client, auth)
    llm.script = ["It is quite spicy."]
    say(client, auth, "is it spicy?")
    llm.script = ["Which order do you mean?"]

    say(client, auth, "yes")

    assert orders(session) == []


def test_no_keeps_the_cart(client, llm, auth, session):
    order_a_dish(llm, client, auth)

    events = say(client, auth, "no")

    assert "cart" in reply(events)
    assert client.get("/api/cart", headers=auth).json()["total"] == 200
    assert orders(session) == []


# Big order: two yeses.
def test_above_2000_needs_yes_twice(client, llm, auth, session):
    order_a_dish(llm, client, auth, quantity=11)

    first = say(client, auth, "yes")
    assert orders(session) == [] and "2,000" in reply(first)

    say(client, auth, "yes")
    assert [o.total for o in orders(session)] == [2200]


# Unclear request gets a question.
@pytest.mark.parametrize("message", ["something nice", "make it two"])
def test_code_asks_instead_of_calling_the_model(client, llm, auth, message):
    events = say(client, auth, message)

    assert reply(events).endswith("?")
    assert llm.requests == [] and tool_names(events) == []


def test_stated_allergy_is_saved_before_the_model_acts(client, llm, auth, session):
    llm.script = [[("add_to_cart", {"dish_id": "D2"})], "That has peanuts, so I skipped it."]

    events = say(client, auth, "order dish D2, no peanuts")

    assert session.scalars(select(User)).one().allergens == ["peanut"]
    assert [e["ok"] for e in events if e["type"] == "tool_result"] == [False]
    assert any("peanut" in e["text"] for e in events if e["type"] == "notice")


def test_over_the_stated_budget_is_called_out(client, llm, auth):
    llm.script = [[("add_to_cart", {"dish_id": "D1"})], [("preview_order", {})]]

    events = say(client, auth, "order something spicy under 150")

    assert "over the ₹150" in reply(events)


def test_buttons_leave_out_dishes_over_the_stated_time_and_price(client, llm, auth, session):
    def dish(id, price, prep):
        return Dish(id=id, restaurant_id="R1", name=f"Dish {id}", veg_type="veg",
                    jain_friendly=True, spice_level=3, allergens=[], price=price,
                    prep_minutes=prep, rating=4.0)

    session.add_all([dish("D4", 100, 60), dish("D5", 100, 10)])
    session.commit()
    llm.script = [[("get_menu", {"restaurant_id": "R1"})],
                  [("show_choices", {"dish_ids": ["D1", "D4", "D5"]})]]

    events = say(client, auth, "I want noodles under 150 in 30 minutes")

    [options] = [e["options"] for e in events if e["type"] == "options"]
    assert [o["dish_id"] for o in options] == ["D5"]  # D1 costs too much, D4 is too slow


def test_a_bill_slower_than_the_stated_time_is_called_out(client, llm, auth):
    llm.script = [[("add_to_cart", {"dish_id": "D1"})], [("preview_order", {})]]

    events = say(client, auth, "order dish D1 in 5 minutes")

    assert "longer than the 5 minutes" in reply(events)


def test_a_model_stuck_in_a_loop_is_stopped(client, llm, auth):
    llm.script = [[("view_cart", {})]] * 20

    events = say(client, auth, "show me dosas")

    assert len(llm.requests) == 8
    assert reply(events)


def test_chat_needs_a_token_and_a_configured_model(client, auth):
    assert client.post("/api/chat", json={"message": "hi"}).status_code == 401
    client.app.state.llm = None
    response = client.post("/api/chat", headers=auth, json={"message": "hi"})
    assert response.status_code == 503


def test_web_page_is_served(client):
    assert "Twiggy Genie" in client.get("/").text
    assert client.get("/static/app.js").status_code == 200


# The preview always appears.
def test_code_shows_the_preview_when_the_model_forgets(client, llm, auth, session):
    llm.script = [[("add_to_cart", {"dish_id": "D1"})], "Added it. Shall I show the preview?"]

    events = say(client, auth, "order dish D1")

    assert tool_names(events) == ["add_to_cart", "preview_order"]
    assert "Reply yes" in reply(events)
    say(client, auth, "yes")
    assert [o.total for o in orders(session)] == [200]


# After yes or no, the AI must know what happened.
@pytest.mark.parametrize("answer, expected", [("yes", "is placed"), ("no", "not placed")])
def test_the_model_remembers_how_a_preview_ended(client, llm, auth, answer, expected):
    order_a_dish(llm, client, auth)
    say(client, auth, answer)
    llm.script = ["Sure."]

    say(client, auth, "cancel it")

    seen = llm.requests[-1][0]
    assert any(m["role"] == "assistant" and expected in (m["content"] or "") for m in seen)
    assert any(m["role"] == "user" and m["content"] == answer for m in seen)


# Gemini's signature on a tool call must come back with the next request.
def test_extra_tool_call_data_is_sent_back(client, llm, auth):
    class Signed(FakeLLM):
        async def stream(self, messages, tools):
            async for piece in super().stream(messages, tools):
                if isinstance(piece, LLMReply):
                    for call in piece.tool_calls:
                        call.extra = {"extra_content": {"google": {"thought_signature": "sig"}}}
                yield piece

    client.app.state.llm = signed = Signed()
    signed.script = [[("view_cart", {})], "Done."]

    say(client, auth, "show my cart")

    sent = next(m for m in signed.requests[-1][0] if m.get("tool_calls"))
    assert sent["tool_calls"][0]["extra_content"]["google"]["thought_signature"] == "sig"


def test_asking_for_suggestions_never_fills_the_cart(client, llm, auth, session):
    llm.script = [[("add_to_cart", {"dish_id": "D1"})], "1. A  2. B  3. C. Which one?"]

    events = say(client, auth, "suggest some food")

    assert "Which one?" in reply(events)
    offered = {tool["function"]["name"] for tool in llm.requests[0][1]}
    assert "get_menu" in offered and not offered & {"add_to_cart", "preview_order"}
    assert "exactly three" in llm.requests[0][0][0]["content"]
    assert client.get("/api/cart", headers=auth).json()["items"] == []


def test_a_wanted_dish_becomes_buttons_and_a_tap_shows_the_bill(client, llm, auth, session):
    llm.script = [[("get_menu", {"restaurant_id": "R1"})],
                  [("show_choices", {"dish_ids": ["D1", "NOPE"]})]]

    events = say(client, auth, "I want noodles")

    [options] = [e["options"] for e in events if e["type"] == "options"]
    assert [o["dish_id"] for o in options] == ["D1"]  # made-up ids are dropped
    assert options[0]["max_quantity"] == 2  # budget 500, price 200

    response = client.post("/api/chat", headers=auth, json={
        "message": "2 x Dish D1", "choice": {"dish_id": "D1", "quantity": 2}})

    assert "preview_order" in response.text and "Reply yes" in response.text
    assert client.get("/api/cart", headers=auth).json()["total"] == 400
    assert orders(session) == []


def test_a_tap_from_another_restaurant_asks_before_emptying_the_cart(client, llm, auth, session):
    session.add(Restaurant(
        id="R2", name="Other Kitchen", city="Bengaluru", cuisine="Chinese", description="Food.",
        lat=12.9716, lng=77.5946, rating=4.0, open_hours="10:00-23:00", is_open=True, price_band=2))
    session.add(Dish(id="D3", restaurant_id="R2", name="Dish D3", veg_type="veg", jain_friendly=True,
                     spice_level=1, allergens=[], price=100, prep_minutes=10, rating=4.0))
    session.commit()

    def tap(dish_id, **extra):
        return client.post("/api/chat", headers=auth, json={
            "message": "add it", "choice": {"dish_id": dish_id, "quantity": 1, **extra}}).text

    def in_cart():
        return [item["dish_id"] for item in client.get("/api/cart", headers=auth).json()["items"]]

    tap("D1")
    asked = tap("D3")

    assert "replace_cart" in asked and "another restaurant" in asked
    assert in_cart() == ["D1"]  # nothing was thrown away
    tap("D3", replace=True)
    assert in_cart() == ["D3"]


def test_the_model_is_reminded_once_to_show_buttons(client, llm, auth):
    llm.script = [[("get_menu", {"restaurant_id": "R1"})], "Here are some dishes.",
                  [("show_choices", {"dish_ids": ["D1"]})]]

    events = say(client, auth, "I want noodles")

    assert any(event["type"] == "options" for event in events)


def test_a_search_that_finds_nothing_says_why(client, llm, auth):
    llm.script = [[("view_cart", {})]] * 20

    assert "under ₹500" in reply(say(client, auth, "I want noodles"))


def test_order_my_usual_shows_the_bill_without_asking_the_model(client, llm, auth, session):
    order_a_dish(llm, client, auth)
    say(client, auth, "yes")
    llm.script = []

    events = say(client, auth, "order my usual")

    assert "Dish D1" in reply(events) and "Reply yes" in reply(events)
    assert len(orders(session)) == 1  # still waiting for the yes


def test_a_usual_that_is_no_longer_safe_is_refused(client, llm, auth):
    order_a_dish(llm, client, auth)
    say(client, auth, "yes")
    client.patch("/api/profile", headers=auth, json={"city": "Mumbai"})

    events = say(client, auth, "order my usual")

    assert "I cannot repeat your usual" in reply(events)
    assert client.get("/api/cart", headers=auth).json()["items"] == []


@pytest.mark.parametrize("question", ["when is it coming", "where is my order?", "kab aayega"])
def test_genie_knows_about_an_order_placed_outside_the_chat(client, llm, auth, question):
    # Placed from the cart page, so the chat never saw it.
    client.post("/api/cart/items", headers=auth, json={"dish_id": "D1"})
    preview = client.post("/api/orders/preview", headers=auth).json()
    order = client.post("/api/orders", headers=auth,
                        json={"confirmation_id": preview["confirmation_id"]}).json()
    llm.script = []  # the answer must not depend on the model

    events = say(client, auth, question)

    assert f"Order #{order['id']}" in reply(events) and "minutes" in reply(events)
    assert tool_names(events) == ["track_order"]


def test_asking_before_any_order_says_there_is_none(client, llm, auth):
    llm.script = []

    assert "no orders yet" in reply(say(client, auth, "when is it coming"))
