from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config import log
from app.database import get_db
from app.models import InvestmentDecision, MemoryItem, Review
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
    return {
        "reviews": [
            {
                "id": r.id,
                "decision_id": r.decision_id,
                "conclusion": r.conclusion,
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
        conclusion=data.conclusion,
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
