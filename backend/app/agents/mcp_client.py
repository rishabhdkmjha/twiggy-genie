"""The agent's ONLY way to act: the Twiggy MCP server, over Streamable HTTP, with the user's own bearer token.
Same endpoint external clients use. Tokens are held here and never appear in traces."""
import json
from contextlib import AsyncExitStack
from typing import Any

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from app.agents.types import ToolResult, ToolSpec


class McpHttpToolClient:
    def __init__(self, url: str, token: str) -> None:
        self._url, self._headers = url, {"Authorization": f"Bearer {token}"}
        self._stack: AsyncExitStack | None = None
        self._session: ClientSession | None = None

    async def _ensure(self) -> ClientSession:
        if self._session is None:
            self._stack = AsyncExitStack()
            r, w, _ = await self._stack.enter_async_context(streamablehttp_client(self._url, headers=self._headers))
            self._session = await self._stack.enter_async_context(ClientSession(r, w))
            await self._session.initialize()
        return self._session

    async def list_tools(self) -> list[ToolSpec]:
        s = await self._ensure()
        return [ToolSpec(t.name, t.description or "", t.inputSchema) for t in (await s.list_tools()).tools]

    async def call(self, name: str, args: dict[str, Any]) -> ToolResult:
        s = await self._ensure()
        res = await s.call_tool(name, args)
        text = "".join(getattr(c, "text", "") for c in res.content)
        if res.isError:
            payload = None
            if "{" in text:
                try:
                    payload = json.loads(text[text.index("{"):])
                except ValueError:
                    payload = None
            return ToolResult(True, payload, text)
        return ToolResult(False, res.structuredContent, text)

    async def close(self) -> None:
        if self._stack:
            try:
                await self._stack.aclose()
            except BaseException:  # noqa: BLE001  (anyio cancel-scope noise on teardown must not mask results)
                pass
            self._stack = self._session = None
