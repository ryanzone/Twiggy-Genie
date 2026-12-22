"""City centres, distance and travel time."""

# For distance calculations.
import math

# (latitude, longitude)
CITY_CENTRES: dict[str, tuple[float, float]] = {
    "Bengaluru": (12.9716, 77.5946),
    "Mumbai": (19.0760, 72.8777),
    "Delhi": (28.6139, 77.2090),
    "Hyderabad": (17.3850, 78.4867),
    "Chennai": (13.0827, 80.2707),
    "Pune": (18.5204, 73.8567),
}


DELIVERY_SPEED_KMH = 25  # assumed average speed of a delivery rider in city traffic


def distance_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Straight-line distance over the Earth's surface (haversine formula)."""
    # Change degrees to radians for the maths.
    lat1, lng1, lat2, lng2 = map(math.radians, (lat1, lng1, lat2, lng2))
    # A standard formula for distance on a round Earth.
    a = (math.sin((lat2 - lat1) / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2)
    # 6371 is the size (radius) of the Earth in km.
    return 2 * 6371 * math.asin(math.sqrt(a))


def travel_minutes(lat1: float, lng1: float, lat2: float, lng2: float) -> int:
    # Time = distance / speed, in minutes, rounded up.
    return math.ceil(distance_km(lat1, lng1, lat2, lng2) / DELIVERY_SPEED_KMH * 60)
