"""Is a dish sold in a city?  uv run python -m scripts.check_dish Pune "paneer biryani"

Reads the dataset files directly, so it needs no database and no AI.
"""

import csv
import sys

from app.config import DATASET_DIR


def read(name: str) -> list[dict]:
    with open(DATASET_DIR / name, encoding="utf-8") as file:
        return list(csv.DictReader(file))


def main(city: str = "Pune", words: str = "paneer biryani") -> None:
    restaurants = {r["id"]: r for r in read("restaurants.csv")}
    matches = [d for d in read("dishes.csv") if words.lower() in d["name"].lower()]
    here = [d for d in matches if restaurants[d["restaurant_id"]]["city"].lower() == city.lower()]

    print(f'"{words}" in {city}: {len(here)} dishes')
    for dish in here:
        place = restaurants[dish["restaurant_id"]]
        print(f"  {dish['name']} at {place['name']}, Rs {dish['price']} (open: {place['is_open']})")
    cities = sorted({restaurants[d["restaurant_id"]]["city"] for d in matches})
    print(f"Cities that do sell it: {', '.join(cities) or 'none'}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
