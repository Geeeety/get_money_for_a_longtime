import datetime

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AIAdvice, Asset, InvestmentDecision
from app.services.settings import get_or_create_profile


router = APIRouter(prefix="/api")


@router.get("/dashboard")
def get_dashboard(db: Session = Depends(get_db)):
    assets = db.query(Asset).all()
    total_value = sum(a.current_value or 0 for a in assets)
    total_cost = sum(a.cost_basis or 0 for a in assets if a.cost_basis)
    total_profit = sum(a.current_profit or 0 for a in assets if a.current_profit)

    if not total_profit and total_cost > 0:
        total_profit = total_value - total_cost

    profit_rate = (total_profit / total_cost * 100) if total_cost > 0 else 0

    allocation = {}
    for a in assets:
        t = a.asset_type
        allocation[t] = allocation.get(t, 0) + (a.current_value or 0)

    if total_value > 0:
        allocation = {k: round(v / total_value * 100, 1) for k, v in allocation.items()}

    if len(assets) == 0:
        risk_level = "低"
        risk_desc = "暂无资产"
    else:
        stock_ratio = allocation.get("股票", 0) + allocation.get("基金", 0)
        if stock_ratio > 70:
            risk_level = "高"
            risk_desc = "权益类资产占比偏高"
        elif stock_ratio > 50:
            risk_level = "中高"
            risk_desc = "权益类资产占比较高"
        elif stock_ratio > 30:
            risk_level = "中"
            risk_desc = "资产配置较为均衡"
        else:
            risk_level = "低"
            risk_desc = "资产配置偏保守"

    latest_advice = db.query(AIAdvice).order_by(AIAdvice.id.desc()).first()
    advice_data = None
    if latest_advice:
        advice_data = {
            "id": latest_advice.id,
            "summary": latest_advice.summary or latest_advice.advice,
            "advice": latest_advice.advice,
            "created_at": latest_advice.created_at,
        }

    recent = db.query(InvestmentDecision).order_by(InvestmentDecision.id.desc()).limit(5).all()
    recent_decisions = [
        {
            "id": d.id,
            "decision_type": d.decision_type,
            "asset_name": d.asset_name or "",
            "decision_time": d.decision_time,
        }
        for d in recent
    ]

    profile = get_or_create_profile(db)

    return {
        "total_value": round(total_value, 2),
        "total_profit": round(total_profit, 2),
        "profit_rate": round(profit_rate, 2),
            "risk_level": risk_level,
            "risk_description": risk_desc,
        "asset_count": len(assets),
        "allocation": allocation,
        "latest_advice": advice_data,
        "recent_decisions": recent_decisions,
        "last_updated": datetime.datetime.now().isoformat(),
        "profile": {
            "risk_preference": profile.risk_preference,
            "investment_goal": profile.investment_goal,
            "full_position_limit": profile.full_position_limit,
        },
    }


router.add_api_route("/assets/overview", get_dashboard, methods=["GET"])
