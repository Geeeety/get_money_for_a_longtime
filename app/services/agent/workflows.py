from urllib.parse import urlparse

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import AgentArtifact, AgentRun
from app.services.agent.gateway import save_memory_item
from app.services.agent.graphs import build_market_graph, build_memory_graph, build_portfolio_graph, build_review_graph
from app.services.agent.runtime import AgentRecorder, create_run, finish_run


def run_portfolio_analysis_agent(db: Session) -> dict:
    run = create_run(db, "portfolio_analysis", "manual_trigger")
    recorder = AgentRecorder(db, run)
    try:
        graph = build_portfolio_graph(db, recorder)
        state = graph.invoke({"run_id": run.id, "task_type": run.task_type, "input": {}})
        recorder.checkpoint("portfolio_final_state", state)
        result = state.get("result", {})
        finish_run(db, run, "succeeded", result)
        return {"run_id": run.id, "task_type": run.task_type, **_portfolio_response(result)}
    except Exception as exc:
        recorder.step("agent_error", "system", "local_read", "", "", "failed", str(exc))
        finish_run(db, run, "failed", "", str(exc))
        raise


def run_market_text_agent(db: Session, content: str) -> dict:
    run = create_run(db, "market_text_analysis", content)
    recorder = AgentRecorder(db, run)
    try:
        graph = build_market_graph(db, recorder)
        state = graph.invoke({"run_id": run.id, "task_type": run.task_type, "input": {"content": content}})
        recorder.checkpoint("market_final_state", state)
        result = state.get("result", {})
        finish_run(db, run, "succeeded", result)
        return {"run_id": run.id, "task_type": run.task_type, **_market_response(result)}
    except Exception as exc:
        recorder.step("agent_error", "system", "local_read", content, "", "failed", str(exc))
        finish_run(db, run, "failed", "", str(exc))
        raise


