"""Agent v1 smoke test.

Run:
    conda run -n money python scripts/agent_e2e_smoke.py

The script uses a temporary SQLite database and does not modify data/app.db.
"""

import os
import sys
import tempfile
from pathlib import Path


tmpdir = tempfile.TemporaryDirectory(prefix="gm_lt_agent_e2e_")
os.environ["LOCAL_AI_DB_FILE"] = str(Path(tmpdir.name) / "app.db")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

from app.application import app  # noqa: E402


def main():
    client = TestClient(app)

    asset = client.post(
        "/api/assets",
        json={
            "asset_name": "Agent E2E 沪深300ETF",
            "asset_type": "基金",
            "current_value": 10000,
            "cost_basis": 9500,
            "current_profit": 500,
            "initial_change_type": "初始建档",
            "strategy_tags": "长期核心",
            "holding_reason": "Agent E2E 测试资产",
        },
    )
    asset.raise_for_status()
    asset_id = asset.json()["id"]

    portfolio = client.post("/api/agent/tasks/portfolio-analysis")
    portfolio.raise_for_status()
    portfolio_data = portfolio.json()
    assert portfolio_data["run_id"]
    assert portfolio_data["artifact_id"]

    market = client.post(
        "/api/agent/tasks/market-text-analysis",
        json={"content": "权益市场短期回调，指数基金波动加大。"},
    )
    market.raise_for_status()
    assert market.json()["run_id"]

    capabilities = client.get("/api/agent/capabilities")
    capabilities.raise_for_status()
    assert capabilities.json()["market_url_analysis"]["fallback"] == "paste_text"

    market_url = client.post(
        "/api/agent/tasks/market-url-analysis",
        json={"url": "https://example.com/news"},
    )
    market_url.raise_for_status()
    market_url_data = market_url.json()
    assert market_url_data["status"] == "search_unavailable"
    assert market_url_data["fallback_action"] == "paste_text"

    tx = client.post(
        f"/api/assets/{asset_id}/transactions",
        json={
            "change_type": "加仓 / 买入",
            "amount": 1000,
            "value_after": 11000,
            "cost_after": 10500,
            "profit_after": 500,
            "related_advice_id": portfolio_data["id"],
            "note": "Agent E2E 关联建议后加仓",
        },
    )
    tx.raise_for_status()

    reviews = client.get("/api/reviews")
    reviews.raise_for_status()
    pending = reviews.json()["pending"]
    decision = next(
        item
        for item in pending
        if item["asset_name"] == "Agent E2E 沪深300ETF" and item["related_advice_id"] == portfolio_data["id"]
    )

    draft = client.post("/api/agent/tasks/review-decision", json={"decision_id": decision["id"]})
    draft.raise_for_status()
    assert draft.json()["draft_conclusion"]

    review = client.post(
        "/api/reviews",
        json={
            "decision_id": decision["id"],
            "conclusion": "Agent E2E 复盘：本次加仓符合长期核心策略，后续继续关注波动。",
            "result_profit": 100,
            "is_profitable": "盈利",
            "strategy_consistency": "符合",
            "emotional_trading": "否",
            "risk_reward_match": "匹配",
            "advice_effectiveness": "有效",
            "advice_helpful": "有效",
        },
    )
    review.raise_for_status()
    review_id = review.json()["id"]

    memory = client.post("/api/agent/tasks/memory-candidate", json={"review_id": review_id})
    memory.raise_for_status()
    memory_data = memory.json()
    assert memory_data["requires_confirmation"] is True
    memory_run_id = memory_data["run_id"]

    steps = client.get(f"/api/agent/runs/{memory_run_id}/steps")
    artifacts = client.get(f"/api/agent/runs/{memory_run_id}/artifacts")
    checkpoint = client.get(f"/api/agent/runs/{memory_run_id}/checkpoint")
    steps.raise_for_status()
    artifacts.raise_for_status()
    checkpoint.raise_for_status()
    assert len(steps.json()) >= 5
    assert any(item["artifact_type"] == "memory_candidate" for item in artifacts.json())
    assert checkpoint.json()["checkpoint"]

    confirm = client.post(f"/api/agent/runs/{memory_run_id}/confirm", json={"action": "confirm"})
    confirm.raise_for_status()

    runs = client.get("/api/agent/runs")
    runs.raise_for_status()
    statuses = {row["task_type"]: row["status"] for row in runs.json()}
    assert statuses["portfolio_analysis"] == "succeeded"
    assert statuses["market_text_analysis"] == "succeeded"
    assert statuses["review_decision"] == "succeeded"
    assert statuses["memory_candidate"] == "succeeded"
    assert statuses["market_url_analysis"] == "failed"

    export = client.get("/api/data/export")
    export.raise_for_status()
    assert export.json()["agent_checkpoints"]

    print("Agent E2E smoke test passed.")


if __name__ == "__main__":
    try:
        main()
    finally:
        tmpdir.cleanup()
