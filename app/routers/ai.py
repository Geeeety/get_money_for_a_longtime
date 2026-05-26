from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config import log
from app.database import get_db
from app.models import AIAdvice, Asset
from app.schemas import AITestInput
from app.services.ai_config import get_active_ai_config, normalize_provider_config
from app.services.ai_parser import parse_asset_analysis_response
from app.services.ai_providers import create_ai_provider
from app.services.ai import call_llm, get_asset_context
from app.services.prompts import ASSET_ANALYSIS_PROMPT_VERSION, build_asset_analysis_prompt
from app.services.snapshots import create_asset_snapshots


router = APIRouter(prefix="/api")


@router.post("/ai/analyze")
def generate_ai_analysis(db: Session = Depends(get_db)):
    asset_context = get_asset_context(db)
    snapshot_group_id, snapshots = create_asset_snapshots(db, source="ai_analysis")
    system_prompt, user_prompt = build_asset_analysis_prompt(asset_context)

    try:
        response = call_llm(system_prompt, user_prompt, db)
    except HTTPException:
        response = (
            "===分析===\n当前持仓未配置 AI API。请在「设置」中填入 API Key 以获得真实分析。\n\n"
            "以下为模拟分析：\n"
            "根据你当前资产信息，组合整体处于可接受范围。"
            "建议关注各类资产的配比是否与你的风险偏好一致。\n\n"
            "===建议===\n1. 确保组合不过度集中在单一资产类别\n"
            "2. 定期审视持仓是否符合长期目标\n"
            "3. 如有短期波动，保持持有纪律\n\n"
            "===风险===\n暂无足够数据生成风险分析。\n\n"
            "===不行动理由===\n如果当前组合符合你的风险偏好和投资目标，不行动是完全合理的。"
        )

    parsed = parse_asset_analysis_response(response)

    assets = db.query(Asset).all()
    has_value = any(a.current_value for a in assets)
    has_cost = any(a.cost_basis for a in assets)
    if has_value and has_cost:
        completeness = "完整" if len(assets) >= 1 else "中等"
    elif has_value:
        completeness = "中等"
    else:
        completeness = "不足"

    analysis_text = parsed["analysis"]
    summary = analysis_text[:150] + "…" if len(analysis_text) > 150 else analysis_text
    full_advice = parsed["advice"]
    full_risks = parsed["risks"]

    record = AIAdvice(
        related_snapshot_id=snapshots[0].id if snapshots else None,
        snapshot_group_id=snapshot_group_id if snapshots else "",
        summary=summary,
        analysis=analysis_text,
        advice=full_advice,
        risks=full_risks,
        inaction_reason=parsed["inaction_reason"],
        suggested_action=parsed["suggested_action"],
        risk_level=parsed["risk_level"],
        prompt_version=ASSET_ANALYSIS_PROMPT_VERSION,
        data_completeness=completeness,
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    log.info("AI 分析完成")
    return {
        "id": record.id,
        "summary": summary,
        "analysis": analysis_text,
        "advice": full_advice,
        "risks": full_risks,
        "inaction_reason": parsed["inaction_reason"],
        "data_completeness": completeness,
        "data_completeness_note": parsed["data_completeness_note"],
        "suggested_action": record.suggested_action,
        "risk_level": record.risk_level,
        "prompt_version": record.prompt_version,
        "related_snapshot_id": record.related_snapshot_id,
        "snapshot_group_id": record.snapshot_group_id,
        "snapshot_count": len(snapshots),
        "disclaimer": record.disclaimer,
        "created_at": record.created_at,
    }


@router.get("/ai/history")
def list_ai_history(db: Session = Depends(get_db)):
    records = db.query(AIAdvice).order_by(AIAdvice.id.desc()).limit(20).all()
    return [
        {
            "id": r.id,
            "summary": r.summary or r.advice[:100] if r.advice else "",
            "advice": r.advice,
            "inaction_reason": r.inaction_reason,
            "suggested_action": r.suggested_action,
            "risk_level": r.risk_level,
            "prompt_version": r.prompt_version,
            "data_completeness": r.data_completeness,
            "related_snapshot_id": r.related_snapshot_id,
            "snapshot_group_id": r.snapshot_group_id,
            "disclaimer": r.disclaimer,
            "created_at": r.created_at,
        }
        for r in records
    ]


@router.post("/ai/test")
def test_ai_connection(data: AITestInput, db: Session = Depends(get_db)):
    active = get_active_ai_config(db)
    config = normalize_provider_config(
        {
            **active,
            "provider": data.provider or data.ai_provider or active["provider"],
            "api_key": data.api_key if data.api_key is not None else active["api_key"],
            "model": data.model or active["model"],
            "base_url": data.base_url or active["base_url"],
            "reasoning_effort": data.reasoning_effort or active["reasoning_effort"],
        }
    )
    provider = create_ai_provider(config)
    provider.chat("你只负责测试连接。", "简单回复：连接测试成功。")
    return {"message": f"连接成功 ({config['model']})", "status": "ok"}
