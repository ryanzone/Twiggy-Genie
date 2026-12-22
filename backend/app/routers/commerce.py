"""REST routes for search, menus, cart and orders. All need a bearer token.

The routes only translate HTTP; every rule lives in app/services.
"""

from typing import Annotated

from fastapi import APIRouter, Query

from app.deps import CurrentUser, SessionDep
from app.schemas.commerce import (
    CartChange,
    CartView,
    Menu,
    MenuFilters,
    OrderOut,
    OrderPreview,
    PlaceOrder,
    RestaurantSummary,
    SearchFilters,
)
from app.services import cart, orders, search

router = APIRouter(prefix="/api")


@router.get("/restaurants")
def search_restaurants(filters: Annotated[SearchFilters, Query()], user: CurrentUser,
                       session: SessionDep) -> list[RestaurantSummary]:
    return search.search_restaurants(session, user, filters)


@router.get("/restaurants/{restaurant_id}/menu")
def get_menu(restaurant_id: str, filters: Annotated[MenuFilters, Query()], user: CurrentUser,
             session: SessionDep) -> Menu:
    return search.get_menu(session, user, restaurant_id, filters)


@router.get("/cart")
def view_cart(user: CurrentUser, session: SessionDep) -> CartView:
    return cart.view_cart(session, user)


@router.post("/cart/items")
def change_cart(change: CartChange, user: CurrentUser, session: SessionDep) -> CartView:
    return cart.change_cart(session, user, change)


@router.delete("/cart")
def clear_cart(user: CurrentUser, session: SessionDep) -> CartView:
    return cart.clear_cart(session, user)


@router.post("/orders/preview")
def preview_order(user: CurrentUser, session: SessionDep) -> OrderPreview:
    return orders.preview_order(session, user)


@router.post("/orders", status_code=201)
def place_order(data: PlaceOrder, user: CurrentUser, session: SessionDep) -> OrderOut:
    return orders.place_order(session, user, data.confirmation_id,
                              data.confirm_large_order)


@router.get("/orders")
def list_orders(user: CurrentUser, session: SessionDep) -> list[OrderOut]:
    return orders.list_orders(session, user)


@router.get("/orders/{order_id}")
def track_order(order_id: int, user: CurrentUser, session: SessionDep) -> OrderOut:
    return orders.track_order(session, user, order_id)


@router.post("/orders/{order_id}/cancel")
def cancel_order(order_id: int, user: CurrentUser, session: SessionDep) -> OrderOut:
    return orders.cancel_order(session, user, order_id)


@router.post("/orders/{order_id}/advance")
def advance_order(order_id: int, user: CurrentUser, session: SessionDep) -> OrderOut:
    return orders.advance_order(session, user, order_id)
