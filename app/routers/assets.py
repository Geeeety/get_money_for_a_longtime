import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config import log
from app.database import get_db
from app.models import Asset, AssetSnapshot, AssetTag, AssetTransaction, InvestmentDecision
from app.schemas import AssetCreate, AssetTransactionCreate, AssetUpdate
from app.services.assets import asset_profit, infer_after_values, serialize_asset, serialize_transaction
from app.services.tags import ensure_tags_by_name, get_asset_tag_names, migrate_asset_tag_cache_to_links, set_asset_tags, split_tag_names


router = APIRouter(prefix="/api")
INVESTMENT_ACTION_TYPES = {"买入", "卖出", "加仓", "减仓", "加仓 / 买入", "减仓 / 卖出"}
ASSET_TYPES = {"股票", "基金", "贵金属", "债券", "现金"}
ASSET_TYPE_ALIASES = {"债券/债权": "债券"}


def add_decision_from_transaction(db: Session, asset: Asset, transaction: AssetTransaction, related_advice_id: int | None = None):
    if transaction.change_type not in INVESTMENT_ACTION_TYPES:
        return
    tag_names = get_asset_tag_names(db, asset)
    snapshot = AssetSnapshot(
        asset_id=asset.id,
        asset_name=asset.asset_name,
        asset_type=asset.asset_type,
        current_value=transaction.value_after or 0,
        cost_basis=transaction.cost_after,
        current_profit=transaction.profit_after,
        strategy_tags="、".join(tag_names),
        source="investment_action",
    )
    db.add(snapshot)
    db.flush()
    reason = transaction.note or "由资产变动自动生成的投资行动记录"
    db.add(
        InvestmentDecision(
            decision_type=transaction.change_type,
            asset_id=asset.id,
            asset_name=asset.asset_name,
            amount=transaction.amount,
            decision_time=transaction.change_date,
            decision_reason=reason,
            related_advice_id=related_advice_id,
            snapshot_id=snapshot.id,
        )
    )


@router.get("/assets")
def list_assets(asset_type: str | None = None, db: Session = Depends(get_db)):
    query = db.query(Asset)
    if asset_type:
        normalized_type = ASSET_TYPE_ALIASES.get(asset_type, asset_type)
        if normalized_type not in ASSET_TYPES:
            raise HTTPException(400, "资产类型不支持")
        query = query.filter(Asset.asset_type == normalized_type)
    assets = query.order_by(Asset.id.desc()).all()
    for asset in assets:
        migrate_asset_tag_cache_to_links(db, asset)
    db.commit()
    return [serialize_asset(db, a) for a in assets]


@router.get("/assets/{asset_id}")
def get_asset_detail(asset_id: int, db: Session = Depends(get_db)):
    asset = db.query(Asset).filter(Asset.id == asset_id).first()
    if not asset:
        raise HTTPException(404, "资产不存在")
    migrate_asset_tag_cache_to_links(db, asset)
    db.commit()
    transactions = (
        db.query(AssetTransaction)
        .filter(AssetTransaction.asset_id == asset_id)
        .order_by(AssetTransaction.change_date.desc(), AssetTransaction.id.desc())
        .all()
    )
    return {
        "asset": serialize_asset(db, asset),
        "transactions": [serialize_transaction(t) for t in transactions],
    }


@router.post("/assets")
def create_asset(data: AssetCreate, db: Session = Depends(get_db)):
    payload = data.model_dump(exclude={"initial_change_type", "initial_change_amount", "initial_change_date"})
    if payload.get("current_profit") is None and payload.get("cost_basis") is not None:
        payload["current_profit"] = (payload.get("current_value") or 0) - (payload.get("cost_basis") or 0)
    asset = Asset(**payload)
    db.add(asset)
    db.flush()
    tag_names = split_tag_names(payload.get("strategy_tags", ""))
    tags = ensure_tags_by_name(db, tag_names)
    set_asset_tags(db, asset, [tag.id for tag in tags])
    db.commit()
    db.refresh(asset)

    initial = AssetTransaction(
        asset_id=asset.id,
        change_type=data.initial_change_type or "初始建档",
        amount=data.initial_change_amount if data.initial_change_amount is not None else (asset.current_value or 0),
        value_before=0,
        value_after=asset.current_value or 0,
        cost_before=None,
        cost_after=asset.cost_basis,
        profit_before=None,
        profit_after=asset_profit(asset),
        note="创建资产档案时生成的初始持仓记录",
        change_date=data.initial_change_date or datetime.date.today().isoformat(),
    )
    db.add(initial)
    add_decision_from_transaction(db, asset, initial)
    db.commit()

    log.info(f"新增资产: {asset.asset_name} ({asset.asset_type}) = ¥{asset.current_value}")
    return {"id": asset.id, "message": "资产档案已创建"}


