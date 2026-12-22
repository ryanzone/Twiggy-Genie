from datetime import datetime, timezone

from sqlalchemy import select

from app.geo import CITY_CENTRES
from app.models import AuthToken, User
from app.security import verify_password
from app.services.dataset import import_dataset
from scripts.seed import DEMO_USERS, seed_users


# Demo users are made once, passwords scrambled.
def test_seed_creates_demo_logins_once(session):
    seed_users(session, password="pw-for-test")
    seed_users(session, password="pw-for-test")

    users = session.scalars(select(User)).all()
    assert len(users) == len(DEMO_USERS)
    for user in users:
        assert user.password_hash != "pw-for-test"
        assert verify_password("pw-for-test", user.password_hash)
        assert not verify_password("wrong", user.password_hash)


# We know where every city is.
def test_every_dataset_city_has_a_centre(session):
    from app.models import Restaurant

    import_dataset(session)
    assert set(session.scalars(select(Restaurant.city))) == set(CITY_CENTRES)


# Saved times keep their time zone.
def test_timestamps_come_back_timezone_aware(session):
    seed_users(session, password="pw")
    user = session.scalars(select(User)).first()
    session.add(AuthToken(user_id=user.id, token_hash="x" * 64,
                          expires_at=datetime(2030, 1, 1, tzinfo=timezone.utc)))
    session.commit()
    session.expire_all()

    assert session.scalars(select(AuthToken)).one().expires_at.tzinfo is not None
