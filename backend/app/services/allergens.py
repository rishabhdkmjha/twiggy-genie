"""Allergen vocabulary + normalisation. Dataset tokens are singular snake_case."""
CANONICAL = ("dairy", "gluten", "soy", "peanut", "tree_nut", "egg", "shellfish")

_SYNONYMS: dict[str, str] = {
    "peanut": "peanut", "peanuts": "peanut", "groundnut": "peanut", "groundnuts": "peanut",
    "tree_nut": "tree_nut", "tree_nuts": "tree_nut", "treenut": "tree_nut", "treenuts": "tree_nut",
    "nut": "tree_nut", "nuts": "tree_nut", "almond": "tree_nut", "almonds": "tree_nut",
    "cashew": "tree_nut", "cashews": "tree_nut", "walnut": "tree_nut", "walnuts": "tree_nut",
    "pistachio": "tree_nut", "pistachios": "tree_nut", "hazelnut": "tree_nut", "hazelnuts": "tree_nut",
    "dairy": "dairy", "milk": "dairy", "lactose": "dairy", "cheese": "dairy", "paneer": "dairy",
    "gluten": "gluten", "wheat": "gluten",
    "soy": "soy", "soya": "soy", "soybean": "soy", "soybeans": "soy",
    "egg": "egg", "eggs": "egg",
    "shellfish": "shellfish", "prawn": "shellfish", "prawns": "shellfish", "shrimp": "shellfish",
    "crab": "shellfish", "lobster": "shellfish",
}


def _key(raw: str) -> str:
    return " ".join(str(raw).strip().lower().replace("-", " ").replace("_", " ").split())


def normalize_allergen(raw: str) -> str | None:
    k = _key(raw)
    return _SYNONYMS.get(k) or _SYNONYMS.get(k.replace(" ", "_")) or _SYNONYMS.get(k.replace(" ", ""))


def normalize_allergens(raw_list: list[str] | None) -> tuple[list[str], list[str]]:
    """Return (canonical tokens, unrecognised raw strings). Never silently drops input."""
    known: list[str] = []
    unknown: list[str] = []
    for raw in raw_list or []:
        if not str(raw).strip():
            continue
        canon = normalize_allergen(raw)
        if canon is None:
            unknown.append(str(raw).strip())
        elif canon not in known:
            known.append(canon)
    return known, unknown
