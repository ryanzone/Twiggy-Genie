"""REST routes for search, menus, cart and orders. All need a bearer token.

The routes only translate HTTP; every rule lives in app/services.
"""

import json
from typing import Annotated

from fastapi import APIRouter, Query
from fastapi.responses import StreamingResponse

from app.conditions import conditions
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
from app.services import cart, orders, search, tracking

# All these web addresses start with /api.
router = APIRouter(prefix="/api")


# Search.
@router.get("/conditions")
async def right_now(user: CurrentUser) -> dict:
    """Meal time, weather and busy hours where you are."""
    return await conditions(user.city)


@router.get("/restaurants")
def search_restaurants(filters: Annotated[SearchFilters, Query()], user: CurrentUser,
                       session: SessionDep) -> list[RestaurantSummary]:
    return search.search_restaurants(session, user, filters)


# Menu.
@router.get("/restaurants/{restaurant_id}/menu")
def get_menu(restaurant_id: str, filters: Annotated[MenuFilters, Query()], user: CurrentUser,
             session: SessionDep) -> Menu:
    return search.get_menu(session, user, restaurant_id, filters)


# Show cart.
@router.get("/cart")
def view_cart(user: CurrentUser, session: SessionDep) -> CartView:
    return cart.view_cart(session, user)


# Change cart.
@router.post("/cart/items")
def change_cart(change: CartChange, user: CurrentUser, session: SessionDep) -> CartView:
    return cart.change_cart(session, user, change)


# Empty cart.
@router.delete("/cart")
def clear_cart(user: CurrentUser, session: SessionDep) -> CartView:
    return cart.clear_cart(session, user)


# Preview.
@router.post("/orders/preview")
def preview_order(user: CurrentUser, session: SessionDep) -> OrderPreview:
    return orders.preview_order(session, user)


# Place order.
@router.post("/orders", status_code=201)
def place_order(data: PlaceOrder, user: CurrentUser, session: SessionDep) -> OrderOut:
    return orders.place_order(session, user, data.confirmation_id,
                              data.confirm_large_order)


# List orders.
@router.get("/orders")
def list_orders(user: CurrentUser, session: SessionDep) -> list[OrderOut]:
    return orders.list_orders(session, user)


# Live updates. Must come before /orders/{order_id}, or "events" is read as an id.
@router.get("/orders/events")
async def order_stream(user: CurrentUser, session: SessionDep) -> StreamingResponse:
    user_id = user.id
    session.close()  # do not hold a database connection while the stream is open

    async def stream():
        async for event in tracking.order_events(user_id):
            yield f"data: {json.dumps(event)}\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# Track one order.
@router.get("/orders/{order_id}")
def track_order(order_id: int, user: CurrentUser, session: SessionDep) -> OrderOut:
    return orders.track_order(session, user, order_id)


# Cancel.
@router.post("/orders/{order_id}/reorder")
def reorder(order_id: int, user: CurrentUser, session: SessionDep, replace: bool = False) -> CartView:
    return orders.reorder(session, user, order_id, replace)


@router.post("/orders/{order_id}/cancel")
def cancel_order(order_id: int, user: CurrentUser, session: SessionDep) -> OrderOut:
    return orders.cancel_order(session, user, order_id)


# Next step, for testing.
@router.post("/orders/{order_id}/advance")
def advance_order(order_id: int, user: CurrentUser, session: SessionDep) -> OrderOut:
    return orders.advance_order(session, user, order_id)
