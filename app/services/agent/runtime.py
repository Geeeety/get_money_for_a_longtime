import datetime
import json

import sqlalchemy as sa
from sqlalchemy.orm import Session

from app.models import AgentArtifact, AgentCheckpoint, AgentRun, AgentStep

_CHECKPOINTS: dict[int, dict] = {}


def compact_text(value, limit: int = 500) -> str:
    if isinstance(value, (dict, list, tuple)):
        try:
            value = json.dumps(value, ensure_ascii=False)
        except TypeError:
            value = str(value)
    text = " ".join(str(value or "").split())
    return text[:limit]


class AgentRecorder:
    def __init__(self, db: Session, run: AgentRun):
        self.db = db
        self.run = run
        self.step_order = (
            db.query(sa.func.max(AgentStep.step_order)).filter(AgentStep.run_id == run.id).scalar()
            or 0
        )

    def step(
        self,
        tool_name: str,
        tool_type: str,
        permission: str,
        input_summary="",
        output_summary="",
        status: str = "succeeded",
        error_message: str = "",
    ) -> AgentStep:
        self.step_order += 1
        row = AgentStep(
            run_id=self.run.id,
            step_order=self.step_order,
            tool_name=tool_name,
            tool_type=tool_type,
            permission=permission,
            input_summary=compact_text(input_summary),
            output_summary=compact_text(output_summary),
            status=status,
            error_message=compact_text(error_message),
        )
        self.db.add(row)
        self.db.commit()
        self.db.refresh(row)
        return row

    def artifact(
        self,
        artifact_type: str,
        related_entity_type: str,
        related_entity_id: int | None,
        content_summary="",
    ) -> AgentArtifact:
        row = AgentArtifact(
            run_id=self.run.id,
            artifact_type=artifact_type,
            related_entity_type=related_entity_type,
            related_entity_id=related_entity_id,
            content_summary=compact_text(content_summary),
        )
        self.db.add(row)
        self.db.commit()
        self.db.refresh(row)
        return row

    def checkpoint(self, name: str, state: dict) -> AgentStep:
        safe_state = _safe_checkpoint(state or {})
        _CHECKPOINTS[self.run.id] = safe_state
        row = AgentCheckpoint(
            run_id=self.run.id,
            checkpoint_name=name,
            state_json=json.dumps(safe_state, ensure_ascii=False),
        )
        self.db.add(row)
        self.db.commit()
        return self.step(name, "checkpoint", "local_write", safe_state, f"checkpoint:{name}")


def create_run(db: Session, task_type: str, input_summary="") -> AgentRun:
    run = AgentRun(task_type=task_type, status="running", input_summary=compact_text(input_summary))
    db.add(run)
    db.commit()
    db.refresh(run)
    return run


def finish_run(db: Session, run: AgentRun, status: str, output_summary="", error_message="") -> AgentRun:
    run.status = status
    run.output_summary = compact_text(output_summary)
    run.error_message = compact_text(error_message, 1000)
    run.updated_at = datetime.datetime.now().isoformat()
    db.commit()
    db.refresh(run)
    return run


def get_checkpoint(db: Session, run_id: int) -> dict:
    row = (
        db.query(AgentCheckpoint)
        .filter(AgentCheckpoint.run_id == run_id)
        .order_by(AgentCheckpoint.id.desc())
        .first()
    )
    if row and row.state_json:
        try:
            return json.loads(row.state_json)
        except json.JSONDecodeError:
            return {}
    return dict(_CHECKPOINTS.get(run_id, {}))


def _safe_checkpoint(value):
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, list):
        return [_safe_checkpoint(item) for item in value[:20]]
    if isinstance(value, tuple):
        return [_safe_checkpoint(item) for item in value[:20]]
    if isinstance(value, dict):
        return {str(key): _safe_checkpoint(item) for key, item in list(value.items())[:40]}
    if hasattr(value, "id"):
        return {"model": value.__class__.__name__, "id": getattr(value, "id", None)}
    return compact_text(value)
