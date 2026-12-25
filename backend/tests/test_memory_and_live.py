"""G2 (preference memory from real history) and G3 (live order-status push)."""
import asyncio
import json
import os

import httpx
import pytest

from app.agents.mcp_client import McpHttpToolClient
from app.agents.rule_based import RuleBasedProvider
from app.agents.runtime import Conv, GenieAgent
from tests.conftest import pick_dish
from tests.test_mcp import server  # noqa: F401
from tests.test_agent import tok, turn, final


async def test_my_usual_uses_real_history_and_never_invents(server, db):
    t = tok(server, diet="veg", city="Delhi")
    tools = McpHttpToolClient(f"{server}/mcp", t)
    agent = GenieAgent(RuleBasedProvider(), tools)
    try:
        # brand-new user: there is no history, so the agent must say so
        conv = Conv("c", "u", {"diet": "veg", "recent_orders": []})
        ev = await turn(agent, conv, "Order my usual from Meghana's")
        assert "don't see any previous orders" in final(ev) and not [e for e in ev if e.type == "tool_call"]
        # build real history through the API, then 'my usual' reproduces it
        d = pick_dish(db, city="Delhi", where=lambda d: d.veg_type == "veg" and not d.allergens)
        h = {"Authorization": f"Bearer {t}"}
        httpx.post(f"{server}/api/cart/items", headers=h, json={"dish_id": d.id, "quantity": 2})
        cid = httpx.post(f"{server}/api/orders/preview", headers=h, json={}).json()["confirmation_id"]
        assert httpx.post(f"{server}/api/orders", headers=h, json={"confirmation_id": cid}).status_code == 201
        from app.api.chat import profile_dict
        from app.models import User
        from sqlalchemy import select
        db.expire_all()
        u = db.scalar(select(User).where(User.diet == "veg", User.city == "Delhi").order_by(User.created_at.desc()))
        prof = profile_dict(u, db)
        assert prof["recent_orders"][0]["items"][0]["dish_id"] == d.id
        conv = Conv("c2", "u", prof)
        ev = await turn(agent, conv, "order my usual")
        assert "Order preview" in final(ev) and "2 × " in final(ev)
    finally:
        await tools.close()


async def test_order_status_is_pushed_over_sse(monkeypatch, db_path):
    for k, v in {"SIM_SPEED": "6000", "SIM_ACCEPT_AFTER_SECONDS": "1", "SIM_PREPARE_AFTER_SECONDS": "2",
                 "SIM_BACKGROUND_INTERVAL_SECONDS": "0.3"}.items():
        monkeypatch.setenv(k, v)
    from app.core import config
    config.get_settings.cache_clear()
    import socket, threading, time, uvicorn
    from app.main import create_app
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
    srv = uvicorn.Server(uvicorn.Config(create_app(with_simulator=True), host="127.0.0.1", port=port, log_level="warning"))
    th = threading.Thread(target=srv.run, daemon=True); th.start()
    while not srv.started:
        time.sleep(0.05)
    base = f"http://127.0.0.1:{port}"
    try:
        t = tok(base, diet="veg", city="Pune"); h = {"Authorization": f"Bearer {t}"}
        d = pick_dish(db_path and __import__("app.core.db", fromlist=["x"]).get_sessionmaker()(), city="Pune",
                      where=lambda d: d.veg_type == "veg" and not d.allergens)
        seen: list[str] = []

        async def listen():
            async with httpx.AsyncClient(timeout=30) as c:
                async with c.stream("GET", f"{base}/api/events", headers=h) as r:
                    async for line in r.aiter_lines():
                        if line.startswith("data: ") and "order_status" in line:
                            seen.append(json.loads(line[6:])["status"])
                            if seen[-1] == "DELIVERED":
                                return

        task = asyncio.create_task(listen())
        await asyncio.sleep(0.5)
        async with httpx.AsyncClient() as c:
            await c.post(f"{base}/api/cart/items", headers=h, json={"dish_id": d.id})
            cid = (await c.post(f"{base}/api/orders/preview", headers=h, json={})).json()["confirmation_id"]
            assert (await c.post(f"{base}/api/orders", headers=h, json={"confirmation_id": cid})).status_code == 201
        await asyncio.wait_for(task, 25)
        assert seen == ["ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"], seen
    finally:
        srv.should_exit = True; th.join(5)
        config.get_settings.cache_clear()
