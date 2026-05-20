from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import MemoryItem


router = APIRouter(prefix="/api")


@router.get("/memories")
def list_memories(db: Session = Depends(get_db)):
    items = db.query(MemoryItem).order_by(MemoryItem.id.desc()).all()
    return [
        {
            "id": m.id,
            "memory_type": m.memory_type,
            "content": m.content,
            "created_at": m.created_at,
        }
        for m in items
    ]

