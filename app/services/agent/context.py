from sqlalchemy.orm import Session

from app.models import Asset, InvestmentDecision, MemoryItem, Review, UserProfile
from app.services.agent.runtime import compact_text
from app.services.tags import get_asset_tag_names, migrate_asset_tag_cache_to_links


def build_agent_context(db: Session, max_items: int = 8) -> dict:
    profile = db.query(UserProfile).first()
    assets = db.query(Asset).order_by(Asset.id.desc()).limit(max_items).all()
    decisions = db.query(InvestmentDecision).order_by(InvestmentDecision.id.desc()).limit(max_items).all()
    reviews = db.query(Review).order_by(Review.id.desc()).limit(max_items).all()
    memories = db.query(MemoryItem).order_by(MemoryItem.id.desc()).limit(max_items).all()

    total_value = sum(a.current_value or 0 for a in assets)
    allocation = {}
    for asset in assets:
        allocation[asset.asset_type] = allocation.get(asset.asset_type, 0) + (asset.current_value or 0)
    if total_value:
        allocation = {key: round(value / total_value * 100, 1) for key, value in allocation.items()}

    payload = {
        "profile": _profile_context(profile),
        "assets": [_asset_context(db, asset) for asset in assets],
        "allocation": allocation,
        "recent_decisions": [_decision_context(decision) for decision in decisions],
        "recent_reviews": [_review_context(review) for review in reviews],
        "memories": [_memory_context(memory) for memory in memories],
    }
    payload["summary"] = compact_text(_context_text(payload), 1200)
    return payload


def _profile_context(profile: UserProfile | None) -> dict:
    if not profile:
        return {}
    return {
        "risk_preference": profile.risk_preference,
        "investment_goal": profile.investment_goal,
        "investment_horizon": profile.investment_horizon,
        "experience_level": profile.experience_level,
        "full_position_limit": profile.full_position_limit,
    }


def _asset_context(db: Session, asset: Asset) -> dict:
    migrate_asset_tag_cache_to_links(db, asset)
    return {
        "id": asset.id,
        "asset_name": asset.asset_name,
        "asset_type": asset.asset_type,
        "current_value": asset.current_value,
        "cost_basis": asset.cost_basis,
        "current_profit": asset.current_profit,
        "strategy_tags": "、".join(get_asset_tag_names(db, asset)),
        "holding_reason": compact_text(asset.holding_reason, 180),
    }


def _decision_context(decision: InvestmentDecision) -> dict:
    return {
        "id": decision.id,
        "decision_type": decision.decision_type,
        "asset_name": decision.asset_name,
        "amount": decision.amount,
        "decision_time": decision.decision_time,
        "decision_reason": compact_text(decision.decision_reason, 180),
        "related_advice_id": decision.related_advice_id,
        "snapshot_id": decision.snapshot_id,
        "reviewed": bool(decision.reviewed),
    }


def _review_context(review: Review) -> dict:
    return {
        "id": review.id,
        "decision_id": review.decision_id,
        "result_profit": review.result_profit,
        "strategy_consistency": review.strategy_consistency,
        "risk_reward_match": review.risk_reward_match,
        "advice_effectiveness": review.advice_effectiveness or review.advice_helpful,
        "conclusion": compact_text(review.conclusion, 220),
    }


def _memory_context(memory: MemoryItem) -> dict:
    return {
        "id": memory.id,
        "memory_type": memory.memory_type,
        "content": compact_text(memory.content, 220),
        "source_review_id": memory.source_review_id,
    }


def _context_text(payload: dict) -> str:
    profile = payload.get("profile") or {}
    assets = payload.get("assets") or []
    memories = payload.get("memories") or []
    return "\n".join(
        [
            f"画像：风险偏好 {profile.get('risk_preference', '--')}，目标 {profile.get('investment_goal', '--')}，期限 {profile.get('investment_horizon', '--')}",
            f"资产数量：{len(assets)}，配置：{payload.get('allocation') or {}}",
            "长期记忆：" + "；".join(item.get("content", "") for item in memories[:5]),
        ]
    )
