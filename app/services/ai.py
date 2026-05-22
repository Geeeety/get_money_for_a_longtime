from app.models import Asset
from app.services.ai_config import get_active_ai_config
from app.services.ai_providers import create_ai_provider
from app.services.settings import get_or_create_profile


def call_llm(system_prompt: str, user_prompt: str, db) -> str:
    """Call external AI API."""
    config = get_active_ai_config(db)
    provider = create_ai_provider(config)
    return provider.chat(system_prompt, user_prompt)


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
        cost_text = f"¥{a.cost_basis:.0f}" if a.cost_basis is not None else "未填写"
        details.append(
            f"- {a.asset_name}（{a.asset_type}）市值 ¥{a.current_value:.0f}，"
            f"成本 {cost_text}，收益 ¥{profit:+.0f}，策略: {a.strategy_tags}"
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
