from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config import log
from app.database import get_db
from app.models import AIAdvice, InvestmentDecision, MemoryItem, Review
from app.schemas import ReviewCreate


router = APIRouter(prefix="/api")


@router.get("/reviews")
def list_reviews(db: Session = Depends(get_db)):
    reviews = db.query(Review).order_by(Review.id.desc()).all()
    pending = (
        db.query(InvestmentDecision)
        .filter(InvestmentDecision.reviewed == 0)
        .order_by(InvestmentDecision.id.desc())
        .all()
    )
    # batch-fetch related advice labels
    advice_ids = {d.related_advice_id for d in pending if d.related_advice_id}
    advice_map = {}
    if advice_ids:
        for a in db.query(AIAdvice).filter(AIAdvice.id.in_(advice_ids)).all():
            label = f"{a.created_at[:5] if a.created_at else '--'} {a.suggested_action or '建议'}"
            if a.summary:
                label += f" - {a.summary[:40]}"
            advice_map[a.id] = label
    return {
        "reviews": [
            {
                "id": r.id,
                "decision_id": r.decision_id,
                "result_profit": r.result_profit,
                "is_profitable": r.is_profitable,
                "strategy_consistency": r.strategy_consistency,
                "emotional_trading": r.emotional_trading,
                "risk_reward_match": r.risk_reward_match,
                "conclusion": r.conclusion,
                "advice_effectiveness": r.advice_effectiveness or r.advice_helpful,
                "advice_helpful": r.advice_helpful,
                "created_at": r.created_at,
            }
            for r in reviews
        ],
        "pending": [
            {
                "id": d.id,
                "decision_type": d.decision_type,
                "asset_name": d.asset_name,
                "decision_time": d.decision_time,
                "related_advice_id": d.related_advice_id,
                "related_advice_label": advice_map.get(d.related_advice_id, ""),
                "snapshot_id": d.snapshot_id,
            }
            for d in pending
        ],
    }


@router.post("/reviews")
def create_review(data: ReviewCreate, db: Session = Depends(get_db)):
    decision = db.query(InvestmentDecision).filter(InvestmentDecision.id == data.decision_id).first()
    if not decision:
        raise HTTPException(404, "决策记录不存在")

    review = Review(
        decision_id=data.decision_id,
        result_profit=data.result_profit,
        is_profitable=data.is_profitable,
        strategy_consistency=data.strategy_consistency,
        emotional_trading=data.emotional_trading,
        risk_reward_match=data.risk_reward_match,
        conclusion=data.conclusion,
        advice_effectiveness=data.advice_effectiveness or data.advice_helpful,
        advice_helpful=data.advice_helpful,
    )
    db.add(review)

    decision.reviewed = 1
    db.commit()
    db.refresh(review)

    if data.save_to_memory and data.conclusion.strip():
        mem = MemoryItem(
            memory_type="投资经验",
            content=data.conclusion.strip(),
            source_review_id=review.id,
        )
        db.add(mem)
        db.commit()
        log.info(f"已写入长期记忆: {data.conclusion[:50]}…")

    log.info(f"复盘完成: 决策 #{data.decision_id}")
    return {"id": review.id, "message": "复盘已保存", "memory_saved": data.save_to_memory}
