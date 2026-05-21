import httpx
from fastapi import HTTPException

from app.config import DEFAULT_AI_BASE_URL, DEFAULT_AI_MODEL, DEFAULT_AI_PROVIDER, DEFAULT_REASONING_EFFORT
from app.models import Asset
from app.services.settings import get_or_create_profile, get_setting


def call_llm(system_prompt: str, user_prompt: str, db) -> str:
    """Call external AI API."""
    api_key = get_setting(db, "api_key", "")
    model = get_setting(db, "model", DEFAULT_AI_MODEL)
    base_url = get_setting(db, "base_url", DEFAULT_AI_BASE_URL)
    reasoning_effort = get_setting(db, "reasoning_effort", DEFAULT_REASONING_EFFORT)
    get_setting(db, "ai_provider", DEFAULT_AI_PROVIDER)

    if not api_key:
        raise HTTPException(400, "请先在「设置」中配置 AI API Key")

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.7,
        "max_tokens": 2000,
    }
    if reasoning_effort in ("high", "max"):
        payload["reasoning_effort"] = reasoning_effort

    try:
        resp = httpx.post(
            f"{base_url.rstrip('/')}/chat/completions",
            headers=headers,
            json=payload,
            timeout=60.0,
        )
        resp.raise_for_status()
        result = resp.json()
        return result["choices"][0]["message"]["content"]
    except httpx.TimeoutException:
        raise HTTPException(504, "AI API 请求超时，请检查网络或 API 地址")
    except httpx.HTTPStatusError as e:
        raise HTTPException(502, f"AI API 返回错误: {e.response.status_code} - {e.response.text[:200]}")
    except Exception as e:
        raise HTTPException(500, f"调用 AI API 失败: {str(e)[:200]}")


def get_asset_context(db) -> str:
    """Build a concise asset context string for AI prompts."""
    assets = db.query(Asset).all()
    profile = get_or_create_profile(db)

    if not assets:
        return "用户暂无已录入的资产数据。"

    total = sum(a.current_value or 0 for a in assets)
    by_type = {}
    details = []
    for a in assets:
        by_type.setdefault(a.asset_type, {"count": 0, "value": 0, "cost": 0})
        by_type[a.asset_type]["count"] += 1
        by_type[a.asset_type]["value"] += a.current_value or 0
        by_type[a.asset_type]["cost"] += a.cost_basis or 0
        profit = a.current_profit or ((a.current_value or 0) - (a.cost_basis or 0)) if a.cost_basis else 0
        details.append(
            f"- {a.asset_name}（{a.asset_type}）市值 ¥{a.current_value:.0f}，"
            f"成本 ¥{a.cost_basis:.0f}，收益 ¥{profit:+.0f}，策略: {a.strategy_tags}"
        )

    type_summary = "、".join(
        f"{t} {v['value']/total*100:.0f}%（{v['count']}笔）"
        for t, v in sorted(by_type.items(), key=lambda x: -x[1]["value"])
    )

    return (
        f"## 用户画像\n"
        f"- 风险偏好: {profile.risk_preference}\n"
        f"- 投资目标: {profile.investment_goal}\n"
        f"- 投资期限: {profile.investment_horizon}\n"
        f"- 经验水平: {profile.experience_level}\n"
        f"- 既定满仓上限: {f'¥{profile.full_position_limit:.0f}' if profile.full_position_limit else '未设置'}\n\n"
        f"## 资产概况\n"
        f"- 总资产: ¥{total:.0f}\n"
        f"- 配置: {type_summary}\n\n"
        f"## 持仓明细\n" + "\n".join(details)
    )
