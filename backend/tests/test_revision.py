from app.agents.policy import is_explicit_confirmation, redact
from app.agents.runtime import explicit_cancel, missing_preferences
from app.agents.rule_based import parse
from app.agents.types import LLMMessage, ToolCall
from app.agents.gemini import GeminiProvider
from tests.test_agent import mk, turn, final
from tests.test_mcp import server


def test_consent():
    assert explicit_cancel("please cancel my order")
    assert not explicit_cancel("don't cancel")
    assert not explicit_cancel("can I cancel?")
    assert not is_explicit_confirmation("confirm after changing my order")
    assert redact({"confirmation_id": "test"})["confirmation_id"] == "[redacted]"


def test_spoken_restrictions():
    assert missing_preferences("no peanuts", {})
    assert missing_preferences("gluten free", {"diet": "veg"})
    assert not missing_preferences("no peanuts", {"allergens": ["peanut"]})


def test_parse():
    assert parse("dosa under 30 minutes").budget is None
    r = parse("mujhe do dosa 400 ke andar chahiye")
    assert (r.qty, r.query, r.budget) == (2, "dosa", 400)


def test_signature_and_grouping():
    m = LLMMessage("assistant", "", [ToolCall("a", "one", {}, "YWJj"), ToolCall("b", "two", {})])
    msgs = [LLMMessage("user", "browse"), LLMMessage.from_json(m.to_json()),
            LLMMessage("tool", "{}", tool_name="one"), LLMMessage("tool", "{}", tool_name="two")]
    c, _ = GeminiProvider(api_key="unused").build_request("sys", msgs, [])
    assert c[1].parts[0].thought_signature == b"abc"
    assert len(c[2].parts) == 2


async def test_browse_and_miss_leave_cart_alone(server):
    agent, conv, tools, _ = mk(server, diet="veg", city="Bengaluru")
    try:
        for text in ("show paneer", "order nonexistentxyz pizza", "do not cancel"):
            events = await turn(agent, conv, text)
            assert final(events)
            if text == "show paneer":
                assert "before delivery" in final(events)
            assert not any(e.type == "tool_call" and e.data["name"] in ("add_to_cart", "cancel_order") for e in events)
    finally:
        await tools.close()


def test_ready(client):
    assert client.get("/ready").json() == {"status": "ready"}


def test_missing_dataset(client, monkeypatch):
    from app.core import db
    def unavailable():
        raise RuntimeError("offline")
    with monkeypatch.context() as patch:
        patch.setattr(db, "get_sessionmaker", unavailable)
        assert client.get("/ready").status_code == 503
        assert client.get("/health").status_code == 200


async def test_exact_dish(server):
    agent, conv, tools, _ = mk(server, diet="nonveg", city="Hyderabad")
    try:
        reply = final(await turn(agent, conv, "chicken biryani for two"))
        assert "chicken biryani" in reply.lower() and "2 ×" in reply
    finally:
        await tools.close()


async def test_real_large_quantity_does_not_stop_at_a_quote(server):
    agent, conv, tools, _ = mk(server, diet="nonveg", city="Hyderabad")
    try:
        reply = final(await turn(agent, conv, "order 10 chicken biryanis"))
        assert "confirm twice" in reply
        assert "once more" in final(await turn(agent, conv, "confirm"))
        assert "Order placed" in final(await turn(agent, conv, "confirm"))
    finally:
        await tools.close()
