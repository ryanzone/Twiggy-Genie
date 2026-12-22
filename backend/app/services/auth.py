"""Creating users and tokens. The REST routes and (later) MCP both use this."""

import hashlib
import secrets
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.geo import CITY_CENTRES
from app.models import AuthToken, User, utcnow
from app.schemas.profile import ProfileFields, ProfileUpdate, SignupRequest
from app.security import hash_password, verify_password

# A login lasts 30 days.
LOGIN_TOKEN_LIFETIME = timedelta(days=30)
# Checked when the email is unknown, so both kinds of failed login take as long.
# A fake password, so a wrong email takes as long as a wrong password.
_DUMMY_HASH = hash_password("no-such-user")


# Raised when the email is already used.
class EmailTaken(Exception):
    pass


# Scramble a token before saving or searching.
def _hash_token(token: str) -> str:
    # A token is long and random, so a fast hash is enough (unlike a password).
    return hashlib.sha256(token.encode()).hexdigest()


# Make a new login key for a user.
def issue_token(session: Session, user: User, lifetime: timedelta | None) -> str:
    """Store the token's hash and return the token itself, which we never keep."""
    # A long random text nobody can guess.
    token = secrets.token_urlsafe(32)
    session.add(AuthToken(
        user_id=user.id,
        token_hash=_hash_token(token),
        expires_at=utcnow() + lifetime if lifetime else None,
    ))
    session.commit()
    return token


# Find who owns a key. None if it is wrong or too old.
def user_for_token(session: Session, token: str) -> User | None:
    row = session.scalar(select(AuthToken).where(AuthToken.token_hash == _hash_token(token)))
    if row is None or (row.expires_at is not None and row.expires_at <= utcnow()):
        return None
    return session.get(User, row.user_id)


# Add a user to the database.
def create_user(session: Session, profile: ProfileFields, *,
                email: str | None = None, password: str | None = None,
                address: str | None = None) -> User:
    lat, lng = CITY_CENTRES[profile.city]
    user = User(
        email=email,
        password_hash=hash_password(password) if password else None,
        diet=profile.diet,
        allergens=profile.allergens,
        city=profile.city,
        address=address or f"{profile.city} city centre",
        lat=lat,
        lng=lng,
        budget=profile.budget,
    )
    session.add(user)
    session.flush()  # fills in user.id
    return user


# New account, then log in.
def signup(session: Session, data: SignupRequest) -> str:
    try:
        user = create_user(session, data, email=data.email, password=data.password,
                           address=data.address)
    except IntegrityError:  # the unique constraint, so two signups cannot race
        session.rollback()
        raise EmailTaken from None
    return issue_token(session, user, LOGIN_TOKEN_LIFETIME)


# Check email and password.
def login(session: Session, email: str, password: str) -> str | None:
    user = session.scalar(select(User).where(User.email == email))
    stored = user.password_hash if user and user.password_hash else _DUMMY_HASH
    if not verify_password(password, stored) or user is None:
        return None
    return issue_token(session, user, LOGIN_TOKEN_LIFETIME)


# Change only the fields that were sent.
def update_profile(session: Session, user: User, changes: ProfileUpdate) -> User:
    # Only what the user actually sent.
    sent = changes.model_dump(exclude_unset=True)
    # A new city means a new map position.
    if "city" in sent and sent["city"] != user.city:
        # The old coordinates belong to the old city.
        sent.setdefault("address", f"{sent['city']} city centre")
        lat, lng = CITY_CENTRES[sent["city"]]
        sent.setdefault("lat", lat)
        sent.setdefault("lng", lng)
    for field, value in sent.items():
        setattr(user, field, value)
    session.commit()
    return user
