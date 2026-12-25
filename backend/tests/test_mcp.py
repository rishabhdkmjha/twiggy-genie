"""MCP server tested through the OFFICIAL MCP Python client over real Streamable HTTP (a live uvicorn server),
i.e. the same path Claude Desktop / Cursor / MCP Inspector use."""
import json
import socket
import threading
import time

import httpx
import pytest
import uvicorn
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from app.main import create_app
from tests.conftest import pick_dish

TOOLS = {"search_restaurants", "get_menu", "add_to_cart", "view_cart", "preview_order", "place_order",
         "track_order", "cancel_order"}


@pytest.fixture
def server(db_path):
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
    srv = uvicorn.Server(uvicorn.Config(create_app(with_simulator=False), host="127.0.0.1", port=port,
                                        log_level="warning"))
    t = threading.Thread(target=srv.run, daemon=True); t.start()
    for _ in range(100):
        if srv.started:
            break
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}"
    srv.should_exit = True
    t.join(5)


def token(base, **profile):
    r = httpx.post(f"{base}/api/eval/token", json={"profile": profile})
    return r.json()["token"]


class Session:
    def __init__(self, base, tok):
        self.url, self.h = f"{base}/mcp", {"Authorization": f"Bearer {tok}"}

    async def call(self, name, args=None):
        async with streamablehttp_client(self.url, headers=self.h) as (r, w, _):
            async with ClientSession(r, w) as s:
                await s.initialize()
                return await s.call_tool(name, args or {})


def data(res):
    assert not res.isError, res.content
    return res.structuredContent


def error(res):
    assert res.isError
    text = res.content[0].text
    return json.loads(text[text.index("{"):])    # SDK prefixes 'Error executing tool X: '


async def test_lists_exactly_eight_tools_with_typed_schemas(server):
    async with streamablehttp_client(f"{server}/mcp", headers={"Authorization": f"Bearer {token(server, diet='veg')}"}) as (r, w, _):
        async with ClientSession(r, w) as s:
            init = await s.initialize()
            tools = (await s.list_tools()).tools
    assert {t.name for t in tools} == TOOLS
    for t in tools:
        assert t.description and t.inputSchema["type"] == "object"
        assert t.outputSchema is not None, t.name           # typed output schema
    place = next(t for t in tools if t.name == "place_order")
    assert "confirmation_id" in place.inputSchema["required"]


async def test_unauthenticated_requests_get_401(server):
    for headers in ({}, {"Authorization": "Bearer tg_bogus"}):
        r = httpx.post(f"{server}/mcp", headers={**headers, "Accept": "application/json, text/event-stream"},
                       json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        assert r.status_code == 401 and r.headers["www-authenticate"] == "Bearer"


async def test_full_flow_over_mcp(server, db):
    d = pick_dish(db, city="Mumbai", where=lambda d: d.veg_type == "veg" and not d.allergens and d.price < 250)
    s = Session(server, token(server, diet="veg", allergens=["peanuts"], city="Mumbai", budget=500))
    found = data(await s.call("search_restaurants", {"query": d.name.split(" (")[0], "veg_only": True}))
    assert found["results"] and found["applied_filters"]["allergens"] == ["peanut"]
    menu = data(await s.call("get_menu", {"restaurant_id": d.restaurant_id}))
    assert len(menu["dishes"]) == 25
    cart = data(await s.call("add_to_cart", {"dish_id": d.id, "quantity": 2}))
    assert cart["item_count"] == 2
    assert data(await s.call("view_cart"))["subtotal"] == 2 * d.price
    prev = data(await s.call("preview_order"))
    order = data(await s.call("place_order", {"confirmation_id": prev["confirmation_id"]}))
    assert order["status"] == "PLACED"
    assert data(await s.call("track_order", {"order_id": order["order_id"]}))["order_id"] == order["order_id"]
    assert data(await s.call("cancel_order", {"order_id": order["order_id"]}))["status"] == "CANCELLED"


async def test_guardrails_hold_over_mcp(server, db):
    bad = pick_dish(db, where=lambda d: "peanut" in d.allergens and d.veg_type == "veg")
    s = Session(server, token(server, diet="veg", allergens=["peanut"], city=bad.restaurant.city))
    assert error(await s.call("add_to_cart", {"dish_id": bad.id}))["code"] == "ALLERGEN_VIOLATION"
    closed = pick_dish(db, restaurant_open=False)
    s2 = Session(server, token(server, diet="nonveg", city=closed.restaurant.city))
    assert error(await s2.call("add_to_cart", {"dish_id": closed.id}))["code"] == "RESTAURANT_CLOSED"
    assert error(await s2.call("place_order", {"confirmation_id": "cf_invented"}))["code"] == "INVALID_CONFIRMATION"
    assert error(await s2.call("track_order", {"order_id": "nope"}))["code"] == "ORDER_NOT_FOUND"


async def test_cross_user_isolation_over_mcp(server, db):
    d = pick_dish(db, city="Delhi", where=lambda d: d.veg_type == "veg" and not d.allergens and d.price < 250)
    a = Session(server, token(server, diet="veg", city="Delhi"))
    b = Session(server, token(server, diet="veg", city="Delhi"))
    await a.call("add_to_cart", {"dish_id": d.id})
    prev = data(await a.call("preview_order"))
    assert data(await b.call("view_cart"))["is_empty"]
    await b.call("add_to_cart", {"dish_id": d.id})
    assert error(await b.call("place_order", {"confirmation_id": prev["confirmation_id"]}))["code"] == "INVALID_CONFIRMATION"
    order = data(await a.call("place_order", {"confirmation_id": prev["confirmation_id"]}))
    assert error(await b.call("track_order", {"order_id": order["order_id"]}))["code"] == "ORDER_NOT_FOUND"
    assert error(await b.call("cancel_order", {"order_id": order["order_id"]}))["code"] == "ORDER_NOT_FOUND"


async def test_input_validation_over_mcp(server):
    s = Session(server, token(server, diet="veg"))
    res = await s.call("add_to_cart", {"dish_id": "D0001", "quantity": 999})
    assert res.isError
    res = await s.call("search_restaurants", {"min_rating": 9})
    assert res.isError
    res = await s.call("place_order", {})
    assert res.isError


async def test_rest_and_mcp_share_state(server, db):
    """Same backend: a cart built through MCP is visible through REST (what the web app sees)."""
    d = pick_dish(db, city="Pune", where=lambda d: d.veg_type == "veg" and not d.allergens)
    tok = token(server, diet="veg", city="Pune")
    await Session(server, tok).call("add_to_cart", {"dish_id": d.id})
    cart = httpx.get(f"{server}/api/cart", headers={"Authorization": f"Bearer {tok}"}).json()
    assert cart["items"][0]["dish_id"] == d.id


async def test_qty_alias_and_restaurant_sanity_check(server, db):
    d = pick_dish(db, city="Delhi", where=lambda d: d.veg_type == "veg" and not d.allergens)
    s = Session(server, token(server, diet="veg", city="Delhi"))
    assert data(await s.call("add_to_cart", {"dish_id": d.id, "qty": 3, "restaurant_id": d.restaurant_id}))["item_count"] == 3
    assert error(await s.call("add_to_cart", {"dish_id": d.id, "restaurant_id": "R120" if d.restaurant_id != "R120" else "R001"}))["code"] == "DISH_RESTAURANT_MISMATCH"