@router.put("/assets/{asset_id}")
def update_asset(asset_id: int, data: AssetUpdate, db: Session = Depends(get_db)):
    asset = db.query(Asset).filter(Asset.id == asset_id).first()
    if not asset:
        raise HTTPException(404, "资产不存在")
    updates = {k: v for k, v in data.model_dump().items() if v is not None}
    tag_text = updates.pop("strategy_tags", None)
    for k, v in updates.items():
        setattr(asset, k, v)
    if tag_text is not None:
        tags = ensure_tags_by_name(db, split_tag_names(tag_text))
        set_asset_tags(db, asset, [tag.id for tag in tags])
    if "current_profit" not in updates and asset.cost_basis is not None:
        asset.current_profit = (asset.current_value or 0) - (asset.cost_basis or 0)
    asset.updated_at = datetime.datetime.now().isoformat()
    db.commit()
    return {"message": "资产档案已更新"}


@router.delete("/assets/{asset_id}")
def delete_asset(asset_id: int, db: Session = Depends(get_db)):
    asset = db.query(Asset).filter(Asset.id == asset_id).first()
    if not asset:
        raise HTTPException(404, "资产不存在")
    db.query(AssetTransaction).filter(AssetTransaction.asset_id == asset_id).delete()
    db.query(AssetTag).filter(AssetTag.asset_id == asset_id).delete()
    db.delete(asset)
    db.commit()
    return {"message": "资产档案已删除"}


@router.get("/assets/{asset_id}/transactions")
def list_asset_transactions(asset_id: int, db: Session = Depends(get_db)):
    asset = db.query(Asset).filter(Asset.id == asset_id).first()
    if not asset:
        raise HTTPException(404, "资产不存在")
    rows = (
        db.query(AssetTransaction)
        .filter(AssetTransaction.asset_id == asset_id)
        .order_by(AssetTransaction.change_date.desc(), AssetTransaction.id.desc())
        .all()
    )
    return [serialize_transaction(r) for r in rows]


@router.post("/assets/{asset_id}/transactions")
def create_asset_transaction(asset_id: int, data: AssetTransactionCreate, db: Session = Depends(get_db)):
    asset = db.query(Asset).filter(Asset.id == asset_id).first()
    if not asset:
        raise HTTPException(404, "资产不存在")

    value_before, value_after, cost_before, cost_after, profit_before, profit_after = infer_after_values(asset, data)
    row = AssetTransaction(
        asset_id=asset.id,
        change_type=data.change_type,
        amount=data.amount,
        value_before=value_before,
        value_after=value_after,
        cost_before=cost_before,
        cost_after=cost_after,
        profit_before=profit_before,
        profit_after=profit_after,
        note=data.note,
        change_date=data.change_date or datetime.date.today().isoformat(),
    )
    db.add(row)
    add_decision_from_transaction(db, asset, row, related_advice_id=data.related_advice_id)

    asset.current_value = value_after
    asset.cost_basis = cost_after
    asset.current_profit = profit_after
    asset.updated_at = datetime.datetime.now().isoformat()
    db.commit()
    db.refresh(row)
    db.refresh(asset)

    log.info(f"资产变动: {asset.asset_name} {row.change_type} value {value_before} -> {value_after}")
    return {
        "message": "资产变动已记录",
        "transaction": serialize_transaction(row),
        "asset": serialize_asset(db, asset),
    }
