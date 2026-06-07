from sqlalchemy.orm import Session

from app.models import Asset, AssetTag, StrategyTag


DEFAULT_TAGS = [
    ("长期核心", "策略", "长期持有的核心配置"),
    ("短期机会", "策略", "短期主题或阶段性机会"),
    ("避险资产", "资产属性", "用于降低组合波动或应对不确定性"),
    ("现金流", "策略", "关注稳定现金流或流动性"),
    ("观察中", "状态", "暂不行动，持续跟踪"),
    ("高风险投机", "风险", "高波动、高不确定性资产"),
]


def split_tag_names(text: str | None) -> list[str]:
    if not text:
        return []
    normalized = text.replace(",", "、").replace("，", "、")
    return list(dict.fromkeys(name.strip() for name in normalized.split("、") if name.strip()))


def serialize_tag(tag: StrategyTag):
    return {
        "id": tag.id,
        "tag_name": tag.tag_name,
        "tag_type": tag.tag_type,
        "description": tag.description,
        "created_at": tag.created_at,
    }


def ensure_default_tags(db: Session):
    if db.query(StrategyTag).count() > 0:
        return
    for name, tag_type, description in DEFAULT_TAGS:
        db.add(StrategyTag(tag_name=name, tag_type=tag_type, description=description))
    db.commit()


def get_asset_tags(db: Session, asset_id: int) -> list[StrategyTag]:
    return (
        db.query(StrategyTag)
        .join(AssetTag, AssetTag.tag_id == StrategyTag.id)
        .filter(AssetTag.asset_id == asset_id)
        .order_by(StrategyTag.id)
        .all()
    )


def get_asset_tag_names(db: Session, asset: Asset) -> list[str]:
    linked_tags = get_asset_tags(db, asset.id)
    if linked_tags:
        return [tag.tag_name for tag in linked_tags]
    return split_tag_names(asset.strategy_tags)


def get_asset_tag_ids(db: Session, asset_id: int) -> list[int]:
    return [tag.id for tag in get_asset_tags(db, asset_id)]


def ensure_tags_by_name(db: Session, tag_names: list[str]) -> list[StrategyTag]:
    tags: list[StrategyTag] = []
    for name in list(dict.fromkeys(tag_names)):
        tag = db.query(StrategyTag).filter(StrategyTag.tag_name == name).first()
        if not tag:
            tag = StrategyTag(tag_name=name, tag_type="策略", description="")
            db.add(tag)
            db.flush()
        tags.append(tag)
    return tags


def set_asset_tags(db: Session, asset: Asset, tag_ids: list[int]) -> list[StrategyTag]:
    deduped_ids = list(dict.fromkeys(tag_ids))
    tags = (
        db.query(StrategyTag).filter(StrategyTag.id.in_(deduped_ids)).order_by(StrategyTag.id).all()
        if deduped_ids
        else []
    )
    existing_ids = {tag.id for tag in tags}
    missing = [tag_id for tag_id in deduped_ids if tag_id not in existing_ids]
    if missing:
        raise ValueError("包含不存在的标签")

    db.query(AssetTag).filter(AssetTag.asset_id == asset.id).delete()
    for tag in tags:
        db.add(AssetTag(asset_id=asset.id, tag_id=tag.id))
    sync_asset_tag_cache(asset, [tag.tag_name for tag in tags])
    return tags


def migrate_asset_tag_cache_to_links(db: Session, asset: Asset) -> list[StrategyTag]:
    if get_asset_tags(db, asset.id):
        return get_asset_tags(db, asset.id)
    tag_names = split_tag_names(asset.strategy_tags)
    if not tag_names:
        return []
    tags = ensure_tags_by_name(db, tag_names)
    for tag in tags:
        db.add(AssetTag(asset_id=asset.id, tag_id=tag.id))
    sync_asset_tag_cache(asset, [tag.tag_name for tag in tags])
    return tags


def sync_asset_tag_cache(asset: Asset, tag_names: list[str]):
    asset.strategy_tags = "、".join(list(dict.fromkeys(tag_names)))
