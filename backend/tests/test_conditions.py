"""Meal time, busy hours and weather. The weather service is never really called."""

from datetime import datetime

import pytest

from app import conditions


@pytest.mark.parametrize("hour, meal, busy", [
    (3, "late night", False), (8, "breakfast", True), (13, "lunch", False),
    (17, "snack", True), (20, "dinner", True), (23, "late night", False),
])
def test_meal_and_busy_hours(hour, meal, busy):
    moment = datetime(2026, 1, 1, hour, tzinfo=conditions.IST)
    assert (conditions.meal_at(moment), conditions.is_busy(moment)) == (meal, busy)


@pytest.mark.parametrize("degrees, rain, code, feel", [
    (25, 0.4, 0, "rain"), (25, 0, 61, "rain"), (35, 0, 0, "hot"), (15, 0, 0, "cool"), (26, 0, 2, "fair"),
])
def test_weather_is_read_as_a_feel(degrees, rain, code, feel):
    reading = {"temperature_2m": degrees, "precipitation": rain, "weather_code": code}
    assert conditions.describe(reading)["feel"] == feel


def test_the_page_can_ask_what_it_is_like_now(client):
    token = client.post("/api/eval/token", json={"diet": "veg", "city": "Pune"}).json()["token"]
    facts = client.get("/api/conditions", headers={"Authorization": f"Bearer {token}"}).json()

    assert facts["weather"] is None and facts["meal"] and isinstance(facts["busy"], bool)
