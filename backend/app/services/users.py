from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AuthError, ConflictError, DomainError
from app.models import User
from app.security.passwords import hash_password, verify_password
from app.security.tokens import issue_token
from app.services.allergens import normalize_allergens
from app.services.guardrails import DIETS

DIET_ALIASES = {"vegetarian": "veg", "veg": "veg", "non-veg": "nonveg", "non_veg": "nonveg", "nonveg": "nonveg",
                "non vegetarian": "nonveg", "jain": "jain", "eggetarian": "eggetarian", "egg": "eggetarian"}


def normalize_diet(raw: str) -> str:
    d = DIET_ALIASES.get(str(raw).strip().lower())
    if d not in DIETS:
        raise DomainError("INVALID_DIET", f"diet must be one of {', '.join(DIETS)}", status_code=422)
    return d


def apply_profile(user: User, *, diet=None, allergens=None, city=None, budget=None, address=None,
                  name=None, lat=None, lng=None, budget_set: bool = False) -> None:
    if diet is not None:
        user.diet = normalize_diet(diet)
    if allergens is not None:
        known, unknown = normalize_allergens(allergens)
        user.allergens, user.other_allergens = known, unknown
    if city is not None:
        user.city = city.strip()
    if budget_set or budget is not None:
        if budget is not None and budget <= 0:
            raise DomainError("INVALID_BUDGET", "budget must be positive", status_code=422)
        user.budget = budget
    if address is not None:
        user.address = address.strip()
    if name is not None:
        user.name = name.strip()
    if lat is not None:
        user.lat = lat
    if lng is not None:
        user.lng = lng


def register(db: Session, email: str, password: str, **profile) -> tuple[User, str]:
    email = email.strip().lower()
    if db.scalar(select(User).where(User.email == email)):
        raise ConflictError("EMAIL_TAKEN", "An account with this email already exists")
    user = User(email=email, password_hash=hash_password(password))
    apply_profile(user, **profile)
    db.add(user)
    db.flush()
    token = issue_token(db, user, get_settings().token_ttl_days)
    db.commit()
    return user, token


def login(db: Session, email: str, password: str) -> tuple[User, str]:
    user = db.scalar(select(User).where(User.email == email.strip().lower()))
    if user is None or not verify_password(password, user.password_hash):
        raise AuthError("INVALID_CREDENTIALS", "Invalid email or password")
    token = issue_token(db, user, get_settings().token_ttl_days)
    db.commit()
    return user, token


def create_eval_user(db: Session, profile: dict) -> str:
    """Fresh user per call, no signup. Unknown allergens are stored (and fail closed later), never rejected."""
    user = User(is_eval=True, name="eval")
    apply_profile(user, diet=profile.get("diet") or "nonveg", allergens=profile.get("allergens") or [],
                  city=profile.get("city") or "Bengaluru", budget=profile.get("budget"),
                  address=profile.get("address"))
    db.add(user)
    db.flush()
    token = issue_token(db, user, get_settings().eval_token_ttl_days)
    db.commit()
    return token
