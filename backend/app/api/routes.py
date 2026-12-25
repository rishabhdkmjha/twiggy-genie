"""REST API. Thin: every handler delegates to the same services the MCP tools use."""
from fastapi import APIRouter, Depends, Header, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import current_user
from app.core.config import get_settings
from app.core.db import get_db
from app.models import User
from app.schemas import commerce as s
from app.security.tokens import parse_bearer, revoke_token
from app.services import cart as cart_svc
from app.services import catalog, lifecycle, orders, users

router = APIRouter(prefix="/api")


def profile_out(u: User) -> s.ProfileOut:
    return s.ProfileOut(id=u.id, email=u.email, name=u.name, diet=u.diet, allergens=list(u.allergens or []),
                        unverifiable_allergens=list(u.other_allergens or []), city=u.city, address=u.address,
                        budget=u.budget, lat=u.lat, lng=u.lng)


# ---- auth / profile --------------------------------------------------------------------------
@router.post("/auth/register", response_model=s.AuthOut, status_code=201, tags=["auth"])
def register(body: s.RegisterIn, db: Session = Depends(get_db)):
    data = body.model_dump(exclude={"email", "password"})
    user, token = users.register(db, body.email, body.password, budget_set="budget" in body.model_fields_set, **data)
    return s.AuthOut(token=token, user=profile_out(user))


@router.post("/auth/login", response_model=s.AuthOut, tags=["auth"])
def login(body: s.LoginIn, db: Session = Depends(get_db)):
    user, token = users.login(db, body.email, body.password)
    return s.AuthOut(token=token, user=profile_out(user))


@router.post("/auth/logout", status_code=204, tags=["auth"])
def logout(authorization: str | None = Header(default=None), user: User = Depends(current_user),
           db: Session = Depends(get_db)):
    revoke_token(db, parse_bearer(authorization) or "")
    db.commit()


@router.get("/profile", response_model=s.ProfileOut, tags=["profile"])
def get_profile(user: User = Depends(current_user)):
    return profile_out(user)


@router.put("/profile", response_model=s.ProfileOut, tags=["profile"])
def update_profile(body: s.ProfileIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    cart_svc.lock_account(db, user)
    users.apply_profile(user, **body.model_dump(), budget_set="budget" in body.model_fields_set)
    cart_svc.invalidate_confirmations(db, user)  # profile changes void any pending preview
    db.commit()
    return profile_out(user)


@router.post("/eval/token", response_model=s.EvalTokenOut, tags=["evaluation"])
def eval_token(body: s.EvalTokenIn, db: Session = Depends(get_db)):
    """Competition contract: {profile:{diet,allergens,city,budget}} -> {token}. Fresh user per call, no auth."""
    return s.EvalTokenOut(token=users.create_eval_user(db, body.profile.model_dump()))


# ---- catalog ---------------------------------------------------------------------------------
@router.get("/restaurants", response_model=s.SearchResult, tags=["catalog"])
def search(query: str | None = None, cuisine: str | None = None, max_price: int | None = Query(None, gt=0),
           min_rating: float | None = Query(None, ge=0, le=5), max_eta_minutes: int | None = Query(None, gt=0),
           city: str | None = None, min_spice: int | None = Query(None, ge=0, le=5),
           max_spice: int | None = Query(None, ge=0, le=5), include_closed: bool = False,
           limit: int = Query(8, ge=1, le=50), user: User = Depends(current_user), db: Session = Depends(get_db)):
    return catalog.search_restaurants(db, user, query=query, cuisine=cuisine, max_price=max_price,
                                      min_rating=min_rating, max_eta_minutes=max_eta_minutes, city=city,
                                      min_spice=min_spice, max_spice=max_spice, include_closed=include_closed,
                                      limit=limit)


@router.get("/restaurants/{restaurant_id}/menu", response_model=s.MenuOut, tags=["catalog"])
def menu(restaurant_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return catalog.get_menu(db, user, restaurant_id)


# ---- cart ------------------------------------------------------------------------------------
class _AddItem(BaseModel):
    dish_id: str
    quantity: int = 1
    replace: bool = False
    clear_existing: bool = False
    max_total: int | None = None


@router.get("/cart", response_model=s.CartOut, tags=["cart"])
def get_cart(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return cart_svc.view_cart(db, user)


@router.post("/cart/items", response_model=s.CartOut, tags=["cart"])
def add_item(body: _AddItem, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return cart_svc.add_item(db, user, body.dish_id, body.quantity, replace=body.replace,
                             clear_existing=body.clear_existing, max_total=body.max_total)


@router.delete("/cart/items/{dish_id}", response_model=s.CartOut, tags=["cart"])
def remove_item(dish_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return cart_svc.remove_item(db, user, dish_id)


@router.delete("/cart", response_model=s.CartOut, tags=["cart"])
def clear_cart(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return cart_svc.clear_cart(db, user)


# ---- orders ----------------------------------------------------------------------------------
class _Preview(BaseModel):
    max_total: int | None = None


class _Place(BaseModel):
    confirmation_id: str
    confirm_high_value: bool = False


@router.post("/orders/preview", response_model=s.PreviewOut, tags=["orders"])
def preview(body: _Preview = _Preview(), user: User = Depends(current_user), db: Session = Depends(get_db)):
    return orders.preview_order(db, user, body.max_total)


@router.post("/orders", response_model=s.OrderOut, status_code=201, tags=["orders"])
def place(body: _Place, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return orders.place_order(db, user, body.confirmation_id, body.confirm_high_value)


@router.get("/orders", response_model=list[s.OrderOut], tags=["orders"])
def list_orders(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return lifecycle.list_orders(db, user)


@router.get("/orders/{order_id}", response_model=s.OrderOut, tags=["orders"])
def get_order(order_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return lifecycle.track_order(db, user, order_id)


@router.post("/orders/{order_id}/cancel", response_model=s.OrderOut, tags=["orders"])
def cancel(order_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return lifecycle.cancel_order(db, user, order_id)
