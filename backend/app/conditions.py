"""What it is like right now: the meal time, the weather and busy road hours.

All times are Indian time. Weather comes from Open-Meteo (free, no key). If it
cannot be reached, the app simply carries on without it.
"""

import logging
import time
from datetime import datetime, timedelta, timezone

import httpx

from app import config
from app.geo import CITY_CENTRES

log = logging.getLogger(__name__)

IST = timezone(timedelta(hours=5, minutes=30))
URL = "https://api.open-meteo.com/v1/forecast"
KEEP = 15 * 60  # seconds a weather reading is reused
_readings: dict[str, tuple[float, dict | None]] = {}

# (from this hour, the meal)
MEALS = [(0, "late night"), (5, "breakfast"), (11, "lunch"), (16, "snack"), (19, "dinner"),
         (23, "late night")]


def now() -> datetime:
    return datetime.now(IST)


def meal_at(moment: datetime) -> str:
    return [name for start, name in MEALS if moment.hour >= start][-1]


# Usual rush hours. This is a fixed rule, not live traffic.
def is_busy(moment: datetime) -> bool:
    return 8 <= moment.hour < 10 or 17 <= moment.hour < 21


def describe(reading: dict) -> dict:
    """Turn Open-Meteo's numbers into the few facts the app uses."""
    degrees = round(reading["temperature_2m"])
    code = reading["weather_code"]
    raining = reading["precipitation"] > 0 or 51 <= code <= 67 or 80 <= code <= 99
    feel = "rain" if raining else "hot" if degrees >= 32 else "cool" if degrees <= 18 else "fair"
    return {"degrees": degrees, "feel": feel}


async def weather(city: str) -> dict | None:
    if not config.WEATHER_ON or city not in CITY_CENTRES:
        return None
    saved = _readings.get(city)
    if saved and time.monotonic() - saved[0] < KEEP:
        return saved[1]
    latitude, longitude = CITY_CENTRES[city]
    try:
        async with httpx.AsyncClient(timeout=3) as http:
            reply = await http.get(URL, params={
                "latitude": latitude, "longitude": longitude,
                "current": "temperature_2m,precipitation,weather_code"})
        reply.raise_for_status()
        result = describe(reply.json()["current"])
    except (httpx.HTTPError, KeyError, ValueError, TypeError) as error:
        log.warning("weather unavailable: %s", type(error).__name__)
        result = None
    _readings[city] = (time.monotonic(), result)  # a failure is remembered too
    return result


async def conditions(city: str) -> dict:
    moment = now()
    return {"meal": meal_at(moment), "busy": is_busy(moment), "weather": await weather(city)}


def note_for_genie(facts: dict) -> str:
    """One line for the model, used only while the user is still choosing."""
    note = f"It is {facts['meal']} time."
    if facts["weather"]:
        note += f" The weather is {facts['weather']['feel']}, {facts['weather']['degrees']} C."
    return (note + " If they did not name a dish or meal, prefer food that suits this: warm food "
            "when it rains, light or cold food when hot.")
