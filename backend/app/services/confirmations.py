"""Confirmation ids: proof that the user saw exactly this order before it is placed.

They live in the database, never in the prompt, so no model output or injected
text can invent one.
"""

import hashlib
import json
import secrets
from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models import Cart, Confirmation, User, utcnow
from app.services.errors import CommerceError

# An approval lasts 5 minutes.
LIFETIME = timedelta(minutes=5)


# A short code for the cart. It changes if anything changes.
def cart_fingerprint(user: User, cart: Cart) -> str:
    """Changes if anything the user approved changes: dishes, amounts, prices, address."""
    content = {
        "restaurant": cart.restaurant_id,
        "items": sorted([i.dish_id, i.quantity, i.dish.price] for i in cart.items),
        "address": [user.address, user.lat, user.lng],
    }
    return hashlib.sha256(json.dumps(content).encode()).hexdigest()


# Make a new approval id.
def create(session: Session, user: User, cart: Cart, total: int) -> Confirmation:
    confirmation = Confirmation(
        id=secrets.token_urlsafe(32),
        user_id=user.id,
        cart_hash=cart_fingerprint(user, cart),
        total=total,
        expires_at=utcnow() + LIFETIME,
    )
    session.add(confirmation)
    return confirmation


# Use an approval once. Refuse if anything is wrong.
def consume(session: Session, user: User, cart: Cart, confirmation_id: str) -> None:
    """Mark the id used, or raise. The caller commits it together with the order."""
    # Must exist and belong to this user.
    confirmation = session.scalar(select(Confirmation).where(
        Confirmation.id == confirmation_id, Confirmation.user_id == user.id))
    if confirmation is None:
        raise CommerceError("confirmation_invalid", "unknown confirmation id; preview first")
    if confirmation.used_at is not None:
        raise CommerceError("confirmation_used", "already used; preview again")
    if confirmation.expires_at <= utcnow():
        raise CommerceError("confirmation_expired", "expired; preview again")
    if confirmation.cart_hash != cart_fingerprint(user, cart):
        raise CommerceError("cart_changed", "the order changed since the preview; preview again")

    # "used_at IS NULL" in the UPDATE itself: of two simultaneous requests, one wins.
    # Mark it used. If two try together, only one wins.
    claimed = session.execute(
        update(Confirmation)
        .where(Confirmation.id == confirmation.id, Confirmation.used_at.is_(None))
        .values(used_at=utcnow()))
    if claimed.rowcount != 1:
        raise CommerceError("confirmation_used", "already used; preview again")
    # One order per approval: any other open preview of this user dies too.
    # Cancel the user's other unused approvals.
    session.execute(
        update(Confirmation)
        .where(Confirmation.user_id == user.id, Confirmation.used_at.is_(None))
        .values(used_at=utcnow()))
