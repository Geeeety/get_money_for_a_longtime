DISCLAIMER = "AI 分析仅供参考，不构成任何投资建议。投资有风险，决策需谨慎。"

FORBIDDEN_TERMS = ("稳赚", "必涨", "无风险", "马上买入", "满仓")


def apply_investment_policy(result: dict) -> dict:
    checked = dict(result or {})
    risks = checked.get("risks") or ""
    advice = checked.get("advice") or ""
    analysis = checked.get("analysis") or ""
    inaction = checked.get("inaction_reason") or ""

    text = "\n".join([analysis, advice, risks, inaction])
    hits = [term for term in FORBIDDEN_TERMS if term in text]
    if hits:
        risks = (risks + "\n" if risks else "") + f"已过滤高确定性或高风险表达：{', '.join(hits)}。"

    if not risks.strip():
        risks = "当前数据有限，请重点关注资产集中度、市场波动和风险偏好是否匹配。"
    if not inaction.strip():
        inaction = "如果当前配置仍符合你的风险偏好和投资期限，暂时不行动并继续观察也是合理选择。"

    checked["risks"] = risks.strip()
    checked["inaction_reason"] = inaction.strip()
    checked["disclaimer"] = DISCLAIMER
    return checked


def apply_market_policy(result: dict) -> dict:
    checked = dict(result or {})
    if not (checked.get("risks") or "").strip():
        checked["risks"] = "市场信息可能存在来源、时效和解读偏差，请结合自身持仓和风险偏好谨慎判断。"
    analysis = checked.get("analysis") or ""
    if "不行动" not in analysis:
        checked["analysis"] = (
            analysis.strip()
            + "\n\n如果该信息尚未改变你的长期配置逻辑，暂时不行动并继续观察也是合理选择。"
        ).strip()
    checked["disclaimer"] = DISCLAIMER
    return checked


def apply_review_policy(result: dict) -> dict:
    checked = dict(result or {})
    if not (checked.get("draft_conclusion") or "").strip():
        checked["draft_conclusion"] = "当前证据不足，请补充实际收益、执行原因和持仓变化后再完成复盘。"
    if not (checked.get("strategy_consistency") or "").strip():
        checked["strategy_consistency"] = "待用户确认"
    if not (checked.get("risk_reward_match") or "").strip():
        checked["risk_reward_match"] = "待用户确认"
    if not (checked.get("advice_effectiveness") or "").strip():
        checked["advice_effectiveness"] = "待用户确认"
    if not (checked.get("memory_candidate") or "").strip():
        checked["memory_candidate"] = checked["draft_conclusion"]
    checked["disclaimer"] = DISCLAIMER
    checked["requires_user_review"] = True
    return checked


def apply_memory_policy(result: dict) -> dict:
    checked = dict(result or {})
    candidate = (checked.get("candidate") or "").strip()
    if not candidate:
        candidate = "尚未形成可写入的长期记忆，请补充明确的决策背景、结果和可复用经验。"
    checked["candidate"] = candidate
    checked["requires_confirmation"] = True
    checked["disclaimer"] = DISCLAIMER
    return checked
