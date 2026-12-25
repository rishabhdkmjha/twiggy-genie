#!/usr/bin/env python
"""LIVE Gemini checks. Needs GEMINI_API_KEY (and optionally GEMINI_MODEL). Run from backend/:

  python scripts/check_gemini.py                      # 1) plain response  2) real tool calling
  python scripts/check_gemini.py --e2e https://YOUR-BACKEND.onrender.com   # 3) full Genie turn through YOUR /mcp

Exit code 0 only if every requested check really succeeded. Without a key it prints SKIPPED and exits 2;
it never prints a success it did not observe."""
import argparse
import asyncio
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.agents.gemini import GeminiProvider  # noqa: E402
from app.agents.types import LLMMessage, ToolSpec  # noqa: E402


async def plain(p: GeminiProvider) -> bool:
    r = await p.generate("Answer in one short sentence.", [LLMMessage("user", "Say exactly: pong")], [], {})
    print(f"[1] plain response ({p.model}): {r.text!r}  tokens in/out={r.input_tokens}/{r.output_tokens}")
    return bool(r.text.strip())


async def tool_calling(p: GeminiProvider) -> bool:
    spec = ToolSpec("search_restaurants", "Search restaurants and dishes for the user.", {
        "type": "object", "properties": {
            "query": {"type": "string"}, "max_price": {"anyOf": [{"type": "integer"}, {"type": "null"}], "default": None},
            "min_spice": {"type": "integer"}}, "required": []})
    r = await p.generate("You are a food assistant. Use tools to search; do not answer from memory.",
                         [LLMMessage("user", "Find me spicy paneer dishes under 300 rupees")], [spec], {})
    ok = any(c.name == "search_restaurants" for c in r.tool_calls)
    print(f"[2] tool calling: calls={[(c.name, c.args) for c in r.tool_calls]} text={r.text[:80]!r} -> {'OK' if ok else 'NO TOOL CALL'}")
    return ok


async def e2e(provider: GeminiProvider, base: str) -> bool:
    import httpx
    from app.agents.mcp_client import McpHttpToolClient
    from app.agents.runtime import Conv, GenieAgent
    tok = httpx.post(f"{base}/api/eval/token", json={"profile": {"diet": "veg", "allergens": ["peanuts"], "city": "Bengaluru", "budget": 500}}, timeout=90).json()["token"]
    tools = McpHttpToolClient(f"{base}/mcp", tok)
    try:
        agent = GenieAgent(provider, tools)
        conv = Conv("check", "check", {"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500})
        evs = [e async for e in agent.run_turn(conv, "I want something spicy and vegetarian under 300, no peanuts")]
        calls = [e.data["name"] for e in evs if e.type == "tool_call"]
        text = next((e.data["text"] for e in evs if e.type == "text"), "")
        print(f"[3] e2e tools={calls}\n    reply: {text[:300]!r}\n    usage={agent.usage}")
        return "search_restaurants" in calls and bool(text)
    finally:
        await tools.close()


async def main() -> int:
    ap = argparse.ArgumentParser(); ap.add_argument("--e2e", metavar="BACKEND_URL"); a = ap.parse_args()
    if not os.environ.get("GEMINI_API_KEY"):
        print("SKIPPED: GEMINI_API_KEY is not set. No live Gemini result exists."); return 2
    p = GeminiProvider()
    results = [await plain(p), await tool_calling(p)]
    if a.e2e:
        results.append(await e2e(p, a.e2e.rstrip("/")))
    print("ALL REQUESTED CHECKS PASSED" if all(results) else "SOME CHECKS FAILED")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
