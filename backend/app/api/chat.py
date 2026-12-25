"""Genie chat over Server-Sent Events (G1 streaming) + order-status push (G3).

POST /api/chat   {conversation_id?, message}  -> SSE: tool_call, tool_result, gate, text, done | error
GET  /api/events                              -> SSE: order_status pushes (+ heartbeat)
GET  /api/chat/{id}                           -> persisted transcript (owner only)
The agent reaches the commerce backend ONLY through the MCP server, using the caller's own bearer token."""
import asyncio
from datetime import datetime, timezone
import json
import os

from fastapi import APIRouter, Depends, Header
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agents.gemini import make_provider
from app.agents.mcp_client import McpHttpToolClient
from app.agents.runtime import Conv, GenieAgent
from app.agents.types import LLMMessage
from app.api.deps import current_user
from app.core.config import get_settings
from app.core.db import get_db, get_sessionmaker
from app.core.errors import NotFoundError
from app.models import Confirmation, Conversation, User
from app.services.lifecycle import aware
from app.security.tokens import parse_bearer
from app.services.events import bus

router = APIRouter(prefix="/api", tags=["chat"])


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: str | None = None


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False, default=str)}\n\n"


def _load(db: Session, user: User, cid: str | None) -> Conversation:
    if cid:
        c = db.get(Conversation, cid)
        if c is None or c.user_id != user.id:
            raise NotFoundError("CONVERSATION_NOT_FOUND", "No such conversation")
        return c
    c = Conversation(user_id=user.id, messages=[], state={})
    db.add(c)
    db.commit()
    return c


def mcp_url() -> str:
    return get_settings().mcp_internal_url or f"http://127.0.0.1:{os.environ.get('PORT', '8000')}/mcp"


def profile_dict(u: User, db: Session | None = None) -> dict:
    d = {"diet": u.diet, "allergens": u.allergens, "city": u.city, "budget": u.budget}
    if db is not None:  # G2 preference memory: genuine past orders only
        from sqlalchemy import select
        from app.models import Order
        rows = db.scalars(select(Order).where(Order.user_id == u.id, Order.status != "CANCELLED").order_by(Order.created_at.desc()).limit(5)).all()
        d["recent_orders"] = [{"restaurant_id": o.restaurant_id, "restaurant": o.restaurant.name,
                               "items": [{"dish_id": i.dish_id, "name": i.name, "quantity": i.quantity} for i in o.items]}
                              for o in rows if o.status != "CANCELLED"]
    return d


@router.post("/chat")
async def chat(body: ChatIn, authorization: str | None = Header(default=None), user: User = Depends(current_user),
               db: Session = Depends(get_db)):
    token = parse_bearer(authorization) or ""
    row = _load(db, user, body.conversation_id)
    conv = Conv(id=row.id, user_id=user.id, profile=profile_dict(user, db),
                messages=[LLMMessage.from_json(m) for m in row.messages], state=dict(row.state or {}))
    cid = row.id
    db.close()  # release before streaming and loopback MCP calls

    async def stream():
        yield _sse("start", {"conversation_id": cid})
        try:
            provider = make_provider()
        except Exception as exc:  # missing key etc.: say so, do not pretend
            yield _sse("error", {"code": "LLM_NOT_CONFIGURED", "message": "Check the server provider and API key settings."})
            return
        tools = McpHttpToolClient(mcp_url(), token)
        agent = GenieAgent(provider, tools)
        try:
            completed = None
            async for ev in agent.run_turn(conv, body.message):
                if ev.type == "done":
                    completed = ev.data
                else:
                    yield _sse(ev.type, ev.data)
        except Exception as exc:  # noqa: BLE001
            import logging
            logging.getLogger("twiggy.chat").error("agent turn failed: %s", type(exc).__name__)
            yield _sse("error", {"code": "AGENT_ERROR", "message": f"The assistant hit an error: {type(exc).__name__}"})
        finally:
            await tools.close()
            def save():
                with get_sessionmaker()() as s:
                    c = s.get(Conversation, cid)
                    c.messages = [m.to_json() for m in conv.messages][-60:]
                    c.state = conv.state
                    s.commit()
            await asyncio.to_thread(save)
        if completed is not None:
            yield _sse("done", completed)

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.get("/chat/{conversation_id}")
def transcript(conversation_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    c = _load(db, user, conversation_id)
    preview = (c.state or {}).get("pending_preview")
    conf = db.get(Confirmation, preview["confirmation_id"]) if preview else None
    active = bool(conf and conf.user_id == user.id and not conf.used_at and not conf.invalidated_at
                  and aware(conf.expires_at) > datetime.now(timezone.utc))
    return {"conversation_id": c.id, "has_pending_preview": active, "messages": [{"role": m["role"], "text": m["text"]} for m in c.messages if m["role"] in ("user", "assistant") and m["text"]]}


@router.get("/events")
async def events(user: User = Depends(current_user), db: Session = Depends(get_db)):
    q = bus.subscribe(user.id)
    uid = user.id
    db.close()

    async def stream():
        try:
            yield _sse("ready", {})
            while True:
                try:
                    ev = await asyncio.wait_for(q.get(), timeout=15)
                    yield _sse(ev.get("type", "event"), ev)
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            bus.unsubscribe(uid, q)

    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})
