"""Delivery ETA = preparation time + distance-based travel time.

travel_minutes = ceil( road_factor * haversine_km / courier_speed_kmph * 60 ) + handoff_minutes
(defaults: road factor 1.3 for non-straight roads, 20 km/h average courier speed in city traffic,
5 minutes for pickup handoff + doorstep). If the user has no coordinates we use the centroid of
that city's restaurants as the delivery point, so ETA still varies per restaurant."""
import math

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import Restaurant, User


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0088
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi, dl = p2 - p1, math.radians(lng2 - lng1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def city_centroid(db: Session, city: str) -> tuple[float, float]:
    lat, lng = db.execute(select(func.avg(Restaurant.lat), func.avg(Restaurant.lng))
                          .where(func.lower(Restaurant.city) == city.lower())).one()
    if lat is None:
        raise ValueError(f"No restaurants known in city {city!r}")
    return float(lat), float(lng)


def user_location(db: Session, user: User, restaurant_city: str | None = None) -> tuple[float, float]:
    """Delivery point. Cross-city orders (user's profile city != restaurant city) are estimated as if delivered
    inside the restaurant's city, so ETAs stay realistic instead of thousands of minutes; carts show a warning."""
    if restaurant_city and restaurant_city.lower() != (user.city or "").lower():
        return city_centroid(db, restaurant_city)
    if user.lat is not None and user.lng is not None:
        return user.lat, user.lng
    return city_centroid(db, user.city)


def distance_km(db: Session, user: User, restaurant: Restaurant) -> float:
    lat, lng = user_location(db, user, restaurant.city)
    return haversine_km(lat, lng, restaurant.lat, restaurant.lng)


def travel_minutes(km: float) -> int:
    s = get_settings()
    return math.ceil(s.road_factor * km / s.courier_speed_kmph * 60) + s.handoff_minutes


def delivery_fee(subtotal: int, km: float) -> int:
    s = get_settings()
    if subtotal >= s.free_delivery_subtotal:
        return 0
    return min(60, round(15 + 3 * km))
