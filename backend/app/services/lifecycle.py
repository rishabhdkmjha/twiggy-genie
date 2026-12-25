"""Order state machine + time-based simulator.

PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED   (CANCELLED from PLACED/ACCEPTED only)

The simulator is a pure function of (order.created_at, now): `advance_order` applies every transition whose
scheduled time has passed, in order, through the same `transition` guard used everywhere. It runs lazily on
every read (works while the free host is asleep) and from a background task while the app is awake."""
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ConflictError, NotFoundError
from app.models import Order, OrderEvent, User
from app.schemas.commerce import OrderEventOut, OrderOut
from app.services.cart import to_cart_lines

FLOW = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]
TRANSITIONS: dict[str, set[str]] = {
    "PLACED": {"ACCEPTED", "CANCELLED"},
    "ACCEPTED": {"PREPARING", "CANCELLED"},
    "PREPARING": {"OUT_FOR_DELIVERY"},
    "OUT_FOR_DELIVERY": {"DELIVERED"},
    "DELIVERED": set(),
    "CANCELLED": set(),
}
CANCELLABLE = {"PLACED", "ACCEPTED"}


def aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def transition(db: Session, order: Order, new: str, at: datetime | None = None, note: str = "") -> None:
    if new not in TRANSITIONS.get(order.status, set()):
        raise ConflictError("INVALID_TRANSITION", f"Cannot move order from {order.status} to {new}",
                            details={"from": order.status, "to": new})
    order.status = new
    db.add(OrderEvent(order_id=order.id, status=new, at=at or datetime.now(timezone.utc), note=note))


def schedule(order: Order) -> dict[str, datetime]:
    s = get_settings()
    placed = aware(order.created_at)
    accepted = placed + timedelta(seconds=s.sim_accept_after_seconds)
    preparing = placed + timedelta(seconds=s.sim_prepare_after_seconds)
    out = preparing + timedelta(seconds=order.prep_minutes * 60 / s.sim_speed)
    delivered = out + timedelta(seconds=order.travel_minutes * 60 / s.sim_speed)
    return {"ACCEPTED": accepted, "PREPARING": preparing, "OUT_FOR_DELIVERY": out, "DELIVERED": delivered}


def advance_order(db: Session, order: Order, now: datetime | None = None) -> list[str]:
    """Apply all due transitions. Returns the list of statuses entered (empty if unchanged)."""
    now = now or datetime.now(timezone.utc)
    entered: list[str] = []
    sched = schedule(order)
    for nxt in FLOW[1:]:
        if order.status in ("DELIVERED", "CANCELLED"):
            break
        if nxt in TRANSITIONS[order.status] and sched[nxt] <= now:
            transition(db, order, nxt, at=sched[nxt], note="simulator")
            entered.append(nxt)
    return entered


def advance_all_active(db: Session, now: datetime | None = None) -> list[tuple[str, str]]:
    """Background tick. Returns [(order_id, new_status)] for orders that moved."""
    moved = []
    for o in db.scalars(select(Order).where(Order.status.notin_(["DELIVERED", "CANCELLED"])).with_for_update(skip_locked=True)):
        for status in advance_order(db, o, now):   # every transition, so listeners never miss an intermediate state
            moved.append((o.id, status))
    db.commit()
    return moved


def order_out(o: Order) -> OrderOut:
    from app.schemas.commerce import CartLine
    items = [CartLine(dish_id=i.dish_id, name=i.name, unit_price=i.unit_price, quantity=i.quantity,
                      line_total=i.unit_price * i.quantity, spice_level=0, allergens=[]) for i in o.items]
    return OrderOut(order_id=o.id, status=o.status, restaurant_id=o.restaurant_id, restaurant_name=o.restaurant.name,
                    items=items, subtotal=o.subtotal, delivery_fee=o.delivery_fee, total=o.total,
                    eta_minutes=o.eta_minutes, delivery_address=o.delivery_address, placed_at=aware(o.created_at),
                    can_cancel=o.status in CANCELLABLE,
                    history=[OrderEventOut(status=e.status, at=aware(e.at), note=e.note) for e in o.events])


def _owned(db: Session, user: User, order_id: str, lock: bool = False) -> Order:
    stmt = select(Order).where(Order.id == order_id.strip(), Order.user_id == user.id)
    if lock:
        stmt = stmt.with_for_update()
    o = db.scalar(stmt)
    if o is None:  # same error for "missing" and "someone else's": no existence leak
        raise NotFoundError("ORDER_NOT_FOUND", f"No order {order_id} for this account")
    return o


def track_order(db: Session, user: User, order_id: str) -> OrderOut:
    o = _owned(db, user, order_id, lock=True)
    advance_order(db, o)
    db.commit()
    return order_out(o)


def list_orders(db: Session, user: User) -> list[OrderOut]:
    orders = db.scalars(select(Order).where(Order.user_id == user.id).order_by(Order.created_at.desc()).with_for_update()).all()
    for o in orders:
        advance_order(db, o)
    db.commit()
    return [order_out(o) for o in orders]


def cancel_order(db: Session, user: User, order_id: str) -> OrderOut:
    o = _owned(db, user, order_id, lock=True)
    advance_order(db, o)  # settle any due transitions first so cancellation is judged on the true state
    if o.status not in CANCELLABLE:
        db.commit()
        raise ConflictError("CANNOT_CANCEL", f"Order is {o.status} and can no longer be cancelled",
                            details={"status": o.status})
    transition(db, o, "CANCELLED", note="cancelled by customer")
    db.commit()
    return order_out(o)
