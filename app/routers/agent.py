from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AgentArtifact, AgentRun, AgentStep
from app.schemas import AgentConfirmInput, MarketInput, MarketUrlInput, MemoryCandidateInput, ReviewDecisionInput
from app.services.agent.workflows import (
    confirm_memory_candidate,
    run_market_text_agent,
    run_market_url_agent,
    run_memory_candidate_agent,
    run_portfolio_analysis_agent,
    run_review_decision_agent,
)
from app.services.agent.runtime import get_checkpoint


router = APIRouter(prefix="/api")


def serialize_run(run: AgentRun):
    return {
        "id": run.id,
        "task_type": run.task_type,
        "status": run.status,
        "input_summary": run.input_summary,
        "output_summary": run.output_summary,
        "error_message": run.error_message,
        "created_at": run.created_at,
        "updated_at": run.updated_at,
    }


def serialize_step(step: AgentStep):
    return {
        "id": step.id,
        "run_id": step.run_id,
        "step_order": step.step_order,
        "tool_name": step.tool_name,
        "tool_type": step.tool_type,
        "permission": step.permission,
        "input_summary": step.input_summary,
        "output_summary": step.output_summary,
        "status": step.status,
        "error_message": step.error_message,
        "created_at": step.created_at,
    }


def serialize_artifact(artifact: AgentArtifact):
    return {
        "id": artifact.id,
        "run_id": artifact.run_id,
        "artifact_type": artifact.artifact_type,
        "related_entity_type": artifact.related_entity_type,
        "related_entity_id": artifact.related_entity_id,
        "content_summary": artifact.content_summary,
        "created_at": artifact.created_at,
    }


@router.post("/agent/tasks/portfolio-analysis")
def portfolio_analysis_agent(db: Session = Depends(get_db)):
    return run_portfolio_analysis_agent(db)


@router.post("/agent/tasks/market-text-analysis")
def market_text_agent(data: MarketInput, db: Session = Depends(get_db)):
    content = data.content.strip()
    if not content:
        raise HTTPException(400, "请输入市场信息")
    return run_market_text_agent(db, content)


@router.post("/agent/tasks/market-url-analysis")
def market_url_agent(data: MarketUrlInput, db: Session = Depends(get_db)):
    url = data.url.strip()
    if not url:
        raise HTTPException(400, "请输入网页链接")
    return run_market_url_agent(db, url)


@router.get("/agent/capabilities")
def agent_capabilities():
    return {
        "market_url_analysis": {
            "enabled": False,
            "search_tool_enabled": False,
            "fallback": "paste_text",
            "retrieval_method": "unavailable",
            "source_schema": {
                "title": "来源标题",
                "url": "来源链接",
                "summary": "公开来源摘要",
                "retrieved_at": "检索时间",
            },
            "limitations": [
                "当前环境未启用 search tool",
                "系统不会在本地抓取或解析网页正文",
                "无法确认链接内容时必须要求用户粘贴正文",
            ],
            "message": "当前环境未启用 search tool。网站链接不会被本地抓取，请粘贴正文后分析。",
        }
    }


@router.post("/agent/tasks/review-decision")
def review_decision_agent(data: ReviewDecisionInput, db: Session = Depends(get_db)):
    return run_review_decision_agent(db, data.decision_id)


@router.post("/agent/tasks/memory-candidate")
def memory_candidate_agent(data: MemoryCandidateInput, db: Session = Depends(get_db)):
    return run_memory_candidate_agent(
        db,
        review_id=data.review_id,
        decision_id=data.decision_id,
        source_text=data.source_text.strip(),
    )


@router.post("/agent/runs/{run_id}/confirm")
def confirm_agent_run(run_id: int, data: AgentConfirmInput | None = None, db: Session = Depends(get_db)):
    if data and data.action != "confirm":
        raise HTTPException(400, "仅支持 confirm 操作")
    return confirm_memory_candidate(db, run_id)


@router.get("/agent/runs")
def list_agent_runs(db: Session = Depends(get_db)):
    rows = db.query(AgentRun).order_by(AgentRun.id.desc()).limit(50).all()
    return [serialize_run(row) for row in rows]


@router.get("/agent/runs/{run_id}")
def get_agent_run(run_id: int, db: Session = Depends(get_db)):
    run = db.query(AgentRun).filter(AgentRun.id == run_id).first()
    if not run:
        raise HTTPException(404, "AgentRun 不存在")
    return serialize_run(run)


@router.get("/agent/runs/{run_id}/steps")
def list_agent_steps(run_id: int, db: Session = Depends(get_db)):
    run = db.query(AgentRun).filter(AgentRun.id == run_id).first()
    if not run:
        raise HTTPException(404, "AgentRun 不存在")
    rows = db.query(AgentStep).filter(AgentStep.run_id == run_id).order_by(AgentStep.step_order).all()
    return [serialize_step(row) for row in rows]


@router.get("/agent/runs/{run_id}/artifacts")
def list_agent_artifacts(run_id: int, db: Session = Depends(get_db)):
    run = db.query(AgentRun).filter(AgentRun.id == run_id).first()
    if not run:
        raise HTTPException(404, "AgentRun 不存在")
    rows = db.query(AgentArtifact).filter(AgentArtifact.run_id == run_id).order_by(AgentArtifact.id).all()
    return [serialize_artifact(row) for row in rows]


@router.get("/agent/runs/{run_id}/checkpoint")
def get_agent_checkpoint(run_id: int, db: Session = Depends(get_db)):
    run = db.query(AgentRun).filter(AgentRun.id == run_id).first()
    if not run:
        raise HTTPException(404, "AgentRun 不存在")
    checkpoint = get_checkpoint(db, run_id)
    return {"run_id": run_id, "checkpoint": checkpoint}
