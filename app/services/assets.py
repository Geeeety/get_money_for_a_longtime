from sqlalchemy.orm import Session

from app.models import Asset, AssetTag, AssetTransaction, StrategyTag

INCREASE_TYPES = {"买入", "加仓", "加仓 / 买入"}
DECREASE_TYPES = {"卖出", "减仓", "减仓 / 卖出"}


def asset_profit(asset: Asset):
    if asset.current_profit is not None:
        return asset.current_profit
    if asset.cost_basis is not None:
        return (asset.current_value or 0) - (asset.cost_basis or 0)
    return None


def serialize_asset(db: Session, asset: Asset, include_counts: bool = True):
    profit = asset_profit(asset)
    profit_rate = (profit / asset.cost_basis * 100) if profit is not None and asset.cost_basis else 0
    linked_tags = (
        db.query(StrategyTag)
        .join(AssetTag, AssetTag.tag_id == StrategyTag.id)
        .filter(AssetTag.asset_id == asset.id)
        .order_by(StrategyTag.id)
        .all()
    )
    tag_names = [tag.tag_name for tag in linked_tags]
    data = {
        "id": asset.id,
        "asset_name": asset.asset_name,
        "asset_type": asset.asset_type,
        "current_value": asset.current_value,
        "cost_basis": asset.cost_basis,
        "current_profit": profit,
        "profit_rate": round(profit_rate, 2),
        "strategy_tags": "、".join(tag_names) if tag_names else asset.strategy_tags,
        "strategy_tag_ids": [tag.id for tag in linked_tags],
        "holding_reason": asset.holding_reason,
        "status": "已清仓" if (asset.current_value or 0) <= 0 else "持有中",
        "created_at": asset.created_at,
        "updated_at": asset.updated_at,
    }
    if include_counts:
        data["transaction_count"] = (
            db.query(AssetTransaction).filter(AssetTransaction.asset_id == asset.id).count()
        )
    return data


def serialize_transaction(t: AssetTransaction):
    return {
        "id": t.id,
        "asset_id": t.asset_id,
        "change_type": t.change_type,
        "amount": t.amount,
        "value_before": t.value_before,
        "value_after": t.value_after,
        "cost_before": t.cost_before,
        "cost_after": t.cost_after,
        "profit_before": t.profit_before,
        "profit_after": t.profit_after,
        "note": t.note,
        "change_date": t.change_date,
        "created_at": t.created_at,
    }


def infer_after_values(asset: Asset, data):
    value_before = asset.current_value or 0
    cost_before = asset.cost_basis
    profit_before = asset_profit(asset)
    amount = data.amount or 0

    value_after = data.value_after
    cost_after = data.cost_after

    if value_after is None:
        if data.change_type in INCREASE_TYPES:
            value_after = value_before + amount
        elif data.change_type in DECREASE_TYPES:
            value_after = max(0, value_before - amount)
        else:
            value_after = value_before

    base_cost = cost_before or 0
    if data.change_type in INCREASE_TYPES:
        cost_after = base_cost + amount
    elif data.change_type in DECREASE_TYPES:
        cost_after = max(0, base_cost - amount)
    elif cost_after is None:
        cost_after = cost_before

    if data.profit_after is not None:
        profit_after = data.profit_after
    elif cost_after is not None:
        profit_after = value_after - cost_after
    else:
        profit_after = None

    return value_before, value_after, cost_before, cost_after, profit_before, profit_after
