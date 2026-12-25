"""The cart: one per user, holding dishes from one restaurant.

Every query starts from user.id, so one user can never reach another's cart.
"""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.guardrails import (
    is_over_budget,
    needs_extra_confirmation,
    safe_name,
    unverifiable_allergens,
)
from app.models import Cart, CartItem, Dish, Restaurant, User
from app.schemas.commerce import MAX_QUANTITY, CartChange, CartLine, CartView
from app.services.errors import CommerceError
from app.services.search import block_reason, travel_to


# Get the user's cart and hold it, so two requests cannot clash.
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


# The restaurant must be open and in your city.
def check_can_order_from(user: User, restaurant: Restaurant) -> None:
    # Error messages reach the AI, so the name is cleaned here too.
    name = safe_name(restaurant.name, f"restaurant {restaurant.id} name")
    if not restaurant.is_open:
        raise CommerceError("restaurant_closed", f"{name} is closed")
    if restaurant.city != user.city:
        raise CommerceError(
            "not_deliverable",
            f"{name} is in {restaurant.city}; your address is in {user.city}")


# Stop unsafe dishes.
def check_dish_allowed(user: User, dish: Dish) -> None:
    """Allergen and diet rules. Called on add, on preview and on place."""
    blocked = block_reason(user, dish)
    if blocked:
        code, why = blocked
        name = safe_name(dish.name, f"dish {dish.id} name")
        raise CommerceError(code, f"{name} ({dish.id}) {why}")


# Check every dish in the cart.
def check_cart_allowed(user: User, cart: Cart) -> None:
    for item in cart.items:
        check_dish_allowed(user, item.dish)


# Messages to show with the cart.
def _warnings(user: User, total: int, items: list[CartItem]) -> list[str]:
    warnings = []
    if is_over_budget(total, user.budget):
        warnings.append(f"total {total} is over your budget of {user.budget}")
    for item in items:
        blocked = block_reason(user, item.dish)
        if blocked:  # the profile changed after the dish was added
            warnings.append(f"remove {item.dish_id}: it {blocked[1]}")
    unknown = unverifiable_allergens(user.allergens)
    if unknown:
        warnings.append(f"we have no allergen data for: {', '.join(unknown)}")
    return warnings


# Remove everything.
def empty_cart(cart: Cart) -> None:
    cart.items.clear()
    cart.restaurant_id = None


# Turn the saved cart into what we show, with totals.
def view_of(session: Session, user: User, cart: Cart | None) -> CartView:
    if cart is None or not cart.items:
        return CartView(restaurant_id=None, restaurant_name=None, items=[],
                        total=0, eta_minutes=None, budget=user.budget)
    restaurant = session.get(Restaurant, cart.restaurant_id)
    items = sorted(cart.items, key=lambda i: i.dish_id)
    lines = [
        CartLine(dish_id=i.dish_id, name=safe_name(i.dish.name, f"dish {i.dish_id} name"),
                 unit_price=i.dish.price,
                 quantity=i.quantity, line_total=i.dish.price * i.quantity)
        for i in items
    ]
    total = sum(line.line_total for line in lines)
    name = safe_name(restaurant.name, f"restaurant {restaurant.id} name")
    # The user may have changed city since filling the cart.
    away = restaurant.city != user.city
    warnings = _warnings(user, total, items)
    if away:
        warnings.append(f"{name} is in {restaurant.city} and cannot deliver to {user.city}")
    return CartView(
        restaurant_id=restaurant.id,
        restaurant_name=name,
        items=lines,
        total=total,
        budget=user.budget,
        over_budget=is_over_budget(total, user.budget),
        needs_extra_confirmation=needs_extra_confirmation(total),
        warnings=warnings,
        # Dishes cook in parallel, so the slowest one decides.
        eta_minutes=None if away else
            max(i.dish.prep_minutes for i in items) + travel_to(user, restaurant),
    )


# Show my cart.
def view_cart(session: Session, user: User) -> CartView:
    cart = session.scalar(select(Cart).where(Cart.user_id == user.id))
    return view_of(session, user, cart)


# Add, change or remove a dish.
def change_cart(session: Session, user: User, change: CartChange) -> CartView:
    dish = session.get(Dish, change.dish_id)
    if dish is None:
        raise CommerceError("dish_not_found", f"no dish {change.dish_id}", 404)
    cart = lock_cart(session, user)
    item = next((i for i in cart.items if i.dish_id == dish.id), None)

    # Quantity 0 means remove.
    if change.quantity == 0:  # only possible with mode="set": remove
        if item is not None:
            cart.items.remove(item)
        if not cart.items:
            empty_cart(cart)
        session.commit()
        return view_of(session, user, cart)

    # Safety checks before adding.
    check_can_order_from(user, dish.restaurant)
    check_dish_allowed(user, dish)
    # A cart can hold only one restaurant.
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

    # Save the dish.
    cart.restaurant_id = dish.restaurant_id
    if item is None:
        cart.items.append(CartItem(dish_id=dish.id, dish=dish, quantity=quantity))
    else:
        item.quantity = quantity
    session.commit()
    return view_of(session, user, cart)


# Empty my cart.
def clear_cart(session: Session, user: User) -> CartView:
    cart = lock_cart(session, user)
    empty_cart(cart)
    session.commit()
    return view_of(session, user, cart)
