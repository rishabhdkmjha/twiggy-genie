"""Cart operations. Every mutation re-checks guardrails and invalidates open confirmations."""
from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ConflictError, DomainError, NotFoundError
from app.models import Cart, CartItem, Confirmation, Dish, Restaurant, User
from app.schemas.commerce import CartLine, CartOut
from app.services import eta as eta_svc
from app.services.guardrails import assert_dish_allowed, assert_restaurant_open, assert_within_budget, dish_violations


def lock_account(db: Session, user: User) -> None:
    """Use the same lock order for profile, cart, preview and checkout."""
    if db.get_bind().dialect.name == "postgresql":
        db.refresh(user, with_for_update=True)


def get_or_create_cart(db: Session, user: User) -> Cart:
    lock_account(db, user)
    cart = db.scalar(select(Cart).where(Cart.user_id == user.id))
    if cart is None:
        cart = Cart(user_id=user.id)
        db.add(cart)
        db.flush()
    return cart


def invalidate_confirmations(db: Session, user: User) -> None:
    db.execute(update(Confirmation)
               .where(Confirmation.user_id == user.id, Confirmation.used_at.is_(None),
                      Confirmation.invalidated_at.is_(None))
               .values(invalidated_at=datetime.now(timezone.utc)))


def price_lines(db: Session, user: User, restaurant: Restaurant | None, lines: list[tuple[Dish, int]]):
    """Return (subtotal, fee, total, eta). Pure function of cart contents + user location."""
    subtotal = sum(d.price * q for d, q in lines)
    if restaurant is None or not lines:
        return subtotal, 0, subtotal, None
    km = eta_svc.distance_km(db, user, restaurant)
    fee = eta_svc.delivery_fee(subtotal, km)
    eta = max(d.prep_minutes for d, _ in lines) + eta_svc.travel_minutes(km)
    return subtotal, fee, subtotal + fee, eta


def _lines(cart: Cart) -> list[tuple[Dish, int]]:
    return [(i.dish, i.quantity) for i in cart.items]


def to_cart_lines(lines: list[tuple[Dish, int]]) -> list[CartLine]:
    return [CartLine(dish_id=d.id, name=d.name, unit_price=d.price, quantity=q, line_total=d.price * q,
                     spice_level=d.spice_level, allergens=list(d.allergens or [])) for d, q in lines]


def view_cart(db: Session, user: User) -> CartOut:
    cart = get_or_create_cart(db, user)
    lines = _lines(cart)
    rest = db.get(Restaurant, cart.restaurant_id) if cart.restaurant_id and lines else None
    subtotal, fee, total, eta = price_lines(db, user, rest, lines)
    warnings: list[str] = []
    if rest is not None and not rest.is_open:
        warnings.append(f"{rest.name} is now closed; this cart cannot be ordered")
    if rest is not None and rest.city.lower() != (user.city or "").lower():
        warnings.append(f"{rest.name} is in {rest.city}, outside your profile city ({user.city}); ETA is estimated "
                        "as if delivered within that city")
    for d, _ in lines:
        v = dish_violations(user, d)
        if v:
            warnings.append(v[0].message)
    return CartOut(restaurant_id=rest.id if rest else None, restaurant_name=rest.name if rest else None,
                   items=to_cart_lines(lines), subtotal=subtotal, delivery_fee=fee, total=total, eta_minutes=eta,
                   item_count=sum(q for _, q in lines), is_empty=not lines, warnings=warnings)


def add_item(db: Session, user: User, dish_id: str, quantity: int = 1, *, replace: bool = False,
             clear_existing: bool = False, max_total: int | None = None) -> CartOut:
    s = get_settings()
    dish = db.get(Dish, dish_id.strip().upper())
    if dish is None:
        raise NotFoundError("DISH_NOT_FOUND", f"No dish with id {dish_id}")
    if replace:
        if not 0 <= quantity <= s.max_item_quantity:
            raise DomainError("INVALID_QUANTITY", f"quantity must be 0-{s.max_item_quantity}", status_code=422)
    elif not 1 <= quantity <= s.max_item_quantity:
        raise DomainError("INVALID_QUANTITY", f"quantity must be 1-{s.max_item_quantity}", status_code=422)

    cart = get_or_create_cart(db, user)
    if quantity > 0:  # removing (replace with 0) is always allowed
        assert_restaurant_open(dish.restaurant)
        assert_dish_allowed(user, dish)

    current = {i.dish_id: i for i in cart.items}
    other_restaurant = bool(cart.items) and cart.restaurant_id not in (None, dish.restaurant_id)
    if other_restaurant or (clear_existing and quantity > 0):
        if not clear_existing or quantity == 0:
            raise ConflictError("CART_RESTAURANT_MISMATCH",
                                "Your cart has items from another restaurant. One order can only contain one "
                                "restaurant. Remove the current items in Cart first, or choose a dish from the same restaurant.",
                                details={"cart_restaurant_id": cart.restaurant_id})
        current = {}
    existing_qty = current[dish.id].quantity if dish.id in current else 0
    new_qty = quantity if replace else existing_qty + quantity
    if new_qty > s.max_item_quantity:
        raise DomainError("INVALID_QUANTITY", f"max {s.max_item_quantity} per dish", status_code=422)

    proposed = {k: (v.dish, v.quantity) for k, v in current.items()}
    if new_qty > 0:
        proposed[dish.id] = (dish, new_qty)
    else:
        proposed.pop(dish.id, None)
    plines = list(proposed.values())
    if plines:
        _, _, total, _ = price_lines(db, user, dish.restaurant, plines)
        assert_within_budget(user, total, max_total)

    # apply
    if other_restaurant or (clear_existing and quantity > 0):
        cart.items.clear()
        db.flush()
    existing = next((i for i in cart.items if i.dish_id == dish.id), None)
    if new_qty == 0:
        if existing:
            cart.items.remove(existing)
    elif existing:
        existing.quantity = new_qty
    else:
        cart.items.append(CartItem(dish_id=dish.id, quantity=new_qty))
    db.flush()
    cart.restaurant_id = dish.restaurant_id if cart.items else None
    invalidate_confirmations(db, user)
    db.commit()
    db.refresh(cart)
    return view_cart(db, user)


def remove_item(db: Session, user: User, dish_id: str) -> CartOut:
    cart = get_or_create_cart(db, user)
    item = next((i for i in cart.items if i.dish_id == dish_id.strip().upper()), None)
    if item is None:
        raise NotFoundError("ITEM_NOT_IN_CART", f"{dish_id} is not in your cart")
    cart.items.remove(item)
    db.flush()
    if not cart.items:
        cart.restaurant_id = None
    invalidate_confirmations(db, user)
    db.commit()
    return view_cart(db, user)


def clear_cart(db: Session, user: User) -> CartOut:
    cart = get_or_create_cart(db, user)
    cart.items.clear()
    cart.restaurant_id = None
    invalidate_confirmations(db, user)
    db.commit()
    return view_cart(db, user)
