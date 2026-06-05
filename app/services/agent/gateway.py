from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import AIAdvice, Asset, AssetSnapshot, InvestmentDecision, MarketAnalysis, MemoryItem, Review
from app.services.ai import call_llm, get_asset_context
from app.services.ai_parser import parse_asset_analysis_response
from app.services.prompts import ASSET_ANALYSIS_PROMPT_VERSION, build_asset_analysis_prompt
from app.services.snapshots import create_asset_snapshots


def build_context(db: Session) -> str:
    return get_asset_context(db)


def generate_asset_analysis(db: Session, asset_context: str) -> dict:
    snapshot_group_id, snapshots = create_asset_snapshots(db, source="agent_portfolio_analysis")
    system_prompt, user_prompt = build_asset_analysis_prompt(asset_context)
    try:
        response = call_llm(system_prompt, user_prompt, db)
    except HTTPException:
        response = (
            "===分析===\n当前持仓未配置 AI API。以下为基于本地数据的模拟分析："
            "建议先确认资产配置是否过度集中，并补充成本、收益和持有原因。\n\n"
            "===建议===\n优先完善资产数据，并保持定期复盘。\n\n"
            "===风险===\n暂无足够数据生成完整风险分析。\n\n"
            "===不行动理由===\n如果当前组合符合你的风险偏好和投资目标，不行动是合理的。"
        )
    parsed = parse_asset_analysis_response(response)

    assets = db.query(Asset).all()
    has_value = any(a.current_value for a in assets)
    has_cost = any(a.cost_basis for a in assets)
    completeness = "完整" if has_value and has_cost and assets else "中等" if has_value else "不足"
    return {
        **parsed,
        "raw_output": response,
        "data_completeness": completeness,
        "prompt_version": ASSET_ANALYSIS_PROMPT_VERSION,
        "snapshot_group_id": snapshot_group_id if snapshots else "",
        "related_snapshot_id": snapshots[0].id if snapshots else None,
        "snapshot_count": len(snapshots),
    }


