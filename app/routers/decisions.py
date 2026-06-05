import datetime

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.config import log
from app.database import get_db
from app.models import AIAdvice, Asset, InvestmentDecision
from app.schemas import DecisionCreate


router = APIRouter(prefix="/api")


@router.get("/decisions")
def list_decisions(db: Session = Depends(get_db)):
    decisions = db.query(InvestmentDecision).order_by(InvestmentDecision.id.desc()).all()
    # batch-fetch related advice summaries
    advice_ids = {d.related_advice_id for d in decisions if d.related_advice_id}
    advice_map = {}
    if advice_ids:
        advices = db.query(AIAdvice).filter(AIAdvice.id.in_(advice_ids)).all()
        for a in advices:
            label = f"{a.created_at[:5] if a.created_at else '--'} {a.suggested_action or '建议'}"
            if a.summary and len(a.summary) > 0:
                short = a.summary[:40]
                label += f" - {short}"
            advice_map[a.id] = label
    return [
        {
            "id": d.id,
            "decision_type": d.decision_type,
            "asset_id": d.asset_id,
            "asset_name": d.asset_name,
            "amount": d.amount,
            "decision_time": d.decision_time,
            "decision_reason": d.decision_reason,
            "related_advice_id": d.related_advice_id,
            "related_advice_label": advice_map.get(d.related_advice_id, ""),
            "reviewed": bool(d.reviewed),
            "created_at": d.created_at,
        }
        for d in decisions
    ]


@router.post("/decisions")
def create_decision(data: DecisionCreate, db: Session = Depends(get_db)):
    asset_name = ""
    if data.asset_id:
        asset = db.query(Asset).filter(Asset.id == data.asset_id).first()
        if asset:
            asset_name = asset.asset_name

    decision = InvestmentDecision(
        decision_type=data.decision_type,
        asset_id=data.asset_id,
        asset_name=asset_name,
        amount=data.amount,
        decision_time=data.decision_time or datetime.date.today().isoformat(),
        decision_reason=data.decision_reason,
    )
    db.add(decision)
    db.commit()
    db.refresh(decision)
    log.info(f"决策记录: {decision.decision_type} {asset_name}")
    return {"id": decision.id, "message": "决策已记录"}
