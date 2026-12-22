"""Load the dataset JSON into the database, checking every row first."""

import json
from typing import Literal

# Pydantic checks that data has the right fields and types.
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import DATASET_DIR
from app.models import Dish, Restaurant


# The expected shape of one entry in restaurants.json.
class RestaurantRow(BaseModel):
    model_config = ConfigDict(extra="forbid")  # an unexpected field is an error

    id: str
    name: str
    city: str
    cuisine: str
    description: str
    lat: float
    lng: float
    rating: float
    open_hours: str
    is_open: bool
    price_band: int = Field(ge=1, le=4)


# The expected shape of one entry in dishes.json.
# Field(ge=0, le=5) means: at least 0, at most 5. gt means greater than.
class DishRow(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    restaurant_id: str
    name: str
    veg_type: Literal["veg", "egg", "nonveg"]
    jain_friendly: bool
    spice_level: int = Field(ge=0, le=5)  # the README says 1-5, the data has 0 too
    allergens: list[str]
    price: int = Field(gt=0)
    prep_minutes: int = Field(ge=0)
    rating: float


# Read a JSON file and validate every row; one bad row stops the whole import.
def _read(filename: str, row_type: type[BaseModel]) -> list:
    text = (DATASET_DIR / filename).read_text(encoding="utf-8")
    return TypeAdapter(list[row_type]).validate_python(json.loads(text))


def import_dataset(session: Session) -> tuple[int, int]:
    """Insert or update every restaurant and dish. Safe to run again."""
    # Read both files before touching the database.
    restaurants = _read("restaurants.json", RestaurantRow)
    dishes = _read("dishes.json", DishRow)

    # Restaurants first, then dishes, with the same steps.
    for model, rows in ((Restaurant, restaurants), (Dish, dishes)):
        # One query loads what already exists, so merge() needs no query per row.
        # The list is kept in a variable so the session does not forget the objects.
        existing = session.scalars(select(model)).all()
        for row in rows:
            # merge = update the row with this id if it exists, otherwise insert it.
            # model_dump() turns the checked row into a dictionary of its fields.
            session.merge(model(**row.model_dump()))
        session.flush()  # restaurants must exist before dishes point at them
        del existing

    # Save everything together.
    session.commit()
    return len(restaurants), len(dishes)
