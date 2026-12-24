"""Live order tracking: the server pushes each status change of your own orders."""

import asyncio
import json

import pytest

from app.models import Dish, Restaurant
from app.services.tracking import order_events


@pytest.fixture(autouse=True)
def menu(session):
    session.add(Restaurant(
        id="R1", name="Test Kitchen", city="Bengaluru", cuisine="Chinese", description="Food.",
        lat=12.9716, lng=77.5946, rating=4.0, open_hours="10:00-23:00", is_open=True,
        price_band=2))
    session.add(Dish(
        id="D1", restaurant_id="R1", name="Dish D1", veg_type="veg", jain_friendly=True,
        spice_level=1, allergens=[], price=200, prep_minutes=10, rating=4.0))
    session.commit()


# A new user with one placed order.
def order(client):
    body = {"diet": "veg", "city": "Bengaluru"}
    auth = {"Authorization": "Bearer " + client.post("/api/eval/token", json=body).json()["token"]}
    client.post("/api/cart/items", headers=auth, json={"dish_id": "D1"})
    preview = client.post("/api/orders/preview", headers=auth).json()
    placed = client.post("/api/orders", headers=auth,
                         json={"confirmation_id": preview["confirmation_id"]}).json()
    user_id = client.get("/api/profile", headers=auth).json()["id"]
    return auth, user_id, placed["id"]


# Every change arrives in turn, and the stream ends once the order is finished.
def test_each_status_change_is_sent_then_the_stream_ends(client):
    auth, user_id, order_id = order(client)
    order(client)  # someone else's order must never show up

    async def watch():
        seen = []
        async for event in order_events(user_id, interval=0):
            seen.append((event["id"], event["status"]))
            client.post(f"/api/orders/{order_id}/advance", headers=auth)
        return seen

    assert asyncio.run(watch()) == [(order_id, status) for status in (
        "PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED")]


def test_a_cancellation_is_sent(client):
    auth, user_id, order_id = order(client)

    async def watch():
        seen = []
        async for event in order_events(user_id, interval=0):
            seen.append(event["status"])
            client.post(f"/api/orders/{order_id}/cancel", headers=auth)
        return seen

    assert asyncio.run(watch()) == ["PLACED", "CANCELLED"]


# The web address: needs a key, and ends at once when nothing is on the way.
def test_the_stream_address(client):
    assert client.get("/api/orders/events").status_code == 401

    auth, _, order_id = order(client)
    client.post(f"/api/orders/{order_id}/cancel", headers=auth)
    response = client.get("/api/orders/events", headers=auth)

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert [json.loads(line[6:]) for line in response.text.splitlines() if line] == []
