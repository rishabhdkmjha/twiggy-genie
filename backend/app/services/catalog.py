"""Restaurant search + menus. Safety filtering is applied here AND re-checked at cart/order time."""
import re

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import NotFoundError
from app.models import Dish, Restaurant, User
from app.schemas.commerce import (DishOut, ExcludedExample, MenuOut, RestaurantOut, SearchHit, SearchResult)
from app.services import eta as eta_svc
from app.services.guardrails import dish_violations, sanitize_untrusted_text

_STOP = {"a", "an", "the", "and", "or", "for", "me", "some", "with", "without", "no", "under", "food", "get",
         "order", "want", "please", "something", "any", "i", "my", "of", "in", "to", "dish", "dishes", "meal"}


def _tokens(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z]+", text.lower()) if t not in _STOP and len(t) > 1]


def _match(token: str, haystack: str) -> bool:
    # crude plural tolerance: "biryanis" matches "biryani"
    return token in haystack or (token.endswith("s") and token[:-1] in haystack)


def restaurant_out(db: Session, user: User, r: Restaurant, km: float | None = None) -> RestaurantOut:
    if km is None:
        km = eta_svc.distance_km(db, user, r)
    safe_desc, flagged = sanitize_untrusted_text(r.description)
    return RestaurantOut(id=r.id, name=r.name, city=r.city, cuisine=r.cuisine, description=safe_desc,
                         description_flagged=flagged, rating=r.rating, is_open=r.is_open, open_hours=r.open_hours,
                         price_band=r.price_band, distance_km=round(km, 2), travel_minutes=eta_svc.travel_minutes(km))


def dish_out(user: User, d: Dish, travel_min: int) -> DishOut:
    v = dish_violations(user, d)
    return DishOut(id=d.id, restaurant_id=d.restaurant_id, name=d.name, veg_type=d.veg_type,
                   jain_friendly=d.jain_friendly, spice_level=d.spice_level, allergens=list(d.allergens or []),
                   price=d.price, prep_minutes=d.prep_minutes, rating=d.rating, eta_minutes=d.prep_minutes + travel_min,
                   eligible=not v, blocked_reasons=[x.message for x in v])


def search_restaurants(db: Session, user: User, *, query: str | None = None, cuisine: str | None = None,
                       max_price: int | None = None, min_rating: float | None = None,
                       max_eta_minutes: int | None = None, city: str | None = None,
                       min_spice: int | None = None, max_spice: int | None = None, veg_only: bool = False,
                       dish_only: bool = False, include_closed: bool = False, limit: int = 8, dishes_per_restaurant: int = 4) -> SearchResult:
    city = (city or user.city).strip()
    stmt = select(Restaurant).options(selectinload(Restaurant.dishes)).where(Restaurant.city.ilike(city.replace("!", "!!").replace("%", "!%").replace("_", "!_"), escape="!"))
    if cuisine:
        stmt = stmt.where(Restaurant.cuisine.ilike(f"%{cuisine.strip()}%"))
    if min_rating is not None:
        stmt = stmt.where(Restaurant.rating >= min_rating)
    if not include_closed:
        stmt = stmt.where(Restaurant.is_open.is_(True))
    toks = _tokens(query or "")
    hits: list[tuple[float, int, SearchHit]] = []
    excluded_n, examples = 0, []
    location = None
    for r in db.scalars(stmt.order_by(Restaurant.id)).all():
        location = location or eta_svc.user_location(db, user, r.city)
        km = eta_svc.haversine_km(*location, r.lat, r.lng)
        tmin = eta_svc.travel_minutes(km)
        rest_blob = f"{r.name} {r.cuisine}".lower()
        matched: list[DishOut] = []
        for d in r.dishes:
            dish_blob = d.name.lower()
            if re.search(r"jamun|kulfi|cake|brownie|ice cream|rasmalai|jalebi|kheer|halwa|rasgulla|laddu|barfi|mousse|pudding|custard|sandesh|shrikhand|chikki|rabri", dish_blob):
                dish_blob += " dessert"
            if toks and not all(_match(t, dish_blob) for t in toks) and (
                    dish_only or not all(_match(t, rest_blob) for t in toks)):
                continue
            if veg_only and d.veg_type != "veg":
                continue
            if max_price is not None and d.price > max_price:
                continue
            if min_spice is not None and d.spice_level < min_spice:
                continue
            if max_spice is not None and d.spice_level > max_spice:
                continue
            if max_eta_minutes is not None and d.prep_minutes + tmin > max_eta_minutes:
                continue
            out = dish_out(user, d, tmin)
            if not out.eligible:
                excluded_n += 1
                if len(examples) < 3:
                    examples.append(ExcludedExample(dish=d.name, restaurant=r.name, reason=out.blocked_reasons[0]))
                continue
            matched.append(out)
        if not matched:
            continue
        matched.sort(key=lambda x: (-x.rating, x.price))
        hits.append((r.rating, min(m.eta_minutes for m in matched),
                     SearchHit(restaurant=restaurant_out(db, user, r, km), dishes=matched[:dishes_per_restaurant])))
    hits.sort(key=lambda h: (-h[0], h[1]))
    total = len(hits)
    return SearchResult(results=[h[2] for h in hits[:limit]], total_restaurants=total,
                        excluded_by_safety_count=excluded_n, excluded_examples=examples,
                        applied_filters=dict(city=city, query=query, cuisine=cuisine, max_price=max_price,
                                             min_rating=min_rating, max_eta_minutes=max_eta_minutes,
                                             min_spice=min_spice, max_spice=max_spice, veg_only=veg_only, diet=user.diet,
                                             allergens=list(user.allergens or [])))


def get_restaurant(db: Session, restaurant_id: str) -> Restaurant:
    r = db.get(Restaurant, restaurant_id.strip().upper())
    if r is None:
        raise NotFoundError("RESTAURANT_NOT_FOUND", f"No restaurant with id {restaurant_id}")
    return r


def get_menu(db: Session, user: User, restaurant_id: str) -> MenuOut:
    r = get_restaurant(db, restaurant_id)
    tmin = eta_svc.travel_minutes(eta_svc.distance_km(db, user, r))
    dishes = sorted(r.dishes, key=lambda d: d.id)
    return MenuOut(restaurant=restaurant_out(db, user, r), dishes=[dish_out(user, d, tmin) for d in dishes])
