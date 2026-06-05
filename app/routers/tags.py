from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Asset, AssetTag, StrategyTag
from app.schemas import AssetTagUpdate, StrategyTagCreate


router = APIRouter(prefix="/api")

DEFAULT_TAGS = [
    ("长期核心", "策略", "长期持有的核心配置"),
    ("短期机会", "策略", "短期主题或阶段性机会"),
    ("避险资产", "资产属性", "用于降低组合波动或应对不确定性"),
    ("现金流", "策略", "关注稳定现金流或流动性"),
    ("观察中", "状态", "暂不行动，持续跟踪"),
    ("高风险投机", "风险", "高波动、高不确定性资产"),
]


def ensure_default_tags(db: Session):
    if db.query(StrategyTag).count() > 0:
        return
    for name, tag_type, description in DEFAULT_TAGS:
        db.add(StrategyTag(tag_name=name, tag_type=tag_type, description=description))
    db.commit()


def serialize_tag(tag: StrategyTag):
    return {
        "id": tag.id,
        "tag_name": tag.tag_name,
        "tag_type": tag.tag_type,
        "description": tag.description,
        "created_at": tag.created_at,
    }


@router.get("/tags")
def list_tags(db: Session = Depends(get_db)):
    ensure_default_tags(db)
    tags = db.query(StrategyTag).order_by(StrategyTag.id).all()
    return [serialize_tag(tag) for tag in tags]


@router.post("/tags")
def create_tag(data: StrategyTagCreate, db: Session = Depends(get_db)):
    tag_name = data.tag_name.strip()
    if not tag_name:
        raise HTTPException(400, "请填写标签名称")
    existing = db.query(StrategyTag).filter(StrategyTag.tag_name == tag_name).first()
    if existing:
        raise HTTPException(400, "标签已存在")
    tag = StrategyTag(tag_name=tag_name, tag_type=data.tag_type, description=data.description)
    db.add(tag)
    db.commit()
    db.refresh(tag)
    return {"message": "标签已创建", "tag": serialize_tag(tag)}


@router.delete("/tags/{tag_id}")
def delete_tag(tag_id: int, db: Session = Depends(get_db)):
    tag = db.query(StrategyTag).filter(StrategyTag.id == tag_id).first()
    if not tag:
        raise HTTPException(404, "标签不存在")
    db.query(AssetTag).filter(AssetTag.tag_id == tag_id).delete()
    db.delete(tag)
    db.commit()
    return {"message": "标签已删除"}


@router.get("/assets/{asset_id}/tags")
def get_asset_tags(asset_id: int, db: Session = Depends(get_db)):
    asset = db.query(Asset).filter(Asset.id == asset_id).first()
    if not asset:
        raise HTTPException(404, "资产不存在")
    rows = (
        db.query(StrategyTag)
        .join(AssetTag, AssetTag.tag_id == StrategyTag.id)
        .filter(AssetTag.asset_id == asset_id)
        .order_by(StrategyTag.id)
        .all()
    )
    return [serialize_tag(tag) for tag in rows]


@router.put("/assets/{asset_id}/tags")
def update_asset_tags(asset_id: int, data: AssetTagUpdate, db: Session = Depends(get_db)):
    asset = db.query(Asset).filter(Asset.id == asset_id).first()
    if not asset:
        raise HTTPException(404, "资产不存在")

    tag_ids = list(dict.fromkeys(data.tag_ids))
    if tag_ids:
        existing_ids = {tag.id for tag in db.query(StrategyTag).filter(StrategyTag.id.in_(tag_ids)).all()}
        missing = [tag_id for tag_id in tag_ids if tag_id not in existing_ids]
        if missing:
            raise HTTPException(400, "包含不存在的标签")

    db.query(AssetTag).filter(AssetTag.asset_id == asset_id).delete()
    for tag_id in tag_ids:
        db.add(AssetTag(asset_id=asset_id, tag_id=tag_id))

    tags = db.query(StrategyTag).filter(StrategyTag.id.in_(tag_ids)).order_by(StrategyTag.id).all() if tag_ids else []
    asset.strategy_tags = "、".join(tag.tag_name for tag in tags) if tags else ""
    db.commit()
    return {"message": "资产标签已更新", "tags": [serialize_tag(tag) for tag in tags]}
