from sqlalchemy.orm import Session

from app.services.agent.context import build_agent_context
from app.services.agent.gateway import (
    build_context,
    build_memory_candidate_context,
    build_review_context,
    generate_asset_analysis,
    generate_market_analysis,
    generate_memory_candidate,
    generate_review_draft,
    save_asset_advice,
    save_market_analysis,
)
from app.services.agent.tool_registry import AgentTool, ToolRegistry


def register_default_tools(registry: ToolRegistry, db: Session) -> None:
    registry.register(
        AgentTool(
            name="build_minimal_context",
            tool_type="read",
            permission="local_read",
            handler=lambda payload: build_agent_context(db, max_items=payload.get("max_items", 8)),
            description="读取用户画像、资产、trace 与长期记忆的裁剪上下文",
        )
    )
    registry.register(
        AgentTool(
            name="read_asset_context",
            tool_type="read",
            permission="local_read",
            handler=lambda payload: build_context(db),
            description="读取组合分析所需的资产文本上下文",
        )
    )
    registry.register(
        AgentTool(
            name="generate_asset_analysis",
            tool_type="ai",
            permission="external_ai",
            handler=lambda payload: generate_asset_analysis(db, payload.get("asset_context", "")),
            description="通过受控 AI Gateway 生成组合分析",
        )
    )
    registry.register(
        AgentTool(
            name="save_asset_advice",
            tool_type="write",
            permission="local_write",
            handler=lambda payload: _advice_payload(save_asset_advice(db, payload.get("result", {}))),
            description="保存组合分析为 AIAdvice",
        )
    )
    registry.register(
        AgentTool(
            name="generate_market_analysis",
            tool_type="ai",
            permission="external_ai",
            handler=lambda payload: generate_market_analysis(
                db,
                payload.get("content", ""),
                payload.get("asset_context", ""),
            ),
            description="通过受控 AI Gateway 分析市场文本",
        )
    )
    registry.register(
        AgentTool(
            name="save_market_analysis",
            tool_type="write",
            permission="local_write",
            handler=lambda payload: _market_payload(
                save_market_analysis(db, payload.get("content", ""), payload.get("result", {}))
            ),
            description="保存市场分析结果",
        )
    )
    registry.register(
        AgentTool(
            name="build_review_context",
            tool_type="read",
            permission="local_read",
            handler=lambda payload: build_review_context(db, payload.get("decision_id")),
            description="读取复盘草稿需要的决策、快照和建议证据",
        )
    )
    registry.register(
        AgentTool(
            name="generate_review_draft",
            tool_type="ai",
            permission="external_ai",
            handler=lambda payload: generate_review_draft(db, payload.get("review_context", {})),
            description="通过受控 AI Gateway 生成复盘草稿",
        )
    )
    registry.register(
        AgentTool(
            name="build_memory_candidate_context",
            tool_type="read",
            permission="local_read",
            handler=lambda payload: build_memory_candidate_context(
                db,
                review_id=payload.get("review_id"),
                decision_id=payload.get("decision_id"),
                source_text=payload.get("source_text", ""),
            ),
            description="读取长期记忆候选的复盘/决策材料",
        )
    )
    registry.register(
        AgentTool(
            name="generate_memory_candidate",
            tool_type="ai",
            permission="external_ai",
            handler=lambda payload: generate_memory_candidate(db, payload.get("memory_context", {})),
            description="通过受控 AI Gateway 抽取长期记忆候选",
        )
    )


def _advice_payload(record) -> dict:
    return {
        "id": record.id,
        "summary": record.summary,
        "analysis": record.analysis,
        "advice": record.advice,
        "risks": record.risks,
        "inaction_reason": record.inaction_reason,
        "suggested_action": record.suggested_action,
        "risk_level": record.risk_level,
        "prompt_version": record.prompt_version,
        "data_completeness": record.data_completeness,
        "disclaimer": record.disclaimer,
        "created_at": record.created_at,
    }


def _market_payload(record) -> dict:
    return {
        "id": record.id,
        "analysis": record.analysis,
        "risks": record.risks,
        "created_at": record.created_at,
    }
