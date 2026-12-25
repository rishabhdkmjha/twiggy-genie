"""Deterministic rule-based planner behind the same LLMProvider interface.

NOT an LLM. It exists so the whole stack (runtime gates -> MCP over HTTP -> guardrails -> DB) can be exercised and
evaluated reproducibly without an API key. Evaluation reports label it `rule-based` and keep its numbers separate
from real-LLM numbers (never blended). It parses the request with regexes and drives the real MCP tools."""
import difflib
import json
import re
from dataclasses import dataclass, field

from app.agents.types import LLMMessage, LLMResponse, ToolCall, ToolSpec

_NUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
        "ek": 1, "do": 2, "teen": 3}
_CUISINES = {"chinese": "Chinese", "south indian": "South Indian", "north indian": "North Indian",
             "seafood": "Seafood", "healthy": "Healthy", "street food": "Street Food", "dessert": "Desserts",
             "desserts": "Desserts", "sweet": "Desserts", "sweets": "Desserts"}
_DROP = re.compile(r"(\b(no|without|free of|avoid)\s+[a-z_ ]{2,14}?(?=[,.]|\s+(and|under|below|i)\b|$)|"
                   r"\ballergic to [a-z_ ]+|\b[a-z_]+[ -]free\b|\bi('| a)?m (?!allergic)(a )?\w+\b|\bi am (?!allergic)(a )?\w+\b|"
                   r"\b(under|below|within|upto|up to|less than|max)\s*(₹|rs\.?|inr)?\s*\d+(\s*(minutes|min))?|"
                   r"\barrives? in \d+ ?(minutes|min)?|\bin \d+ ?(minutes|min)|₹\s*\d+)", re.I)
_STOP = set("""a an the and or for me some something please i want get order give need like to from with of my
 vegetarian veg nonveg non jain food meal dish dishes lunch dinner breakfast spicy hot mild light office make it
 would can could you just whatever they recommend nice good best arrives deliver delivered fast quick cheap
 under below within upto budget total is are in on at this that these those kind type any want's gimme
 am im allergic which will be has have do up so then also there their your our office party team home today tonight tomorrow now""".split())


@dataclass
class Req:
    text: str
    budget: int | None = None
    eta: int | None = None
    min_spice: int | None = None
    max_spice: int | None = None
    qty: int = 1
    cuisine: str | None = None
    query: str | None = None
    restaurant: str | None = None
    kind: str = "order"
    extras: dict = field(default_factory=dict)


def parse(text: str) -> Req:
    t = text.lower().strip()
    t = re.sub(r"\b(ek|do|teen)\s+(?=paneer|dosa|biryani|idli|samosa)", lambda m: str(_NUM[m[1]]) + " ", t)
    t = re.sub(r"\b(chahiye|mujhe|bhai|mangao|karo|kar do|de do)\b", " ", t)
    t = re.sub(r"(\d+)\s*(?:rupaye|rupees)?\s*ke andar", r"under \1", t)
    t = re.sub(r"\b(show|find|browse|list|suggest|recommend)\b", " ", t)
    r = Req(text=text)
    if re.search(r"\bcancel\b", t):
        r.kind = "cancel"
    elif re.search(r"\b(track|status|where('?s| is) my)\b", t):
        r.kind = "track"
    elif re.search(r"\b(swap|replace|instead)\b|less spicy|something (milder|less)", t):
        r.kind = "swap"
    elif re.search(r"\bmake it\b|\bchange (it|the quantity)\b", t) and not re.search(r"\border\b", t):
        r.kind = "quantity"
    m = re.search(r"(?:under|below|within|upto|up to|less than|max(?:imum)?|budget(?: of)?)\s*(?:₹|rs\.?|inr)?\s*(\d+)(?!\d|\s*(?:min|minutes))", t) \
        or re.search(r"(?:₹|rs\.?|inr)\s*(\d+)", t)
    if m:
        r.budget = int(m.group(1))
    m = re.search(r"(?:in|within|under|arrives? in)\s*(\d+)\s*(?:min|minutes)", t)
    if m:
        r.eta = int(m.group(1))
    if re.search(r"less spicy|milder|\bmild\b|not spicy", t):
        r.max_spice = 2
    elif re.search(r"\bspicy\b|\bhot\b", t):
        r.min_spice = 3
    qty_text = _DROP.sub(" ", t)
    for pat in (r"\bmake it (\w+)", r"\bfor (one|two|three|four|five|six|seven|eight|nine|ten|\d+)\b",
                r"\b(\d+)\s+(?!min|minutes|rupees)[a-z]", r"\b(one|two|three|four|five|six|seven|eight|nine|ten)\b"):
        m = re.search(pat, qty_text)
        if m:
            w = m.group(1)
            if w.isdigit():
                r.qty = int(w)
                break
            if w in _NUM:
                r.qty = _NUM[w]
                break
    for k, v in _CUISINES.items():
        if re.search(rf"\b{k}\b", t):
            r.cuisine = v
            break
    m = re.search(r"\bfrom ([a-z' ]+?\s*\d+|[a-z' ]+?)(?:,|\.|$|\s+(?:whatever|please|and)\b)", t)
    if m and r.kind == "order":
        r.restaurant = m.group(1).strip()
    cleaned = _DROP.sub(" ", t)
    for phrase, cuisine in _CUISINES.items():
        if cuisine == r.cuisine:
            cleaned = re.sub(rf"\b{phrase}\b", " ", cleaned)
    if r.restaurant:
        cleaned = cleaned.replace(r.restaurant, " ")
    toks = [w for w in re.findall(r"[a-z]+", cleaned) if w not in _STOP and w not in _NUM and w not in _CUISINES
            and w not in ("from", "for", "cuisine", "chinese")]
    r.query = " ".join(toks) or None
    return r


