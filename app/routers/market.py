from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import MarketAnalysis
from app.schemas import MarketInput
from app.services.ai import call_llm, get_asset_context


router = APIRouter(prefix="/api")


@router.post("/market/analyze")
def analyze_market(data: MarketInput, db: Session = Depends(get_db)):
    asset_context = get_asset_context(db)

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

    user_prompt = f"## 用户当前持仓\n{asset_context}\n\n## 市场信息\n{data.content}\n\n请分析以上市场信息对我投资组合的影响。"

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
        elif "===风险提醒===" in line:
            current = "risks"
            continue
        elif "===行动建议===" in line or "===关联持仓===" in line:
            if current != "analysis":
                continue
        elif "===免责声明===" in line:
            current = None

        if current == "analysis":
            analysis_text += line + "\n"
        elif current == "risks":
            risks_text += line + "\n"

    record = MarketAnalysis(
        content=data.content,
        analysis=analysis_text.strip() or response[:500],
        risks=risks_text.strip(),
    )
    db.add(record)
    db.commit()

    return {
        "analysis": record.analysis,
        "risks": record.risks,
        "created_at": record.created_at,
    }


@router.get("/market/history")
def list_market_history(db: Session = Depends(get_db)):
    records = db.query(MarketAnalysis).order_by(MarketAnalysis.id.desc()).limit(20).all()
    return [
        {
            "id": r.id,
            "content": r.content,
            "created_at": r.created_at,
        }
        for r in records
    ]

