"""Provider-independent agent types. Nothing here knows about Gemini, Anthropic or OpenAI."""
from dataclasses import dataclass, field
from typing import Any, AsyncIterator, Protocol


@dataclass
class ToolSpec:
    name: str
    description: str
    input_schema: dict[str, Any]


@dataclass
class ToolCall:
    id: str
    name: str
    args: dict[str, Any]
    signature: str | None = None


@dataclass
class LLMMessage:
    role: str                      # user | assistant | tool
    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)   # on assistant messages
    tool_call_id: str | None = None                             # on tool messages
    tool_name: str | None = None
    is_error: bool = False

    def to_json(self) -> dict:
        return {"role": self.role, "text": self.text, "tool_calls": [c.__dict__ for c in self.tool_calls],
                "tool_call_id": self.tool_call_id, "tool_name": self.tool_name, "is_error": self.is_error}

    @staticmethod
    def from_json(d: dict) -> "LLMMessage":
        return LLMMessage(role=d["role"], text=d.get("text", ""), tool_calls=[ToolCall(**c) for c in d.get("tool_calls", [])],
                          tool_call_id=d.get("tool_call_id"), tool_name=d.get("tool_name"), is_error=d.get("is_error", False))


@dataclass
class LLMResponse:
    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0


class LLMProvider(Protocol):
    name: str
    is_llm: bool   # False for the deterministic rule-based planner (reported separately in evaluation)

    async def generate(self, system: str, messages: list[LLMMessage], tools: list[ToolSpec],
                       state: dict) -> LLMResponse: ...

    def stream_text(self, text: str) -> AsyncIterator[str]: ...


@dataclass
class ToolResult:
    is_error: bool
    data: dict[str, Any] | None
    text: str


class ToolClient(Protocol):
    async def list_tools(self) -> list[ToolSpec]: ...
    async def call(self, name: str, args: dict[str, Any]) -> ToolResult: ...
    async def close(self) -> None: ...


@dataclass
class AgentEvent:
    type: str                     # tool_call | tool_result | text | gate | done | error
    data: dict[str, Any] = field(default_factory=dict)