def save_asset_advice(db: Session, result: dict) -> AIAdvice:
    analysis = result.get("analysis", "")
    summary = analysis[:150] + "…" if len(analysis) > 150 else analysis
    record = AIAdvice(
        related_snapshot_id=result.get("related_snapshot_id"),
        snapshot_group_id=result.get("snapshot_group_id", ""),
        summary=summary,
        analysis=analysis,
        advice=result.get("advice", ""),
        risks=result.get("risks", ""),
        inaction_reason=result.get("inaction_reason", ""),
        suggested_action=result.get("suggested_action", "观察"),
        risk_level=result.get("risk_level", "中"),
        prompt_version=result.get("prompt_version", ASSET_ANALYSIS_PROMPT_VERSION),
        data_completeness=result.get("data_completeness", "中等"),
        disclaimer=result.get("disclaimer"),
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def generate_market_analysis(db: Session, content: str, asset_context: str) -> dict:
    system_prompt = (
        "你是一个投资市场信息分析助手。你的任务是将市场信息与用户的持仓关联起来。\n\n"
        "原则：\n"
        "1. 优先分析该信息对用户现有持仓的影响\n"
        "2. 风险提醒优先于机会发现\n"
        "3. 如果信息与用户持仓无明显关系，请如实说明\n"
        "4. 不推荐具体股票或基金\n"
        "5. 给出行动或不行动的建议\n\n"
        "请用以下结构输出（中文）：\n"
        "===影响分析===\n（这件事可能影响哪些资产，为什么）\n"
        "===关联持仓===\n（与用户具体持仓的关联）\n"
        "===风险提醒===\n（需要关注的风险）\n"
        "===行动建议===\n（是否需要行动，以及不行动是否合理）\n"
        "===免责声明===\nAI 分析仅供参考，不构成投资建议。"
    )
    user_prompt = f"## 用户当前持仓\n{asset_context}\n\n## 市场信息\n{content}\n\n请分析以上市场信息对我投资组合的影响。"
    try:
        response = call_llm(system_prompt, user_prompt, db)
    except HTTPException:
        response = (
            "===影响分析===\n需配置 AI API 以获得真实分析。\n\n"
            "===关联持仓===\n--\n\n"
            "===风险提醒===\n--\n\n"
            "===行动建议===\n建议先在「设置」中配置 AI API Key。\n\n"
            "===免责声明===\nAI 分析仅供参考，不构成投资建议。"
        )

    analysis_text = risks_text = ""
    current = None
    for line in response.split("\n"):
        if "===影响分析===" in line:
            current = "analysis"
            continue
        if "===风险提醒===" in line:
            current = "risks"
            continue
        if "===行动建议===" in line or "===关联持仓===" in line:
            if current != "analysis":
                continue
        if "===免责声明===" in line:
            current = None
            continue
        if current == "analysis":
            analysis_text += line + "\n"
        elif current == "risks":
            risks_text += line + "\n"

    return {"analysis": analysis_text.strip() or response[:500], "risks": risks_text.strip(), "raw_output": response}


def save_market_analysis(db: Session, content: str, result: dict) -> MarketAnalysis:
    record = MarketAnalysis(content=content, analysis=result.get("analysis", ""), risks=result.get("risks", ""))
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def build_review_context(db: Session, decision_id: int) -> dict:
    decision = db.query(InvestmentDecision).filter(InvestmentDecision.id == decision_id).first()
    if not decision:
        raise HTTPException(404, "决策记录不存在")

    advice = db.query(AIAdvice).filter(AIAdvice.id == decision.related_advice_id).first() if decision.related_advice_id else None
    snapshot = db.query(AssetSnapshot).filter(AssetSnapshot.id == decision.snapshot_id).first() if decision.snapshot_id else None
    asset = db.query(Asset).filter(Asset.id == decision.asset_id).first() if decision.asset_id else None

    parts = [
        f"决策ID：{decision.id}",
        f"决策类型：{decision.decision_type}",
        f"资产：{decision.asset_name or (asset.asset_name if asset else '--')}",
        f"金额：{decision.amount if decision.amount is not None else '--'}",
        f"决策日期：{decision.decision_time}",
        f"决策原因：{decision.decision_reason or '--'}",
    ]
    if snapshot:
        parts.extend(
            [
                "决策时快照：",
                f"- 市值：{snapshot.current_value}",
                f"- 成本：{snapshot.cost_basis if snapshot.cost_basis is not None else '--'}",
                f"- 收益：{snapshot.current_profit if snapshot.current_profit is not None else '--'}",
                f"- 策略标签：{snapshot.strategy_tags or '--'}",
            ]
        )
    if asset:
        parts.extend(
            [
                "当前资产状态：",
                f"- 市值：{asset.current_value}",
                f"- 成本：{asset.cost_basis if asset.cost_basis is not None else '--'}",
                f"- 收益：{asset.current_profit if asset.current_profit is not None else '--'}",
                f"- 持有原因：{asset.holding_reason or '--'}",
            ]
        )
    if advice:
        parts.extend(
            [
                "关联 AI 建议：",
                f"- 摘要：{advice.summary or '--'}",
                f"- 建议：{advice.advice or '--'}",
                f"- 风险：{advice.risks or '--'}",
            ]
        )

    return {
        "decision": decision,
        "advice": advice,
        "snapshot": snapshot,
        "asset": asset,
        "context_text": "\n".join(parts),
    }


def generate_review_draft(db: Session, review_context: dict) -> dict:
    context_text = review_context.get("context_text", "")
    system_prompt = (
        "你是一个投资复盘智能体。你只能基于证据生成复盘草稿，不替用户最终定性。\n"
        "输出必须包含：===复盘草稿===、===策略一致性===、===风险收益匹配===、===AI建议有效性===、===记忆候选===。\n"
        "记忆候选应是一句话、可复用、等待用户确认。"
    )
    user_prompt = f"请基于以下投资决策证据生成复盘草稿：\n\n{context_text}"
    try:
        response = call_llm(system_prompt, user_prompt, db)
    except HTTPException:
        decision = review_context.get("decision")
        asset = review_context.get("asset")
        response = (
            "===复盘草稿===\n"
            f"这是一次关于 {decision.asset_name if decision else '资产'} 的{decision.decision_type if decision else '投资'}决策。"
            "当前未配置 AI API，建议用户补充实际收益、执行纪律和情绪因素后再保存复盘。\n\n"
            "===策略一致性===\n待用户确认。\n\n"
            "===风险收益匹配===\n需结合当前收益和回撤确认。\n\n"
            "===AI建议有效性===\n需结合当时建议与实际执行确认。\n\n"
            "===记忆候选===\n"
            f"对 {asset.asset_name if asset else '单项资产'} 的买卖复盘应同时记录当时理由、后续收益和是否偏离原策略。"
        )

    return {
        "draft_conclusion": _extract_section(response, "复盘草稿") or response[:500],
        "strategy_consistency": _extract_section(response, "策略一致性"),
        "risk_reward_match": _extract_section(response, "风险收益匹配"),
        "advice_effectiveness": _extract_section(response, "AI建议有效性"),
        "memory_candidate": _extract_section(response, "记忆候选"),
        "raw_output": response,
        "decision_id": review_context.get("decision").id if review_context.get("decision") else None,
        "related_advice_id": review_context.get("advice").id if review_context.get("advice") else None,
        "snapshot_id": review_context.get("snapshot").id if review_context.get("snapshot") else None,
        "asset_name": review_context.get("asset").asset_name if review_context.get("asset") else "",
    }


def build_memory_candidate_context(
    db: Session,
    review_id: int | None = None,
    decision_id: int | None = None,
    source_text: str = "",
) -> dict:
    review = db.query(Review).filter(Review.id == review_id).first() if review_id else None
    if review_id and not review:
        raise HTTPException(404, "复盘记录不存在")

    decision = None
    if review:
        decision = db.query(InvestmentDecision).filter(InvestmentDecision.id == review.decision_id).first()
    elif decision_id:
        decision = db.query(InvestmentDecision).filter(InvestmentDecision.id == decision_id).first()
        if not decision:
            raise HTTPException(404, "决策记录不存在")

    parts = []
    if review:
        parts.extend(
            [
                f"复盘ID：{review.id}",
                f"复盘结论：{review.conclusion or '--'}",
                f"收益结果：{review.result_profit if review.result_profit is not None else '--'}",
                f"策略一致性：{review.strategy_consistency or '--'}",
                f"风险收益匹配：{review.risk_reward_match or '--'}",
                f"AI建议有效性：{review.advice_effectiveness or review.advice_helpful or '--'}",
            ]
        )
    if decision:
        parts.extend(
            [
                f"决策类型：{decision.decision_type}",
                f"资产：{decision.asset_name or '--'}",
                f"决策原因：{decision.decision_reason or '--'}",
            ]
        )
    if source_text.strip():
        parts.append(f"补充材料：{source_text.strip()}")
    if not parts:
        raise HTTPException(400, "请提供复盘、决策或候选文本")

    return {"review": review, "decision": decision, "context_text": "\n".join(parts)}


def generate_memory_candidate(db: Session, memory_context: dict) -> dict:
    context_text = memory_context.get("context_text", "")
    system_prompt = (
        "你是长期记忆整理智能体。请从投资复盘中抽取一条可复用经验。\n"
        "只输出一条候选记忆，要求具体、短、可被未来 AI 分析引用，不要写成投资建议。"
    )
    try:
        response = call_llm(system_prompt, context_text, db)
    except HTTPException:
        response = "复盘投资行动时，应同时记录原始决策理由、实际收益结果、是否遵守策略以及当时 AI 建议是否真正有帮助。"

    candidate = response.strip().split("\n")[0].strip(" -：:")
    return {
        "candidate": candidate,
        "raw_output": response,
        "review_id": memory_context.get("review").id if memory_context.get("review") else None,
        "decision_id": memory_context.get("decision").id if memory_context.get("decision") else None,
    }


def save_memory_item(db: Session, content: str, source_review_id: int | None = None) -> MemoryItem:
    row = MemoryItem(
        memory_type="投资经验",
        content=content.strip(),
        source_review_id=source_review_id,
        user_confirmed=1,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def _extract_section(text: str, name: str) -> str:
    marker = f"==={name}==="
    if marker not in text:
        return ""
    after = text.split(marker, 1)[1]
    collected = []
    for line in after.splitlines():
        if line.strip().startswith("==="):
            break
        if line.strip():
            collected.append(line.strip())
    return "\n".join(collected).strip()
