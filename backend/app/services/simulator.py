"""Stands in for the restaurant and the rider: moves orders along over time."""

import asyncio
import logging
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.models import Order, utcnow
from app.services.orders import NEXT_STATUS, move_status, orders_waiting

log = logging.getLogger(__name__)


# Move along every order that has waited long enough.
def advance_due_orders(session: Session, step: timedelta) -> int:
    """Move every order that has been in its status for at least `step`."""
    due = session.scalars(select(Order).where(
        Order.status.in_(NEXT_STATUS), Order.updated_at <= utcnow() - step)).all()
    return sum(move_status(session, order, NEXT_STATUS[order.status]) for order in due)


# One round, with its own session. Does nothing while no order is in progress.
def run_once(step: timedelta) -> None:
    if not orders_waiting.is_set():
        return
    orders_waiting.clear()  # first, so an order placed during this round sets it again
    try:
        with SessionLocal() as session:
            advance_due_orders(session, step)
            if session.scalar(select(Order.id).where(Order.status.in_(NEXT_STATUS)).limit(1)):
                orders_waiting.set()
    except Exception:
        orders_waiting.set()  # try again next time
        raise


# Repeat forever while the app runs.
async def run_simulator(step_seconds: int) -> None:
    step = timedelta(seconds=step_seconds)
    orders_waiting.set()  # look once at start: a restart may have left orders half way
    while True:
        await asyncio.sleep(min(step_seconds, 5))
        try:
            await asyncio.to_thread(run_once, step)  # database work off the event loop
        except Exception:  # a database hiccup must not stop the simulator
            log.exception("order simulator step failed")
