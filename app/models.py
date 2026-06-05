import datetime

import sqlalchemy as sa

from app.database import Base


class UserProfile(Base):
    __tablename__ = "user_profile"
    id = sa.Column(sa.Integer, primary_key=True)
    risk_preference = sa.Column("risk_profile", sa.String, default="稳健")
    investment_goal = sa.Column(sa.String, default="稳健增长")
    investment_horizon = sa.Column("investment_term", sa.String, default="中期 (1-3年)")
    experience_level = sa.Column("experience", sa.String, default="有一定经验")
    full_position_limit = sa.Column(sa.Float, nullable=True)


class Asset(Base):
    __tablename__ = "assets"
    id = sa.Column(sa.Integer, primary_key=True)
    asset_name = sa.Column("name", sa.String, nullable=False)
    asset_type = sa.Column(sa.String, nullable=False)
    current_value = sa.Column(sa.Float, default=0)
    cost_basis = sa.Column("cost", sa.Float, nullable=True)
    current_profit = sa.Column("profit", sa.Float, nullable=True)
    strategy_tags = sa.Column("strategy", sa.String, default="长期核心")
    holding_reason = sa.Column("reason", sa.String, default="")
    created_at = sa.Column(sa.String, default=lambda: datetime.date.today().isoformat())
    updated_at = sa.Column(sa.String, default=lambda: datetime.datetime.now().isoformat())


class AssetTransaction(Base):
    """资产档案下的变动记录。资产是主档案，变动是该档案的历史明细。"""

    __tablename__ = "asset_transactions"
    id = sa.Column(sa.Integer, primary_key=True)
    asset_id = sa.Column(sa.Integer, nullable=False)
    change_type = sa.Column(sa.String, nullable=False)
    amount = sa.Column(sa.Float, nullable=True)
    value_before = sa.Column(sa.Float, default=0)
    value_after = sa.Column(sa.Float, default=0)
    cost_before = sa.Column(sa.Float, nullable=True)
    cost_after = sa.Column(sa.Float, nullable=True)
    profit_before = sa.Column(sa.Float, nullable=True)
    profit_after = sa.Column(sa.Float, nullable=True)
    note = sa.Column(sa.Text, default="")
    change_date = sa.Column(sa.String, default=lambda: datetime.date.today().isoformat())
    created_at = sa.Column(sa.String, default=lambda: datetime.datetime.now().isoformat())


class AssetSnapshot(Base):
    """资产快照 - AI 分析或用户决策时的资产状态，支撑投资 trace 与复盘。"""

    __tablename__ = "asset_snapshots"
    id = sa.Column(sa.Integer, primary_key=True)
    snapshot_group_id = sa.Column(sa.String, default="")
    asset_id = sa.Column(sa.Integer, nullable=False)
    asset_name = sa.Column(sa.String, default="")
    asset_type = sa.Column(sa.String, default="")
    current_value = sa.Column(sa.Float, default=0)
    cost_basis = sa.Column("cost", sa.Float, nullable=True)
    current_profit = sa.Column("profit", sa.Float, nullable=True)
    strategy_tags = sa.Column("strategy", sa.String, default="")
    source = sa.Column(sa.String, default="manual")
    snapshot_time = sa.Column(sa.String, default=lambda: datetime.datetime.now().isoformat())


class StrategyTag(Base):
    __tablename__ = "strategy_tags"
    id = sa.Column(sa.Integer, primary_key=True)
    tag_name = sa.Column(sa.String, unique=True, nullable=False)
    tag_type = sa.Column(sa.String, default="策略")
    description = sa.Column(sa.Text, default="")
    created_at = sa.Column(sa.String, default=lambda: datetime.datetime.now().isoformat())


class AssetTag(Base):
    __tablename__ = "asset_tags"
    id = sa.Column(sa.Integer, primary_key=True)
    asset_id = sa.Column(sa.Integer, nullable=False)
    tag_id = sa.Column(sa.Integer, nullable=False)


class AIAdvice(Base):
    __tablename__ = "ai_advices"
    id = sa.Column(sa.Integer, primary_key=True)
    related_snapshot_id = sa.Column(sa.Integer, nullable=True)
    snapshot_group_id = sa.Column(sa.String, default="")
    summary = sa.Column(sa.Text, default="")
    analysis = sa.Column(sa.Text, default="")
    advice = sa.Column(sa.Text, default="")
    risks = sa.Column(sa.Text, default="")
    inaction_reason = sa.Column(sa.Text, default="")
    suggested_action = sa.Column(sa.String, default="")
    risk_level = sa.Column(sa.String, default="")
    prompt_version = sa.Column(sa.String, default="")
    data_completeness = sa.Column(sa.String, default="中等")
    disclaimer = sa.Column(sa.Text, default="AI 分析仅供参考，不构成任何投资建议。投资有风险，决策需谨慎。")
    created_at = sa.Column(sa.String, default=lambda: datetime.datetime.now().isoformat())


class MarketAnalysis(Base):
    __tablename__ = "market_analyses"
    id = sa.Column(sa.Integer, primary_key=True)
    content = sa.Column(sa.Text, default="")
    analysis = sa.Column(sa.Text, default="")
    risks = sa.Column(sa.Text, default="")
    created_at = sa.Column(sa.String, default=lambda: datetime.datetime.now().isoformat())


