"""All database tables.

Every private row (cart, order, token, confirmation) hangs off users.id, so each
query can be limited to one user.
"""

from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    ForeignKey,
    MetaData,
    String,
    Text,
    TypeDecorator,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

# The only values each of these columns may hold.
DIETS = ("veg", "jain", "eggetarian", "nonveg")
VEG_TYPES = ("veg", "egg", "nonveg")
ORDER_STATUSES = (
    "PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED", "CANCELLED",
)


# "Now" in UTC, with the time zone attached. All times in the database are UTC.
def utcnow() -> datetime:
    return datetime.now(timezone.utc)


# Builds the SQL for a rule such as: diet IN ('veg', 'jain', ...).
def one_of(column: str, values: tuple[str, ...]) -> str:
    quoted = ", ".join(f"'{v}'" for v in values)
    return f"{column} IN ({quoted})"


class UTCDateTime(TypeDecorator):
    """A timestamp that is always timezone-aware UTC in Python.

    SQLite forgets time zones; without this, comparing an expiry time read from
    SQLite with utcnow() raises TypeError.
    """

    # The real column type underneath.
    impl = DateTime(timezone=True)
    # Tells SQLAlchemy this type is safe to reuse in cached queries.
    cache_ok = True

    # Runs when a value is SENT to the database: insist on a time zone, store UTC.
    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("datetime must be timezone-aware")
        return value.astimezone(timezone.utc)

    # Runs when a value is READ from the database: put UTC back if it was lost.
    def process_result_value(self, value, dialect):
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)


# Every table class below inherits from Base; that is how SQLAlchemy finds them.
class Base(DeclarativeBase):
    # Predictable constraint names, so later migrations can refer to them.
    metadata = MetaData(naming_convention={
        "ix": "ix_%(table_name)s_%(column_0_name)s",
        "uq": "uq_%(table_name)s_%(column_0_name)s",
        "ck": "ck_%(table_name)s_%(constraint_name)s",
        "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
        "pk": "pk_%(table_name)s",
    })


# One class is one table. Each Mapped[...] line is one column; the type inside
# says what it holds, and "| None" means it may be empty.
class Restaurant(Base):
    __tablename__ = "restaurants"

    id: Mapped[str] = mapped_column(String(10), primary_key=True)  # "R001"
    name: Mapped[str] = mapped_column(String(120))
    city: Mapped[str] = mapped_column(String(60), index=True)
    cuisine: Mapped[str] = mapped_column(String(60), index=True)
    # Raw, UNTRUSTED text. It must pass the guardrails before an LLM sees it.
    description: Mapped[str] = mapped_column(Text)
    # Position on the map, used to work out delivery time.
    lat: Mapped[float]
    lng: Mapped[float]
    rating: Mapped[float]
    open_hours: Mapped[str] = mapped_column(String(20))
    is_open: Mapped[bool]
    price_band: Mapped[int]

    # Not a column: restaurant.dishes gives the list of its dishes.
    dishes: Mapped[list["Dish"]] = relationship(back_populates="restaurant")


# One row per dish on a menu.
class Dish(Base):
    __tablename__ = "dishes"
    __table_args__ = (CheckConstraint(one_of("veg_type", VEG_TYPES), name="veg_type"),)

    id: Mapped[str] = mapped_column(String(10), primary_key=True)  # "D0001"
    # ForeignKey: must match an existing restaurant. index=True makes lookups fast.
    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    veg_type: Mapped[str] = mapped_column(String(10))
    jain_friendly: Mapped[bool]
    spice_level: Mapped[int]  # 0 to 5
    # A list, stored as JSON.
    allergens: Mapped[list[str]] = mapped_column(JSON)
    price: Mapped[int]  # whole rupees
    prep_minutes: Mapped[int]
    rating: Mapped[float]

    restaurant: Mapped[Restaurant] = relationship(back_populates="dishes")


# A person: how they eat and where food goes.
class User(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint(one_of("diet", DIETS), name="diet"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    # Empty for throwaway users made by /api/eval/token: they cannot log in.
    email: Mapped[str | None] = mapped_column(String(254), unique=True)
    # Never the password itself, only an argon2 hash of it.
    password_hash: Mapped[str | None] = mapped_column(String(200))
    diet: Mapped[str] = mapped_column(String(12))
    allergens: Mapped[list[str]] = mapped_column(JSON, default=list)
    city: Mapped[str] = mapped_column(String(60))
    address: Mapped[str] = mapped_column(String(300))
    lat: Mapped[float]
    lng: Mapped[float]
    budget: Mapped[int | None]  # rupees per order
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


# One row per bearer token. A user may have several.
class AuthToken(Base):
    __tablename__ = "auth_tokens"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)  # SHA-256 hex
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime)


# The basket being filled. unique=True on user_id allows one per user.
class Cart(Base):
    __tablename__ = "carts"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True)  # one each
    # A cart holds dishes from a single restaurant; empty cart means NULL.
    restaurant_id: Mapped[str | None] = mapped_column(ForeignKey("restaurants.id"))
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow)

    # Deleting the cart, or removing an item from this list, deletes the item row.
    items: Mapped[list["CartItem"]] = relationship(cascade="all, delete-orphan")


# One dish in a cart, with how many.
class CartItem(Base):
    __tablename__ = "cart_items"
    __table_args__ = (
        # The same dish cannot appear twice in one cart; quantity must be positive.
        UniqueConstraint("cart_id", "dish_id"),
        CheckConstraint("quantity > 0", name="quantity"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    cart_id: Mapped[int] = mapped_column(ForeignKey("carts.id"), index=True)
    dish_id: Mapped[str] = mapped_column(ForeignKey("dishes.id"))
    quantity: Mapped[int]

    dish: Mapped[Dish] = relationship()


# Proof that the user saw a preview. No valid row here means no order.
class Confirmation(Base):
    """Issued by preview_order, consumed once by place_order."""

    __tablename__ = "confirmations"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)  # random, unguessable
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    cart_hash: Mapped[str] = mapped_column(String(64))  # what exactly was previewed
    total: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    # After this moment the id is useless.
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime)
    # Empty until an order uses the id; then it cannot be used again.
    used_at: Mapped[datetime | None] = mapped_column(UTCDateTime)


# A placed order. status moves from PLACED to DELIVERED (or CANCELLED).
class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (CheckConstraint(one_of("status", ORDER_STATUSES), name="status"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.id"))
    # Unique: the database itself refuses a second order for one confirmation.
    confirmation_id: Mapped[str] = mapped_column(ForeignKey("confirmations.id"), unique=True)
    status: Mapped[str] = mapped_column(String(20), default="PLACED")
    total: Mapped[int]
    address: Mapped[str] = mapped_column(String(300))
    eta_minutes: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow)

    items: Mapped[list["OrderItem"]] = relationship(cascade="all, delete-orphan")


# One line of a placed order.
class OrderItem(Base):
    """A copy of name and price, so old orders never change if the menu does."""

    __tablename__ = "order_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), index=True)
    dish_id: Mapped[str] = mapped_column(ForeignKey("dishes.id"))
    name: Mapped[str] = mapped_column(String(120))
    unit_price: Mapped[int]
    quantity: Mapped[int]
