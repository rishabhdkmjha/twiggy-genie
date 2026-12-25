"""Background order simulator tick (also publishes status changes to chat subscribers)."""
import asyncio
import logging

from app.core.config import get_settings
from app.core.db import get_sessionmaker
from app.services.lifecycle import advance_all_active
from app.services.events import bus

logger = logging.getLogger(__name__)


def _tick() -> list[tuple[str, str, str]]:
    from sqlalchemy import select
    from app.models import Order
    with get_sessionmaker()() as db:
        moved = advance_all_active(db)
        out = []
        for oid, status in moved:
            out.append((db.get(Order, oid).user_id, oid, status))
        return out


async def run_simulator() -> None:
    interval = get_settings().sim_background_interval_seconds
    while True:
        try:
            # Reads reconcile elapsed transitions. Avoid idle database polling.
            moved = await asyncio.to_thread(_tick) if bus.has_listeners() else []
            for user_id, oid, status in moved:
                bus.publish(user_id, {"type": "order_status", "order_id": oid, "status": status})
        except asyncio.CancelledError:
            raise
        except Exception:  # keep the loop alive but never hide the failure
            logger.exception("simulator tick failed")
        await asyncio.sleep(interval)
