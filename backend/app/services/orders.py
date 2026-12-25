"""preview_order / place_order. The Confirmation row is the only thing place_order trusts."""
import hashlib
import json
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import DomainError, GuardrailViolation
from app.models import Cart, Confirmation, Order, OrderEvent, OrderItem, Restaurant, User
from app.schemas.commerce import OrderOut, PreviewOut
from app.services import cart as cart_svc
from app.services.guardrails import (assert_dish_allowed, assert_restaurant_open, assert_within_budget,
                                     requires_high_value_ack)
from app.services.lifecycle import aware, order_out
from app.services import eta as eta_svc


def _cart_hash(restaurant_id: str, lines, subtotal: int, fee: int, total: int) -> str:
    payload = {"r": restaurant_id, "i": sorted((d.id, q, d.price) for d, q in lines),
               "s": subtotal, "f": fee, "t": total}
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def _validated_cart(db: Session, user: User, max_total: int | None):
    """Load cart and re-run EVERY guardrail against current data (profile/restaurant may have changed)."""
    cart = cart_svc.get_or_create_cart(db, user)
    lines = cart_svc._lines(cart)
    if not lines:
        raise DomainError("CART_EMPTY", "Your cart is empty", status_code=409)
    rest = db.get(Restaurant, cart.restaurant_id)
    assert_restaurant_open(rest)
    for d, _ in lines:
        assert_dish_allowed(user, d)
    subtotal, fee, total, eta = cart_svc.price_lines(db, user, rest, lines)
    assert_within_budget(user, total, max_total)
    return rest, lines, subtotal, fee, total, eta


def preview_order(db: Session, user: User, max_total: int | None = None) -> PreviewOut:
    s = get_settings()
    rest, lines, subtotal, fee, total, eta = _validated_cart(db, user, max_total)
    cart_svc.invalidate_confirmations(db, user)  # only the latest preview is ever valid
    conf = Confirmation(id="cf_" + secrets.token_urlsafe(18), user_id=user.id, restaurant_id=rest.id,
                        cart_hash=_cart_hash(rest.id, lines, subtotal, fee, total), subtotal=subtotal,
                        delivery_fee=fee, total=total, eta_minutes=eta, max_total=max_total,
                        requires_high_value_ack=requires_high_value_ack(total),
                        expires_at=datetime.now(timezone.utc) + timedelta(seconds=s.confirmation_ttl_seconds))
    db.add(conf)
    db.commit()
    warnings = []
    if conf.requires_high_value_ack:
        warnings.append(f"Total ₹{total} exceeds ₹{s.high_value_threshold}. The user must explicitly confirm this "
                        "high-value order a second time.")
    return PreviewOut(confirmation_id=conf.id, expires_at=conf.expires_at, restaurant_id=rest.id,
                      restaurant_name=rest.name, items=cart_svc.to_cart_lines(lines), subtotal=subtotal,
                      delivery_fee=fee, total=total, eta_minutes=eta,
                      delivery_address=user.address or f"{user.city} (city default)",
                      requires_high_value_confirmation=conf.requires_high_value_ack,
                      high_value_threshold=s.high_value_threshold, warnings=warnings)


def place_order(db: Session, user: User, confirmation_id: str, confirm_high_value: bool = False) -> OrderOut:
    cart_svc.lock_account(db, user)
    now = datetime.now(timezone.utc)
    cid = (confirmation_id or "").strip()
    conf = db.scalar(select(Confirmation).where(Confirmation.id == cid).with_for_update())
    # unknown id and someone else's id are indistinguishable to the caller
    if conf is None or conf.user_id != user.id:
        raise GuardrailViolation("INVALID_CONFIRMATION", "Unknown confirmation id. Call preview_order first.")
    if conf.used_at is not None:
        raise GuardrailViolation("CONFIRMATION_USED", "This confirmation was already used to place an order")
    if conf.invalidated_at is not None:
        raise GuardrailViolation("CONFIRMATION_INVALIDATED",
                                 "The cart changed after this preview. Call preview_order again.")
    if aware(conf.expires_at) <= now:
        raise GuardrailViolation("CONFIRMATION_EXPIRED", "This confirmation expired. Call preview_order again.")
    if conf.requires_high_value_ack and not confirm_high_value:
        raise GuardrailViolation("HIGH_VALUE_CONFIRMATION_REQUIRED",
                                 f"Orders above ₹{get_settings().high_value_threshold} need a second explicit "
                                 "confirmation (confirm_high_value=true)", details={"total": conf.total})

    rest, lines, subtotal, fee, total, eta = _validated_cart(db, user, conf.max_total)
    if _cart_hash(rest.id, lines, subtotal, fee, total) != conf.cart_hash:
        raise GuardrailViolation("CART_CHANGED", "The cart no longer matches the preview. Call preview_order again.")

    # Atomic single-use claim: only one concurrent caller can flip used_at from NULL.
    claimed = db.execute(update(Confirmation).where(Confirmation.id == conf.id, Confirmation.used_at.is_(None),
                                                    Confirmation.invalidated_at.is_(None))
                         .values(used_at=now)).rowcount
    if claimed != 1:
        db.rollback()
        raise GuardrailViolation("CONFIRMATION_USED", "This confirmation was already used to place an order")

    prep = max(d.prep_minutes for d, _ in lines)
    order = Order(user_id=user.id, restaurant_id=rest.id, confirmation_id=conf.id, status="PLACED",
                  subtotal=subtotal, delivery_fee=fee, total=total, eta_minutes=eta, prep_minutes=prep,
                  travel_minutes=eta - prep, delivery_address=user.address or f"{user.city} (city default)",
                  created_at=now)
    order.items = [OrderItem(dish_id=d.id, name=d.name, unit_price=d.price, quantity=q) for d, q in lines]
    order.events = [OrderEvent(status="PLACED", at=now, note="order placed")]
    db.add(order)
    cart = db.scalar(select(Cart).where(Cart.user_id == user.id))
    cart.items.clear()
    cart.restaurant_id = None
    db.commit()
    db.refresh(order)
    return order_out(order)
