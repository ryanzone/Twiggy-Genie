"""The simulator only touches the database while an order is in progress."""

from datetime import timedelta

import pytest

from app.services import simulator
from app.services.orders import orders_waiting

NOW = timedelta(0)  # every order has waited long enough


@pytest.fixture
def opened(monkeypatch, engine):
    """Counts the database sessions the simulator opens."""
    from sqlalchemy.orm import Session

    count = []

    def session():
        count.append(1)
        return Session(engine, expire_on_commit=False)

    monkeypatch.setattr(simulator, "SessionLocal", session)
    return count


def test_with_nothing_to_move_it_looks_once_then_stays_away(opened):
    orders_waiting.set()  # as at start-up

    for _ in range(5):
        simulator.run_once(NOW)

    assert len(opened) == 1 and not orders_waiting.is_set()


def test_an_order_wakes_it_until_it_is_delivered(client, session, opened):
    from tests.test_commerce import dish, restaurant

    session.add(restaurant("R1"))
    session.add(dish("D1", "R1"))
    session.commit()
    token = client.post("/api/eval/token", json={"diet": "veg", "city": "Bengaluru"}).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    orders_waiting.clear()
    client.post("/api/cart/items", headers=headers, json={"dish_id": "D1"})
    preview = client.post("/api/orders/preview", headers=headers).json()
    client.post("/api/orders", headers=headers, json={"confirmation_id": preview["confirmation_id"]})

    assert orders_waiting.is_set()
    for _ in range(10):
        simulator.run_once(NOW)

    assert client.get("/api/orders", headers=headers).json()[0]["status"] == "DELIVERED"
    assert len(opened) == 4  # one round per step, then nothing
