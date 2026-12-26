"""Preview, place, track, cancel and advance orders."""

import threading
from collections import Counter

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.guardrails import needs_extra_confirmation
from app.models import CartItem, Dish, Order, OrderItem, Restaurant, User
from app.schemas.commerce import CartView, OrderOut, OrderPreview
from app.services import confirmations
from app.services.cart import (
    check_can_order_from,
    check_cart_allowed,
    check_dish_allowed,
    empty_cart,
    lock_cart,
    view_of,
)
from app.services.errors import CommerceError

# The order of the steps.
NEXT_STATUS = {
    "PLACED": "ACCEPTED",
    "ACCEPTED": "PREPARING",
    "PREPARING": "OUT_FOR_DELIVERY",
    "OUT_FOR_DELIVERY": "DELIVERED",
}
# Cannot cancel once cooking starts.
CANCELLABLE = ("PLACED", "ACCEPTED")  # not once the kitchen is cooking


# Set while an order may need moving. The simulator leaves the database alone otherwise,
# so a free database can go to sleep.
orders_waiting = threading.Event()


# Show the order and give an approval id.
def preview_order(session: Session, user: User) -> OrderPreview:
    cart = lock_cart(session, user)
    if not cart.items:
        raise CommerceError("cart_empty", "your cart is empty")
    check_can_order_from(user, session.get(Restaurant, cart.restaurant_id))
    check_cart_allowed(user, cart)
    view = view_of(session, user, cart)
    confirmation = confirmations.create(session, user, cart, view.total)
    session.commit()
    return OrderPreview(confirmation_id=confirmation.id, expires_at=confirmation.expires_at,
                        address=user.address, cart=view)


# Place the order. Needs a good approval id.
def place_order(session: Session, user: User, confirmation_id: str,
                confirm_large_order: bool = False) -> OrderOut:
    """The only code that creates an Order, and it needs a valid confirmation id."""
    try:
        # Check everything again before ordering.
        cart = lock_cart(session, user)
        confirmations.consume(session, user, cart, confirmation_id)
        if not cart.items:
            raise CommerceError("cart_empty", "your cart is empty")
        check_can_order_from(user, session.get(Restaurant, cart.restaurant_id))
        check_cart_allowed(user, cart)
        view = view_of(session, user, cart)
        # Big orders need one more yes.
        if needs_extra_confirmation(view.total) and not confirm_large_order:
            raise CommerceError(
                "large_order",
                f"total {view.total} is above 2000; ask the user again, then "
                "send confirm_large_order=true")
        # Copy the cart into an order.
        order = Order(
            user_id=user.id, restaurant_id=view.restaurant_id,
            confirmation_id=confirmation_id, total=view.total, address=user.address,
            eta_minutes=view.eta_minutes,
            items=[OrderItem(dish_id=line.dish_id, name=line.name,
                             unit_price=line.unit_price, quantity=line.quantity)
                   for line in view.items],
        )
        session.add(order)
        empty_cart(cart)
        session.commit()  # the order, the used id and the empty cart, all or nothing
        orders_waiting.set()
    # Something failed: undo all changes.
    except CommerceError:
        session.rollback()
        raise
    return OrderOut.model_validate(order)


# Find an order, only if it is yours.
def _own_order(session: Session, user: User, order_id: int) -> Order:
    order = session.scalar(select(Order).where(Order.id == order_id, Order.user_id == user.id))
    if order is None:  # same answer whether it is missing or someone else's
        raise CommerceError("order_not_found", f"no order {order_id}", 404)
    return order


# Where is my order?
def track_order(session: Session, user: User, order_id: int) -> OrderOut:
    return OrderOut.model_validate(_own_order(session, user, order_id))


# All my orders.
def list_orders(session: Session, user: User) -> list[OrderOut]:
    orders = session.scalars(
        select(Order).where(Order.user_id == user.id).order_by(Order.id.desc()))
    return [OrderOut.model_validate(o) for o in orders]


# "My usual": the basket you have ordered most often. A tie goes to the newest.
def usual_order(session: Session, user: User) -> int | None:
    past = [o for o in list_orders(session, user) if o.status != "CANCELLED"]  # newest first
    if not past:
        return None

    def basket(order: OrderOut) -> tuple:
        return order.restaurant_id, tuple(sorted((i.dish_id, i.quantity) for i in order.items))

    times = Counter(basket(o) for o in past)
    return max(past, key=lambda o: times[basket(o)]).id


# Put a past order back in the cart. Nothing is ordered until you say yes to the bill.
def reorder(session: Session, user: User, order_id: int, replace: bool = False) -> CartView:
    order = _own_order(session, user, order_id)
    try:
        cart = lock_cart(session, user)
        if cart.items and not replace:
            raise CommerceError("cart_not_empty", "your cart already has dishes in it")
        # Today's rules apply: open, in your city, and safe for your diet and allergies.
        wanted = []
        for line in order.items:
            dish = session.get(Dish, line.dish_id)
            if dish is None:
                raise CommerceError("dish_not_found", f"{line.name} is no longer on the menu", 404)
            check_can_order_from(user, dish.restaurant)
            check_dish_allowed(user, dish)
            wanted.append((dish, line.quantity))
        # All dishes passed, so swap the cart in one go.
        empty_cart(cart)
        session.flush()
        cart.restaurant_id = order.restaurant_id
        for dish, quantity in wanted:
            cart.items.append(CartItem(dish_id=dish.id, dish=dish, quantity=quantity))
        session.commit()
    except CommerceError:
        session.rollback()  # leave the cart as it was
        raise
    return view_of(session, user, cart)


# Change the status, unless someone already did.
def move_status(session: Session, order: Order, new_status: str) -> bool:
    """Change status only if nobody else changed it since we read it."""
    result = session.execute(
        update(Order)
        .where(Order.id == order.id, Order.status == order.status)
        .values(status=new_status))
    session.commit()
    session.refresh(order)
    return result.rowcount == 1


# Cancel my order.
def cancel_order(session: Session, user: User, order_id: int) -> OrderOut:
    order = _own_order(session, user, order_id)
    if order.status not in CANCELLABLE or not move_status(session, order, "CANCELLED"):
        raise CommerceError("cannot_cancel", f"an order that is {order.status} cannot be cancelled")
    return OrderOut.model_validate(order)


# Move to the next step (for testing).
def advance_order(session: Session, user: User, order_id: int) -> OrderOut:
    """Simulator: move your own order one step forward."""
    order = _own_order(session, user, order_id)
    if order.status not in NEXT_STATUS:
        raise CommerceError("order_finished", f"the order is already {order.status}")
    move_status(session, order, NEXT_STATUS[order.status])
    return OrderOut.model_validate(order)
