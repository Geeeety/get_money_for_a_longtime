from typing import Any, TypedDict


class AgentGraphState(TypedDict, total=False):
    run_id: int
    task_type: str
    input: dict[str, Any]
    plan: str
    minimal_context: dict[str, Any]
    asset_context: str
    review_context: dict[str, Any]
    memory_context: dict[str, Any]
    raw_output: str
    result: dict[str, Any]
    artifact_ids: list[int]
    error_message: str