class InvestmentDecision(Base):
    __tablename__ = "investment_decisions"
    id = sa.Column(sa.Integer, primary_key=True)
    decision_type = sa.Column(sa.String, nullable=False)
    asset_id = sa.Column(sa.Integer, nullable=True)
    asset_name = sa.Column(sa.String, default="")
    amount = sa.Column(sa.Float, nullable=True)
    decision_time = sa.Column("decision_date", sa.String, default=lambda: datetime.date.today().isoformat())
    decision_reason = sa.Column("reason", sa.Text, default="")
    related_advice_id = sa.Column(sa.Integer, nullable=True)
    snapshot_id = sa.Column(sa.Integer, nullable=True)
    reviewed = sa.Column(sa.Integer, default=0)
    created_at = sa.Column(sa.String, default=lambda: datetime.datetime.now().isoformat())


class Review(Base):
    __tablename__ = "reviews"
    id = sa.Column(sa.Integer, primary_key=True)
    decision_id = sa.Column(sa.Integer, nullable=False)
    result_profit = sa.Column(sa.Float, nullable=True)
    is_profitable = sa.Column(sa.String, default="")
    strategy_consistency = sa.Column(sa.String, default="")
    emotional_trading = sa.Column(sa.String, default="")
    risk_reward_match = sa.Column(sa.String, default="")
    conclusion = sa.Column(sa.Text, default="")
    advice_effectiveness = sa.Column(sa.String, default="")
    advice_helpful = sa.Column(sa.String, default="有效")
    created_at = sa.Column(sa.String, default=lambda: datetime.datetime.now().isoformat())


class MemoryItem(Base):
    __tablename__ = "memory_items"
    id = sa.Column(sa.Integer, primary_key=True)
    memory_type = sa.Column(sa.String, default="投资经验")
    content = sa.Column(sa.Text, default="")
    source_review_id = sa.Column(sa.Integer, nullable=True)
    user_confirmed = sa.Column(sa.Integer, default=1)
    created_at = sa.Column(sa.String, default=lambda: datetime.datetime.now().isoformat())


class Settings(Base):
    __tablename__ = "settings"
    id = sa.Column(sa.Integer, primary_key=True)
    key = sa.Column(sa.String, unique=True, nullable=False)
    value = sa.Column(sa.Text, default="")


class ApiCallLog(Base):
    __tablename__ = "api_call_logs"
    id = sa.Column(sa.Integer, primary_key=True)
    provider = sa.Column(sa.String, default="")
    model_name = sa.Column(sa.String, default="")
    call_type = sa.Column(sa.String, default="")
    input_summary = sa.Column(sa.Text, default="")
    output_summary = sa.Column(sa.Text, default="")
    status = sa.Column(sa.String, default="")
    error_message = sa.Column(sa.Text, default="")
    created_at = sa.Column(sa.String, default=lambda: datetime.datetime.now().isoformat())


class AgentRun(Base):
    __tablename__ = "agent_runs"
    id = sa.Column(sa.Integer, primary_key=True)
    task_type = sa.Column(sa.String, nullable=False)
    status = sa.Column(sa.String, default="queued")
    input_summary = sa.Column(sa.Text, default="")
    output_summary = sa.Column(sa.Text, default="")
    error_message = sa.Column(sa.Text, default="")
    created_at = sa.Column(sa.String, default=lambda: datetime.datetime.now().isoformat())
    updated_at = sa.Column(sa.String, default=lambda: datetime.datetime.now().isoformat())


class AgentStep(Base):
    __tablename__ = "agent_steps"
    id = sa.Column(sa.Integer, primary_key=True)
    run_id = sa.Column(sa.Integer, nullable=False)
    step_order = sa.Column(sa.Integer, default=0)
    tool_name = sa.Column(sa.String, default="")
    tool_type = sa.Column(sa.String, default="")
    permission = sa.Column(sa.String, default="")
    input_summary = sa.Column(sa.Text, default="")
    output_summary = sa.Column(sa.Text, default="")
    status = sa.Column(sa.String, default="succeeded")
    error_message = sa.Column(sa.Text, default="")
    created_at = sa.Column(sa.String, default=lambda: datetime.datetime.now().isoformat())


class AgentArtifact(Base):
    __tablename__ = "agent_artifacts"
    id = sa.Column(sa.Integer, primary_key=True)
    run_id = sa.Column(sa.Integer, nullable=False)
    artifact_type = sa.Column(sa.String, default="")
    related_entity_type = sa.Column(sa.String, default="")
    related_entity_id = sa.Column(sa.Integer, nullable=True)
    content_summary = sa.Column(sa.Text, default="")
    created_at = sa.Column(sa.String, default=lambda: datetime.datetime.now().isoformat())


class AgentCheckpoint(Base):
    __tablename__ = "agent_checkpoints"
    id = sa.Column(sa.Integer, primary_key=True)
    run_id = sa.Column(sa.Integer, nullable=False)
    checkpoint_name = sa.Column(sa.String, default="")
    state_json = sa.Column(sa.Text, default="{}")
    created_at = sa.Column(sa.String, default=lambda: datetime.datetime.now().isoformat())
