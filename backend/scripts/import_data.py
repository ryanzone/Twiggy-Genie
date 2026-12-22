"""Load restaurants and dishes:  uv run python -m scripts.import_data"""

from app.db import SessionLocal
from app.services.dataset import import_dataset


# Like seed.py, but data only: no demo users.
def main() -> None:
    with SessionLocal() as session:
        restaurants, dishes = import_dataset(session)
    print(f"Imported {restaurants} restaurants and {dishes} dishes.")


if __name__ == "__main__":
    main()
