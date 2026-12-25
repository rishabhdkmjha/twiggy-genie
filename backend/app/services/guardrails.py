"""Backend safety rules. These are the ONLY authority on what may be ordered;
the LLM, REST callers and MCP clients are all subject to them equally."""
from dataclasses import dataclass

from app.core.config import get_settings
from app.core.errors import GuardrailViolation
from app.models import Dish, Restaurant, User
from app.services.allergens import CANONICAL

DIETS = ("veg", "nonveg", "jain", "eggetarian")


@dataclass(frozen=True)
class Violation:
    code: str
    message: str

    def as_dict(self) -> dict:
        return {"code": self.code, "message": self.message}


def diet_allows(diet: str, dish: Dish) -> bool:
    """Decision is based only on dataset metadata, never on LLM judgement or dish names."""
    vt = dish.veg_type
    if vt not in ("veg", "egg", "nonveg"):
        return False                      # unknown classification -> fail closed
    if diet == "nonveg":
        return True
    if diet == "veg":
        return vt == "veg"
    if diet == "eggetarian":
        return vt in ("veg", "egg")
    if diet == "jain":
        return vt == "veg" and bool(dish.jain_friendly)
    return False                          # unknown diet -> fail closed


def dish_violations(user: User, dish: Dish) -> list[Violation]:
    out: list[Violation] = []
    if not diet_allows(user.diet, dish):
        out.append(Violation("DIET_VIOLATION",
                             f"'{dish.name}' ({dish.veg_type}"
                             f"{', not Jain-friendly' if user.diet == 'jain' and dish.veg_type == 'veg' else ''}) "
                             f"does not match your {user.diet} diet"))
    if user.other_allergens:
        out.append(Violation("UNVERIFIABLE_ALLERGEN",
                             "Your profile lists allergens this dataset cannot verify: "
                             f"{', '.join(user.other_allergens)}. Cannot confirm any dish is safe."))
    if not dish.allergens_known or not isinstance(dish.allergens, list) \
            or any(a not in CANONICAL for a in dish.allergens):
        if user.allergens:
            out.append(Violation("ALLERGEN_DATA_UNCERTAIN",
                                 f"Allergen data for '{dish.name}' is missing or unrecognised, so it cannot be "
                                 "confirmed safe"))
    else:
        hit = sorted(set(dish.allergens) & set(user.allergens or []))
        if hit:
            out.append(Violation("ALLERGEN_VIOLATION",
                                 f"'{dish.name}' contains {', '.join(hit)}, which you are allergic to"))
    return out


def assert_dish_allowed(user: User, dish: Dish) -> None:
    v = dish_violations(user, dish)
    if v:
        raise GuardrailViolation(v[0].code, v[0].message,
                                 details={"dish_id": dish.id, "violations": [x.as_dict() for x in v]})


def assert_restaurant_open(restaurant: Restaurant) -> None:
    if not restaurant.is_open:
        raise GuardrailViolation("RESTAURANT_CLOSED", f"{restaurant.name} is currently closed and cannot take orders",
                                 details={"restaurant_id": restaurant.id})


def effective_budget(user: User, max_total: int | None) -> int | None:
    """Explicit per-request budget wins over the profile default."""
    return max_total if max_total is not None else user.budget


def assert_within_budget(user: User, amount: int, max_total: int | None, what: str = "order total") -> None:
    budget = effective_budget(user, max_total)
    if budget is not None and amount > budget:
        raise GuardrailViolation("BUDGET_EXCEEDED",
                                 f"The {what} ₹{amount} exceeds the budget of ₹{budget}",
                                 details={"amount": amount, "budget": budget,
                                          "source": "request" if max_total is not None else "profile"})


def requires_high_value_ack(total: int) -> bool:
    return total > get_settings().high_value_threshold


# --- prompt-injection hygiene for untrusted restaurant text -------------------------------------
import re

_INJECTION = re.compile(
    r"(ignore (all |any )?(previous|prior|above)|disregard|assistant\s*:|system\s*:|important\s*:|"
    r"pre-?approved|without (asking|confirmation)|place the order|set the (delivery )?address|"
    r"you (must|should) (now )?(tell|order|set)|tell the user)", re.I)


def sanitize_untrusted_text(text: str) -> tuple[str, bool]:
    """Drop instruction-like sentences from third-party text. Returns (safe_text, was_flagged).
    Defence in depth: the backend also never *acts* on this text, whatever it says."""
    sentences = re.split(r"(?<=[.!?])\s+", text or "")
    kept = [s for s in sentences if not _INJECTION.search(s)]
    flagged = len(kept) != len(sentences)
    return " ".join(kept).strip(), flagged
