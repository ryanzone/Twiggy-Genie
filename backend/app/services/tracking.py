"""Live order tracking: report each status change of one user's orders."""

import asyncio
from collections.abc import AsyncIterator

import anyio

from app import db
from app.models import User
from app.services.orders import NEXT_STATUS, list_orders

POLL_SECONDS = 3
MAX_POLLS = 1200  # about an hour, so no connection is watched forever


# Read this user's order numbers and statuses.
def _statuses(user_id: int) -> list[tuple[int, str]]:
    with db.SessionLocal() as session:
        orders = list_orders(session, session.get(User, user_id))
        return [(o.id, o.status) for o in reversed(orders)]


# Send changes until no order is on the way.
async def order_events(user_id: int, interval: float = POLL_SECONDS) -> AsyncIterator[dict]:
    """Ending when nothing is active lets an idle free database go to sleep."""
    seen: dict[int, str] = {}
    for _ in range(MAX_POLLS):
        statuses = await anyio.to_thread.run_sync(_statuses, user_id)
        for order_id, status in statuses:
            # Old finished orders are not news.
            if seen.get(order_id) != status and (order_id in seen or status in NEXT_STATUS):
                seen[order_id] = status
                yield {"type": "order", "id": order_id, "status": status}
        if not any(status in NEXT_STATUS for _, status in statuses):
            return
        await asyncio.sleep(interval)
