"""Offline checks of the Gemini adapter (NO network, NO key needed). They prove request conversion only,
not that the live API accepts it; live checks are in backend/scripts/check_gemini.py."""
import json

import pytest

from app.agents.gemini import GeminiProvider, _clean_schema, make_provider
from app.agents.types import LLMMessage, ToolCall, ToolSpec


def test_missing_key_fails_loudly(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="GEMINI_API_KEY"):
        GeminiProvider(api_key=None)


def test_unknown_provider_rejected():
    with pytest.raises(RuntimeError, match="Unknown LLM provider"):
        make_provider("nonsense")


def test_schema_cleaning_collapses_optional_and_drops_titles():
    schema = {"type": "object", "title": "X", "properties": {
        "a": {"anyOf": [{"type": "integer", "exclusiveMinimum": 0}, {"type": "null"}], "default": None, "title": "A"},
        "b": {"type": "string", "title": "B"}}, "required": ["b"]}
    out = _clean_schema(schema)
    assert out["properties"]["a"] == {"type": "integer", "exclusiveMinimum": 0}
    assert "title" not in json.dumps(out) and "null" not in json.dumps(out)


def test_request_building_from_real_tool_schemas():
    from app.mcp.server import build_mcp
    import asyncio
    tools = asyncio.run(build_mcp().server.list_tools())
    specs = [ToolSpec(t.name, t.description or "", t.inputSchema) for t in tools if t.name != "place_order"]
    p = GeminiProvider(api_key="dummy-key-not-used", model="test-model")
    msgs = [LLMMessage("user", "spicy veg under 300"),
            LLMMessage("assistant", "", [ToolCall("c1", "search_restaurants", {"query": "x"})]),
            LLMMessage("tool", json.dumps({"results": []}), tool_call_id="c1", tool_name="search_restaurants")]
    contents, config = p.build_request("sys", msgs, specs)
    assert [c.role for c in contents] == ["user", "model", "user"]
    assert contents[1].parts[0].function_call.name == "search_restaurants"
    assert contents[2].parts[0].function_response.name == "search_restaurants"
    names = [d.name for d in config.tools[0].function_declarations]
    assert "place_order" not in names and len(names) == 7
    assert config.automatic_function_calling.disable is True
