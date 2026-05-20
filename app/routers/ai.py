import httpx
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config import DEFAULT_AI_BASE_URL, DEFAULT_AI_MODEL, DEFAULT_REASONING_EFFORT, log
from app.database import get_db
from app.models import AIAdvice, Asset
from app.schemas import AITestInput
from app.services.ai import call_llm, get_asset_context
from app.services.settings import get_setting


router = APIRouter(prefix="/api")


@router.post("/ai/analyze")
def generate_ai_analysis(db: Session = Depends(get_db)):
    asset_context = get_asset_context(db)

    system_prompt = (
        "你是一位专业的个人投资分析助手。你的任务是基于用户的资产信息进行客观分析。\n\n"
        "原则：\n"
        "1. 不承诺收益，不推荐具体个股\n"
        "2. 优先提示风险，再给出建议\n"
        "3. 若数据不足，明确告知用户\n"
        "4. 用通俗的中文，避免复杂术语\n"
        "5. 必须给出「不行动」的合理性说明\n\n"
        "请输出以下结构（用中文）：\n"
        "===分析===\n（资产配置分析，指出合理和不足的地方）\n"
        "===建议===\n（具体的行动建议，包括调整方向）\n"
        "===风险===\n（当前主要风险点）\n"
        "===不行动理由===\n（如果用户选择不动也是合理的理由）"
    )

    user_prompt = f"请分析我当前的投资组合：\n\n{asset_context}"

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

    analysis_text = advice_text = risks_text = ""
    current_section = None
    for line in response.split("\n"):
        if "===分析===" in line:
            current_section = "analysis"
            continue
        elif "===建议===" in line:
            current_section = "advice"
            continue
        elif "===风险===" in line:
            current_section = "risks"
            continue
        elif "===不行动理由===" in line:
            current_section = "no_action"
            continue

        if current_section == "analysis":
            analysis_text += line + "\n"
        elif current_section == "advice":
            advice_text += line + "\n"
        elif current_section == "risks":
            risks_text += line + "\n"

    no_action_text = ""
    for line in response.split("\n"):
        if "===不行动理由===" in line:
            current_section = "no_action"
            continue
        if current_section == "no_action":
            no_action_text += line + "\n"

    assets = db.query(Asset).all()
    has_value = any(a.current_value for a in assets)
    has_cost = any(a.cost_basis for a in assets)
    if has_value and has_cost:
        completeness = "完整" if len(assets) >= 1 else "中等"
    elif has_value:
        completeness = "中等"
    else:
        completeness = "不足"

    summary = analysis_text.strip()[:150] + "…" if len(analysis_text.strip()) > 150 else analysis_text.strip()
    full_advice = advice_text.strip()
    full_risks = risks_text.strip()

    record = AIAdvice(
        summary=summary,
        analysis=analysis_text.strip(),
        advice=full_advice,
        risks=full_risks,
        inaction_reason=no_action_text.strip(),
        data_completeness=completeness,
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    log.info("AI 分析完成")
    return {
        "id": record.id,
        "summary": summary,
        "analysis": analysis_text.strip(),
        "advice": full_advice,
        "risks": full_risks,
        "inaction_reason": no_action_text.strip(),
        "data_completeness": completeness,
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
            "data_completeness": r.data_completeness,
            "disclaimer": r.disclaimer,
            "created_at": r.created_at,
        }
        for r in records
    ]


@router.post("/ai/test")
def test_ai_connection(data: AITestInput, db: Session = Depends(get_db)):
    api_key = data.api_key or get_setting(db, "api_key", "")
    model = data.model or get_setting(db, "model", DEFAULT_AI_MODEL)
    base_url = data.base_url or get_setting(db, "base_url", DEFAULT_AI_BASE_URL)
    reasoning_effort = data.reasoning_effort or get_setting(db, "reasoning_effort", DEFAULT_REASONING_EFFORT)

    if not api_key:
        raise HTTPException(400, "请提供 API Key")

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    payload = {
        "model": model,
        "messages": [
            {"role": "user", "content": "简单回复：连接测试成功。"}
        ],
        "max_tokens": 50,
    }
    if reasoning_effort in ("high", "max"):
        payload["reasoning_effort"] = reasoning_effort

    try:
        resp = httpx.post(
            f"{base_url.rstrip('/')}/chat/completions",
            headers=headers,
            json=payload,
            timeout=15.0,
        )
        resp.raise_for_status()
        return {"message": f"连接成功 ({model})", "status": "ok"}
    except httpx.HTTPStatusError as e:
        raise HTTPException(502, f"API 返回错误 ({e.response.status_code}): {e.response.text[:150]}")
    except httpx.TimeoutException:
        raise HTTPException(504, "连接超时，请检查 API 地址")
    except Exception as e:
        raise HTTPException(500, f"连接失败: {str(e)[:150]}")
