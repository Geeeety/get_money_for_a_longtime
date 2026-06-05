"""MVP smoke test for the local AI investment agent.

Run:
    conda run -n money python scripts/e2e_smoke.py

The script uses a temporary SQLite database and does not modify data/app.db.
"""

import os
import sys
import tempfile
from pathlib import Path


tmpdir = tempfile.TemporaryDirectory(prefix="gm_lt_e2e_")
os.environ["LOCAL_AI_DB_FILE"] = str(Path(tmpdir.name) / "app.db")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

from app.application import app  # noqa: E402


def main():
    client = TestClient(app)

    settings = client.get("/api/settings")
    settings.raise_for_status()
    settings_data = settings.json()
    assert settings_data["onboarding_completed"] is False
    assert "api_key" not in settings_data or settings_data["api_key"] == ""

    client.put(
        "/api/settings/onboarding",
        json={"completed": True},
    ).raise_for_status()
    client.put(
        "/api/settings/risk",
        json={
            "high_risk_education": True,
            "detailed_risk_explanation": True,
            "concentration_alert": True,
            "market_risk_alert": True,
        },
    ).raise_for_status()

    tag = client.post(
        "/api/tags",
        json={"tag_name": "E2E 核心", "tag_type": "策略", "description": "端到端验证标签"},
    )
    tag.raise_for_status()
    tag_id = tag.json()["tag"]["id"]

    asset = client.post(
        "/api/assets",
        json={
            "asset_name": "E2E 沪深300ETF",
            "asset_type": "基金",
            "current_value": 10000,
            "cost_basis": 9500,
            "current_profit": 500,
            "initial_change_type": "加仓 / 买入",
            "initial_change_amount": 9500,
            "strategy_tags": "长期核心",
            "holding_reason": "端到端测试资产",
        },
    )
    asset.raise_for_status()
    asset_id = asset.json()["id"]
    client.put(f"/api/assets/{asset_id}/tags", json={"tag_ids": [tag_id]}).raise_for_status()

    analysis = client.post("/api/ai/analyze")
    analysis.raise_for_status()
    advice_id = analysis.json()["id"]
    assert analysis.json()["snapshot_count"] >= 1

    tx = client.post(
        f"/api/assets/{asset_id}/transactions",
        json={
            "change_type": "加仓 / 买入",
            "amount": 1000,
            "value_after": 11000,
            "cost_after": 10500,
            "profit_after": 500,
            "related_advice_id": advice_id,
            "note": "E2E 追加投入",
        },
    )
    tx.raise_for_status()

    reviews = client.get("/api/reviews")
    reviews.raise_for_status()
    pending = reviews.json()["pending"]
    assert pending
    decision = next(item for item in pending if item["asset_name"] == "E2E 沪深300ETF")
    assert decision["related_advice_id"] == advice_id
    assert decision["snapshot_id"]

    review = client.post(
        "/api/reviews",
        json={
            "decision_id": decision["id"],
            "conclusion": "E2E 复盘：小额加仓符合原策略。",
            "result_profit": 120,
            "is_profitable": "盈利",
            "strategy_consistency": "符合",
            "emotional_trading": "否",
            "risk_reward_match": "匹配",
            "advice_effectiveness": "有效",
            "advice_helpful": "有效",
            "save_to_memory": True,
        },
    )
    review.raise_for_status()

    memories = client.get("/api/memories")
    memories.raise_for_status()
    assert memories.json()

    market = client.post("/api/market/analyze", json={"content": "市场出现短期波动，权益资产回调。"})
    market.raise_for_status()

    follow_up = client.post("/api/ai/follow-up", json={"question": "这次加仓需要注意什么？"})
    follow_up.raise_for_status()
    assert follow_up.json()["answer"]

    export = client.get("/api/data/export")
    export.raise_for_status()
    exported = export.json()
    assert exported["assets"]
    assert exported["api_call_logs"]

    print("E2E smoke test passed.")


if __name__ == "__main__":
    try:
        main()
    finally:
        tmpdir.cleanup()
