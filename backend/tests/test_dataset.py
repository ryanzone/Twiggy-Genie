from sqlalchemy import func, select

from app.models import Dish, Restaurant
from app.services.dataset import import_dataset


# How many rows in a table.
def count(session, model):
    return session.scalar(select(func.count()).select_from(model))


# All data loads and ids stay the same.
def test_import_loads_everything_with_original_ids(session):
    assert import_dataset(session) == (120, 3000)

    assert count(session, Restaurant) == 120
    assert count(session, Dish) == 3000
    assert session.get(Restaurant, "R001").name == "Chaat Hub 1"
    assert session.get(Dish, "D0001").restaurant_id == "R001"
    assert session.get(Dish, "D0003").allergens == ["gluten", "tree_nut"]
    assert count_closed(session) == 9


def count_closed(session):
    return session.scalar(select(func.count()).where(Restaurant.is_open.is_(False)))


# Loading twice makes no copies.
def test_import_twice_updates_instead_of_duplicating(session):
    import_dataset(session)
    session.get(Dish, "D0001").price = 1
    session.commit()

    import_dataset(session)

    assert count(session, Dish) == 3000
    assert session.get(Dish, "D0001").price == 343