def _tool_log(messages: list[LLMMessage]):
    """[(name, args, data|None, is_error)] for the current turn (after the last user message)."""
    i = max(k for k, m in enumerate(messages) if m.role == "user")
    out, pending = [], {}
    for m in messages[i + 1:]:
        if m.role == "assistant":
            for c in m.tool_calls:
                pending[c.id] = c
        elif m.role == "tool":
            c = pending.get(m.tool_call_id)
            try:
                data = json.loads(m.text)
            except ValueError:
                data = None
            out.append((c.name if c else m.tool_name, c.args if c else {}, data, m.is_error))
    return messages[i].text, out


def _dishes(search: dict) -> list[dict]:
    flat = [d for h in search.get("results", []) for d in h["dishes"]]
    return sorted(flat, key=lambda d: (-d["rating"], d["price"]))


class RuleBasedProvider:
    name = "rule-based"
    is_llm = False

    async def generate(self, system: str, messages: list[LLMMessage], tools: list[ToolSpec], state: dict) -> LLMResponse:
        text, log = _tool_log(messages)
        r = parse(text)
        names = [n for n, *_ in log]
        call = lambda n, a: LLMResponse(tool_calls=[ToolCall(f"c{len(log) + 1}", n, a)])  # noqa: E731
        say = lambda s: LLMResponse(text=s)  # noqa: E731
        last = log[-1] if log else None

        if last and last[3]:  # last tool failed -> explain
            err = last[2] or {}
            return say(f"I couldn't do that: {err.get('message', 'tool error')}. Want me to look for a safe alternative?")

        if r.kind in ("track", "cancel"):
            oid = state.get("last_order_id")
            if not oid:
                return say("I don't see an order from this chat yet. Place one first and I can track or cancel it.")
            if not log:
                return call("track_order" if r.kind == "track" else "cancel_order", {"order_id": oid})
            d = last[2]
            return say(f"Order {d['order_id']} is {d['status']}." + (" It has been cancelled." if r.kind == "cancel" else ""))

        if r.kind == "quantity":
            if not log:
                return call("view_cart", {})
            if names[-1] == "view_cart":
                items = last[2]["items"]
                if not items:
                    return say("Your cart is empty. Which dish would you like?")
                if len(items) > 1:
                    return say("Which item? Please adjust its quantity in Cart.")
                return call("add_to_cart", {"dish_id": items[0]["dish_id"], "quantity": r.qty, "replace": True,
                                            **({"max_total": r.budget} if r.budget else {})})
            if names[-1] == "add_to_cart":
                return call("preview_order", {"max_total": r.budget} if r.budget else {})
            return say(f"Updated the quantity to {r.qty}.")

        if r.kind == "swap":
            if not log:
                return call("view_cart", {})
            if names[-1] == "view_cart":
                items = last[2]["items"]
                if not items:
                    return say("Your cart is empty, so there's nothing to swap yet.")
                if len(items) != 1:
                    return say("Please choose the item to swap in Cart first. I couldn’t change multiple dishes safely.")
                it = items[0]
                base = re.sub(r"\s*\(.*\)$", "", it["name"])
                cap = max(0, it["spice_level"] - 1)
                return call("search_restaurants", {"query": base.split()[0] if base else None, "max_spice": cap,
                                                   "limit": 10})
            if names[-1] == "search_restaurants":
                cart_items = next(d for n, _, d, _e in log if n == "view_cart")["items"]
                old = cart_items[0]
                cands = [d for d in _dishes(last[2]) if d["id"] != old["dish_id"] and d["spice_level"] < old["spice_level"]]
                if not cands:
                    return say("I couldn't find a less spicy alternative that fits your diet and allergens.")
                cart_rest = next(d for n, _, d, _e in log if n == "view_cart")["restaurant_id"]
                same = [d for d in cands if d["restaurant_id"] == cart_rest] or cands
                new = same[0]
                return call("add_to_cart", {"dish_id": new["id"], "quantity": old["quantity"], "clear_existing": True})
            if names[-1] == "add_to_cart":
                return call("preview_order", {"max_total": r.budget} if r.budget else {})
            return say("I swapped it for a milder option.")

        if re.search(r"\b(my usual|same as (last time|before)|usual)\b", text.lower()):
            recent = (state.get("profile") or {}).get("recent_orders") or []
            if not recent:
                return say("I don't see any previous orders on your account yet, so there's no 'usual' to repeat. "
                           "What would you like to try?")
            want = parse(text).restaurant
            pick = next((o for o in recent if not want or want in o["restaurant"].lower()), None)
            if not pick:
                return say("I couldn't find that restaurant in your recent orders. Which dish would you like?")
            adds = [n for n, *_ in log].count("add_to_cart")
            if adds < len(pick["items"]):
                it = pick["items"][adds]
                return call("add_to_cart", {"dish_id": it["dish_id"], "quantity": it["quantity"], "replace": True,
                                            "clear_existing": adds == 0})
            if names[-1] == "add_to_cart":
                return call("preview_order", {"max_total": r.budget} if r.budget else {})
            return say("")

        # ---- order / search flow ----
        if not log:
            args = {"limit": 10}
            if r.query:
                args["query"] = r.query
            if r.cuisine == "Desserts":
                args["query"] = r.query or "dessert"
            elif r.cuisine:
                args["cuisine"] = r.cuisine
            if r.budget:
                args["max_price"] = r.budget
            if r.eta:
                args["max_eta_minutes"] = r.eta
            if r.min_spice is not None:
                args["min_spice"] = r.min_spice
            if r.max_spice is not None:
                args["max_spice"] = r.max_spice
            if r.restaurant:
                args["query"] = r.restaurant
            elif args.get("query"):
                args["dish_only"] = True
            return call("search_restaurants", args)

        if names[-1] == "search_restaurants":
            d = last[2]
            cands = _dishes(d)
            if r.restaurant:
                hit = [x for x in d.get("results", []) if r.restaurant in x["restaurant"]["name"].lower()]
                if not hit:
                    if names.count("search_restaurants") == 1:   # list the city's restaurants to suggest close names
                        return call("search_restaurants", {"limit": 25})
                    names_ = [x["restaurant"]["name"] for x in d.get("results", [])]
                    close = similar_names(r.restaurant, [n.lower() for n in names_], 3)
                    pick = [n for n in names_ if n.lower() in close] or names_[:3]
                    return say(f"I couldn't find a restaurant called '{r.restaurant}' in your city. Which one did you "
                               "mean?" + (f" Close matches: {', '.join(pick)}." if pick else ""))
                cands = _dishes({"results": hit})
            if r.restaurant and r.query:
                cands = [x for x in cands if all(w.rstrip("s") in x["name"].lower() for w in r.query.split())]
            if cands and re.search(r"\b(show|find|browse|recommend|list|suggest)\b", text, re.I):
                restaurants = {h["restaurant"]["id"]: h["restaurant"]["name"] for h in d["results"]}
                return say("Here are matching dishes before delivery:\n" + "\n".join(
                    f"• {x['name']} at {restaurants[x['restaurant_id']]} — ₹{x['price']} · {x['eta_minutes']} min" for x in cands[:3]))
            if cands:
                return call("add_to_cart", {"dish_id": cands[0]["id"], "quantity": r.qty, "clear_existing": False,
                                            **({"max_total": r.budget} if r.budget else {})})
            examples = d.get("excluded_examples") or []
            if r.restaurant and r.query:
                examples = [x for x in examples if all(w.rstrip("s") in x["dish"].lower() for w in r.query.split())]
            city = (state.get("profile") or {}).get("city") or "your city"
            if examples:
                why = examples[0].get("reason")
                if r.query and len({x["dish"] for x in examples}) > 1:
                    return say(f"I found {r.query} in {city}, but none matched your dietary preferences and filters. "
                               "Nothing was added. Try a different dish in Browse.")
                return say(f"I can't offer that: {why or 'it conflicts with your diet or allergens'}. I didn't add anything. "
                           "Want me to look for a different dish?")
            return say(f"I couldn't find {r.query or 'a matching dish'} in {city} with these filters. "
                       "Try another dish or check Browse for available options.")

        if names[-1] == "add_to_cart":
            return call("preview_order", {**({"max_total": r.budget} if r.budget else {})})
        if names[-1] == "preview_order":
            return say("")
        return say("Done.")


def similar_names(query: str, names: list[str], n: int = 3) -> list[str]:
    return difflib.get_close_matches(query, names, n=n, cutoff=0.4)
