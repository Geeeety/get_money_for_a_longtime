from dataclasses import dataclass
from typing import Any, Callable

from sqlalchemy.orm import Session

from app.services.agent.runtime import AgentRecorder, compact_text


ToolHandler = Callable[[dict[str, Any]], Any]
ALLOWED_PERMISSIONS = {"local_read", "local_write", "external_ai", "external_search", "human_confirm"}


@dataclass(frozen=True)
class AgentTool:
    name: str
    tool_type: str
    permission: str
    handler: ToolHandler
    description: str = ""

    def __post_init__(self):
        if self.permission not in ALLOWED_PERMISSIONS:
            raise ValueError(f"Unsupported agent tool permission: {self.permission}")


class ToolRegistry:
    def __init__(self):
        self._tools: dict[str, AgentTool] = {}

    def register(self, tool: AgentTool) -> None:
        if tool.name in self._tools:
            raise ValueError(f"Agent tool already registered: {tool.name}")
        self._tools[tool.name] = tool

    def get(self, name: str) -> AgentTool:
        if name not in self._tools:
            raise KeyError(f"Agent tool not allowed: {name}")
        return self._tools[name]

    def execute(self, recorder: AgentRecorder, name: str, payload: dict[str, Any] | None = None) -> Any:
        tool = self.get(name)
        safe_payload = payload or {}
        try:
            result = tool.handler(safe_payload)
            recorder.step(tool.name, tool.tool_type, tool.permission, safe_payload, _summarize_result(result))
            return result
        except Exception as exc:
            recorder.step(tool.name, tool.tool_type, tool.permission, safe_payload, "", "failed", str(exc))
            raise


def build_tool_registry(db: Session) -> ToolRegistry:
    from app.services.agent.tools import register_default_tools

    registry = ToolRegistry()
    register_default_tools(registry, db)
    return registry


def _summarize_result(result: Any) -> str:
    if isinstance(result, dict):
        preferred = (
            result.get("summary")
            or result.get("analysis")
            or result.get("draft_conclusion")
            or result.get("candidate")
            or result.get("context_text")
            or result
        )
        return compact_text(preferred)
    return compact_text(result)
