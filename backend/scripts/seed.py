"""Load the dataset and create demo logins:  uv run python -m scripts.seed"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import config
from app.db import SessionLocal
from app.geo import CITY_CENTRES
from app.models import User
from app.security import hash_password
from app.services.dataset import import_dataset

# Three test logins with different diets and allergies, to try the safety rules.
DEMO_USERS = [
    {"email": "asha@example.com", "diet": "veg", "allergens": ["peanut"],
     "city": "Bengaluru", "budget": 500},
    {"email": "jay@example.com", "diet": "jain", "allergens": [],
     "city": "Mumbai", "budget": 400},
    {"email": "noel@example.com", "diet": "nonveg", "allergens": ["shellfish"],
     "city": "Chennai", "budget": 800},
]


def seed_users(session: Session, password: str) -> None:
    """Create the demo users that are missing; leave existing ones alone."""
    for profile in DEMO_USERS:
        # Already there? Skip it, so running the script twice makes no duplicates.
        if session.scalar(select(User).where(User.email == profile["email"])):
            continue
        # No real address, so put the user at the centre of their city.
        lat, lng = CITY_CENTRES[profile["city"]]
        session.add(User(
            # ** passes every key of the dictionary as a named argument.
            **profile,
            password_hash=hash_password(password),
            address=f"{profile['city']} city centre",
            lat=lat,
            lng=lng,
        ))
    session.commit()


def main() -> None:
    # 'with' closes the session when the block ends, even after an error.
    with SessionLocal() as session:
        restaurants, dishes = import_dataset(session)
        seed_users(session, config.SEED_PASSWORD)
    print(f"Imported {restaurants} restaurants and {dishes} dishes.")
    print("Demo logins:", ", ".join(u["email"] for u in DEMO_USERS))


# True only when run as a script, not when a test imports this file.
if __name__ == "__main__":
    main()