def run_market_url_agent(db: Session, url: str) -> dict:
    cleaned_url = (url or "").strip()
    run = create_run(db, "market_url_analysis", cleaned_url)
    recorder = AgentRecorder(db, run)
    try:
        parsed = urlparse(cleaned_url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            recorder.step("validate_market_url", "validation", "local_read", cleaned_url, "", "failed", "URL 格式无效")
            finish_run(db, run, "failed", "", "URL 格式无效，请输入 http/https 开头的公开网页链接。")
            raise HTTPException(400, "URL 格式无效，请输入 http/https 开头的公开网页链接")

        recorder.step("validate_market_url", "validation", "local_read", cleaned_url, "URL 格式有效")
        limitations = "当前环境未启用 search tool，系统不会在本地抓取网页，也不能确认该链接内容。请复制网页正文后使用文本市场分析。"
        recorder.step("search_public_market_source", "search", "external_search", cleaned_url, limitations, "skipped")
        result = {
            "url": cleaned_url,
            "status": "search_unavailable",
            "retrieval_method": "unavailable",
            "sources": [],
            "source_confidence": "low",
            "limitations": limitations,
            "fallback_action": "paste_text",
            "message": "无法通过联网检索确认链接内容，请粘贴正文后分析。",
        }
        recorder.checkpoint("market_url_search_unavailable", {"input": {"url": cleaned_url}, "result": result})
        finish_run(db, run, "failed", result, limitations)
        return {"run_id": run.id, "task_type": run.task_type, **result}
    except HTTPException:
        raise
    except Exception as exc:
        recorder.step("agent_error", "system", "local_read", cleaned_url, "", "failed", str(exc))
        finish_run(db, run, "failed", "", str(exc))
        raise


def run_review_decision_agent(db: Session, decision_id: int) -> dict:
    run = create_run(db, "review_decision", f"InvestmentDecision#{decision_id}")
    recorder = AgentRecorder(db, run)
    try:
        graph = build_review_graph(db, recorder)
        state = graph.invoke({"run_id": run.id, "task_type": run.task_type, "input": {"decision_id": decision_id}})
        recorder.checkpoint("review_final_state", state)
        result = state.get("result", {})
        finish_run(db, run, "succeeded", result)
        return {"run_id": run.id, "task_type": run.task_type, **_review_response(result)}
    except Exception as exc:
        recorder.step("agent_error", "system", "local_read", f"InvestmentDecision#{decision_id}", "", "failed", str(exc))
        finish_run(db, run, "failed", "", str(exc))
        raise


def run_memory_candidate_agent(
    db: Session,
    review_id: int | None = None,
    decision_id: int | None = None,
    source_text: str = "",
) -> dict:
    input_summary = f"Review#{review_id}" if review_id else f"InvestmentDecision#{decision_id}" if decision_id else source_text
    run = create_run(db, "memory_candidate", input_summary)
    recorder = AgentRecorder(db, run)
    payload = {"review_id": review_id, "decision_id": decision_id, "source_text": source_text}
    try:
        graph = build_memory_graph(db, recorder)
        state = graph.invoke({"run_id": run.id, "task_type": run.task_type, "input": payload})
        recorder.checkpoint("memory_waiting_state", state)
        result = state.get("result", {})
        finish_run(db, run, "waiting_user", result)
        return {"run_id": run.id, "task_type": run.task_type, **_memory_response(result)}
    except Exception as exc:
        recorder.step("agent_error", "system", "local_read", input_summary, "", "failed", str(exc))
        finish_run(db, run, "failed", "", str(exc))
        raise


def confirm_memory_candidate(db: Session, run_id: int) -> dict:
    run = db.query(AgentRun).filter(AgentRun.id == run_id).first()
    if not run:
        raise HTTPException(404, "AgentRun 不存在")
    if run.task_type != "memory_candidate":
        raise HTTPException(400, "该运行不是长期记忆候选任务")
    if run.status != "waiting_user":
        raise HTTPException(400, "该候选不在等待确认状态")

    artifact = (
        db.query(AgentArtifact)
        .filter(AgentArtifact.run_id == run_id, AgentArtifact.artifact_type == "memory_candidate")
        .order_by(AgentArtifact.id.desc())
        .first()
    )
    if not artifact or not artifact.content_summary.strip():
        raise HTTPException(400, "未找到可确认的长期记忆候选")

    source_review_id = artifact.related_entity_id if artifact.related_entity_type == "Review" else None
    memory = save_memory_item(db, artifact.content_summary, source_review_id=source_review_id)
    recorder = AgentRecorder(db, run)
    recorder.artifact("memory_item", "MemoryItem", memory.id, memory.content)
    recorder.step("confirm_memory_candidate", "write", "human_confirm", f"AgentArtifact#{artifact.id}", f"MemoryItem#{memory.id}")
    result = {"memory_id": memory.id, "candidate": memory.content, "source_review_id": source_review_id}
    finish_run(db, run, "succeeded", result)
    return {"run_id": run.id, "memory_id": memory.id, "content": memory.content, "status": run.status}


def _portfolio_response(result: dict) -> dict:
    return {
        "id": result.get("id"),
        "summary": result.get("summary", ""),
        "analysis": result.get("analysis", ""),
        "advice": result.get("advice", ""),
        "risks": result.get("risks", ""),
        "inaction_reason": result.get("inaction_reason", ""),
        "data_completeness": result.get("data_completeness", "中等"),
        "data_completeness_note": result.get("data_completeness_note", ""),
        "suggested_action": result.get("suggested_action", "观察"),
        "risk_level": result.get("risk_level", "中"),
        "prompt_version": result.get("prompt_version", ""),
        "related_snapshot_id": result.get("related_snapshot_id"),
        "snapshot_group_id": result.get("snapshot_group_id", ""),
        "snapshot_count": result.get("snapshot_count", 0),
        "disclaimer": result.get("disclaimer", ""),
        "created_at": result.get("created_at"),
        "artifact_id": result.get("artifact_id"),
    }


def _market_response(result: dict) -> dict:
    return {
        "id": result.get("id"),
        "analysis": result.get("analysis", ""),
        "risks": result.get("risks", ""),
        "disclaimer": result.get("disclaimer", ""),
        "created_at": result.get("created_at"),
        "artifact_id": result.get("artifact_id"),
    }


def _review_response(result: dict) -> dict:
    return {
        "decision_id": result.get("decision_id"),
        "draft_conclusion": result.get("draft_conclusion", ""),
        "strategy_consistency": result.get("strategy_consistency", ""),
        "risk_reward_match": result.get("risk_reward_match", ""),
        "advice_effectiveness": result.get("advice_effectiveness", ""),
        "memory_candidate": result.get("memory_candidate", ""),
        "related_advice_id": result.get("related_advice_id"),
        "snapshot_id": result.get("snapshot_id"),
        "asset_name": result.get("asset_name", ""),
        "requires_user_review": result.get("requires_user_review", True),
        "disclaimer": result.get("disclaimer", ""),
        "artifact_id": result.get("artifact_id"),
    }


def _memory_response(result: dict) -> dict:
    return {
        "candidate": result.get("candidate", ""),
        "review_id": result.get("review_id"),
        "decision_id": result.get("decision_id"),
        "requires_confirmation": result.get("requires_confirmation", True),
        "disclaimer": result.get("disclaimer", ""),
        "artifact_id": result.get("artifact_id"),
    }
