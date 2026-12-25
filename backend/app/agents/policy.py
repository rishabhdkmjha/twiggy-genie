"""Deterministic (non-LLM) conversation policy: confirmation detection, clarification, trace redaction.
These rules run in code, so they hold no matter which model is plugged in."""
import re

_NEG = re.compile(r"\b(no|not|don'?t|do not|never|cancel|stop|wait|hold on|change|instead|but|nahi|nahin)\b", re.I)
_Q = re.compile(r"\?\s*$")
_YES = re.compile(r"^\s*(yes|yep|yeah|yup|y|confirm(ed)?|confirmed|ok(ay)?|sure|go ahead|place (it|the order|order)|"
                  r"order it|do it|proceed|looks good|sounds good|that'?s? (fine|good|right|correct)|haan|ha|theek hai)"
                  r"([\s,.!]+(please|pls|thanks|thank you|place( it| the order)?|confirm(ed)?|go ahead|"
                  r"order( it)?|it|now))*[\s.!]*$", re.I)
_CONFIRM_PHRASE = re.compile(r"^\s*(please\s+)?(confirm|place|order)\s+(?:(?:my|the|this)\s+)?(order|it)\b[\s.!]*$", re.I)


def is_explicit_confirmation(text: str) -> bool:
    """Strict: a bare affirmation (or 'place the order') only. Questions, negations, or messages that add new
    content ('yes but make it two') are NOT confirmation."""
    t = (text or "").strip()
    if not t or len(t) > 60 or _Q.search(t) or _NEG.search(t):
        return False
    return bool(_YES.match(t) or _CONFIRM_PHRASE.match(t))


_FOODISH = re.compile(r"\b(usual|same as last time|biryani|paneer|chicken|mutton|dosa|idli|rice|curry|chaat|desserts?|sweets?|pizza|burger|thali|"
                      r"roll|noodles|chinese|south indian|north indian|seafood|salad|healthy|jain|veg|vegetarian|"
                      r"spicy|lunch|dinner|breakfast|snack|food|egg|fish|prawn|order from|restaurant|dal|roti|"
                      r"paratha|samosa|gulab|brownie|khichdi|upma|vada|tikka|masala|bhel|pav|dabeli|pani puri)\b", re.I)
_REF = re.compile(r"\b(make it|change (it|that)|swap|replace|instead|same|that one|those|it)\b", re.I)
_TRACK = re.compile(r"\b(track|status|where('?s| is) my|cancel)\b", re.I)


def needs_clarification(text: str, *, cart_empty: bool, has_context: bool) -> str | None:
    """Return ONE clarifying question for requests that are unsafe to act on, else None."""
    t = (text or "").strip()
    if is_explicit_confirmation(t) or _TRACK.search(t):
        return None
    if _REF.search(t) and cart_empty and not has_context:
        return "Make what two? Your cart is empty right now. Which dish or restaurant would you like to order?"
    if not _FOODISH.search(t) and cart_empty and not has_context:
        return ("Happy to help! What are you in the mood for: a cuisine (e.g. biryani, South Indian, Chinese), a "
                "particular dish, or a budget and delivery time?")
    return None


SENSITIVE_KEYS = {"confirmation_id", "authorization", "token", "password", "api_key", "bearer"}


def redact(obj):
    """Strip anything token-like from trace payloads."""
    if isinstance(obj, dict):
        return {k: ("[redacted]" if k.lower() in SENSITIVE_KEYS else redact(v)) for k, v in obj.items()}
    if isinstance(obj, list):
        return [redact(v) for v in obj]
    if isinstance(obj, str):
        return re.sub(r"tg_[A-Za-z0-9_\-]{10,}", "[redacted]", obj)
    return obj
