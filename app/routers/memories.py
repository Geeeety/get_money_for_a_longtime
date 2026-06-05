from fastapi import APIRouter, Depends, HTTPException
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


@router.delete("/memories/{memory_id}")
def delete_memory(memory_id: int, db: Session = Depends(get_db)):
    item = db.query(MemoryItem).filter(MemoryItem.id == memory_id).first()
    if not item:
        raise HTTPException(404, "长期记忆不存在")
    db.delete(item)
    db.commit()
    return {"message": "长期记忆已删除"}
