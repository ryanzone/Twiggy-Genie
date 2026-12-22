"""The cart: one per user, holding dishes from one restaurant.

Every query starts from user.id, so one user can never reach another's cart.
"""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Cart, CartItem, Dish, Restaurant, User
from app.schemas.commerce import MAX_QUANTITY, CartChange, CartLine, CartView
from app.services.errors import CommerceError
from app.services.search import travel_to


def lock_cart(session: Session, user: User) -> Cart:
    """The user's cart, created if needed and locked until the transaction ends.

    The lock makes two requests for the same user take turns on Postgres, so one
    cart cannot be ordered twice at the same moment. SQLite ignores it.
    """
    query = select(Cart).where(Cart.user_id == user.id).with_for_update()
    cart = session.scalar(query.execution_options(populate_existing=True))
    if cart is None:
        cart = Cart(user_id=user.id)
        session.add(cart)
        try:
            session.flush()
        except IntegrityError:  # another request created it first
            session.rollback()
            cart = session.scalar(query)
    return cart


def check_can_order_from(user: User, restaurant: Restaurant) -> None:
    if not restaurant.is_open:
        raise CommerceError("restaurant_closed", f"{restaurant.name} is closed")
    if restaurant.city != user.city:
        raise CommerceError(
            "not_deliverable",
            f"{restaurant.name} is in {restaurant.city}; your address is in {user.city}")


def empty_cart(cart: Cart) -> None:
    cart.items.clear()
    cart.restaurant_id = None


def view_of(session: Session, user: User, cart: Cart | None) -> CartView:
    if cart is None or not cart.items:
        return CartView(restaurant_id=None, restaurant_name=None, items=[],
                        total=0, eta_minutes=None)
    restaurant = session.get(Restaurant, cart.restaurant_id)
    items = sorted(cart.items, key=lambda i: i.dish_id)
    lines = [
        CartLine(dish_id=i.dish_id, name=i.dish.name, unit_price=i.dish.price,
                 quantity=i.quantity, line_total=i.dish.price * i.quantity)
        for i in items
    ]
    return CartView(
        restaurant_id=restaurant.id,
        restaurant_name=restaurant.name,
        items=lines,
        total=sum(line.line_total for line in lines),
        # Dishes cook in parallel, so the slowest one decides.
        eta_minutes=max(i.dish.prep_minutes for i in items) + travel_to(user, restaurant),
    )


def view_cart(session: Session, user: User) -> CartView:
    cart = session.scalar(select(Cart).where(Cart.user_id == user.id))
    return view_of(session, user, cart)


def change_cart(session: Session, user: User, change: CartChange) -> CartView:
    dish = session.get(Dish, change.dish_id)
    if dish is None:
        raise CommerceError("dish_not_found", f"no dish {change.dish_id}", 404)
    cart = lock_cart(session, user)
    item = next((i for i in cart.items if i.dish_id == dish.id), None)

    if change.quantity == 0:  # only possible with mode="set": remove
        if item is not None:
            cart.items.remove(item)
        if not cart.items:
            empty_cart(cart)
        session.commit()
        return view_of(session, user, cart)

    check_can_order_from(user, dish.restaurant)
    if cart.items and cart.restaurant_id != dish.restaurant_id:
        if not change.replace_cart:
            raise CommerceError(
                "other_restaurant",
                "your cart has dishes from another restaurant; "
                "set replace_cart to empty it first")
        empty_cart(cart)
        session.flush()
        item = None

    quantity = change.quantity
    if change.mode == "add" and item is not None:
        quantity += item.quantity
    if quantity > MAX_QUANTITY:
        raise CommerceError("too_many", f"at most {MAX_QUANTITY} of one dish", 422)

    cart.restaurant_id = dish.restaurant_id
    if item is None:
        cart.items.append(CartItem(dish_id=dish.id, dish=dish, quantity=quantity))
    else:
        item.quantity = quantity
    session.commit()
    return view_of(session, user, cart)


def clear_cart(session: Session, user: User) -> CartView:
    cart = lock_cart(session, user)
    empty_cart(cart)
    session.commit()
    return view_of(session, user, cart)
