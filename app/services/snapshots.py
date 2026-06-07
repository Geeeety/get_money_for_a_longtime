import datetime
import uuid

from app.models import Asset, AssetSnapshot
from app.services.tags import get_asset_tag_names, migrate_asset_tag_cache_to_links


def create_asset_snapshots(db, source: str, snapshot_group_id: str | None = None) -> tuple[str, list[AssetSnapshot]]:
    group_id = snapshot_group_id or uuid.uuid4().hex
    snapshot_time = datetime.datetime.now().isoformat()
    assets = db.query(Asset).all()
    snapshots = []

    for asset in assets:
        migrate_asset_tag_cache_to_links(db, asset)
        snapshot = AssetSnapshot(
            snapshot_group_id=group_id,
            asset_id=asset.id,
            asset_name=asset.asset_name,
            asset_type=asset.asset_type,
            current_value=asset.current_value or 0,
            cost_basis=asset.cost_basis,
            current_profit=asset.current_profit,
            strategy_tags="、".join(get_asset_tag_names(db, asset)),
            source=source,
            snapshot_time=snapshot_time,
        )
        db.add(snapshot)
        snapshots.append(snapshot)

    db.flush()
    return group_id, snapshots
