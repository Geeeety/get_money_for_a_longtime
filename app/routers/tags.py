from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Asset, AssetTag, StrategyTag
from app.schemas import AssetTagUpdate, StrategyTagCreate
from app.services.tags import ensure_default_tags, get_asset_tags as get_linked_asset_tags
from app.services.tags import serialize_tag, set_asset_tags, sync_asset_tag_cache


router = APIRouter(prefix="/api")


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
    asset_ids = [row.asset_id for row in db.query(AssetTag).filter(AssetTag.tag_id == tag_id).all()]
    db.query(AssetTag).filter(AssetTag.tag_id == tag_id).delete()
    db.delete(tag)
    for asset_id in asset_ids:
        asset = db.query(Asset).filter(Asset.id == asset_id).first()
        if asset:
            remaining_names = [linked.tag_name for linked in get_linked_asset_tags(db, asset.id)]
            sync_asset_tag_cache(asset, remaining_names)
    db.commit()
    return {"message": "标签已删除"}


@router.get("/assets/{asset_id}/tags")
def get_asset_tags(asset_id: int, db: Session = Depends(get_db)):
    asset = db.query(Asset).filter(Asset.id == asset_id).first()
    if not asset:
        raise HTTPException(404, "资产不存在")
    rows = get_linked_asset_tags(db, asset_id)
    return [serialize_tag(tag) for tag in rows]


@router.put("/assets/{asset_id}/tags")
def update_asset_tags(asset_id: int, data: AssetTagUpdate, db: Session = Depends(get_db)):
    asset = db.query(Asset).filter(Asset.id == asset_id).first()
    if not asset:
        raise HTTPException(404, "资产不存在")

    try:
        tags = set_asset_tags(db, asset, data.tag_ids)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    db.commit()
    return {"message": "资产标签已更新", "tags": [serialize_tag(tag) for tag in tags]}
