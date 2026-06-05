from pydantic import AliasChoices, BaseModel, ConfigDict, Field


class AssetCreate(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    asset_name: str = Field(validation_alias=AliasChoices("asset_name", "name"))
    asset_type: str = "基金"
    current_value: float = 0
    cost_basis: float | None = Field(default=None, validation_alias=AliasChoices("cost_basis", "cost"))
    current_profit: float | None = Field(default=None, validation_alias=AliasChoices("current_profit", "profit"))
    strategy_tags: str = Field(default="长期核心", validation_alias=AliasChoices("strategy_tags", "strategy"))
    holding_reason: str = Field(default="", validation_alias=AliasChoices("holding_reason", "reason"))
    initial_change_type: str | None = None
    initial_change_amount: float | None = None
    initial_change_date: str | None = None


class AssetUpdate(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    asset_name: str | None = Field(default=None, validation_alias=AliasChoices("asset_name", "name"))
    asset_type: str | None = None
    current_value: float | None = None
    cost_basis: float | None = Field(default=None, validation_alias=AliasChoices("cost_basis", "cost"))
    current_profit: float | None = Field(default=None, validation_alias=AliasChoices("current_profit", "profit"))
    strategy_tags: str | None = Field(default=None, validation_alias=AliasChoices("strategy_tags", "strategy"))
    holding_reason: str | None = Field(default=None, validation_alias=AliasChoices("holding_reason", "reason"))


class AssetTransactionCreate(BaseModel):
    change_type: str = "加仓 / 买入"
    amount: float | None = None
    value_after: float | None = None
    cost_after: float | None = None
    profit_after: float | None = None
    change_date: str | None = None
    note: str = ""
    related_advice_id: int | None = None


class DecisionCreate(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    decision_type: str
    asset_id: int | None = None
    amount: float | None = None
    decision_time: str | None = Field(default=None, validation_alias=AliasChoices("decision_time", "decision_date"))
    decision_reason: str = Field(default="", validation_alias=AliasChoices("decision_reason", "reason"))


class ReviewCreate(BaseModel):
    decision_id: int
    conclusion: str
    result_profit: float | None = None
    is_profitable: str = ""
    strategy_consistency: str = ""
    emotional_trading: str = ""
    risk_reward_match: str = ""
    advice_effectiveness: str = ""
    advice_helpful: str = "有效"
    save_to_memory: bool = False


class MarketInput(BaseModel):
    content: str


class MarketUrlInput(BaseModel):
    url: str


class ReviewDecisionInput(BaseModel):
    decision_id: int


class MemoryCandidateInput(BaseModel):
    review_id: int | None = None
    decision_id: int | None = None
    source_text: str = ""


class AgentConfirmInput(BaseModel):
    action: str = "confirm"


class FollowUpInput(BaseModel):
    question: str
    context_type: str = "general"
    context_summary: str = ""
    history: list[dict[str, str]] = []


class StrategyTagCreate(BaseModel):
    tag_name: str
    tag_type: str = "策略"
    description: str = ""


class AssetTagUpdate(BaseModel):
    tag_ids: list[int] = []


class RiskSettingsUpdate(BaseModel):
    high_risk_education: bool = True
    detailed_risk_explanation: bool = True
    concentration_alert: bool = True
    market_risk_alert: bool = True


class OnboardingUpdate(BaseModel):
    completed: bool = True


class ProfileUpdate(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    risk_preference: str | None = Field(default=None, validation_alias=AliasChoices("risk_preference", "risk_profile"))
    investment_goal: str | None = None
    investment_horizon: str | None = Field(default=None, validation_alias=AliasChoices("investment_horizon", "investment_term"))
    experience_level: str | None = Field(default=None, validation_alias=AliasChoices("experience_level", "experience"))
    full_position_limit: float | None = None


class AIConfigUpdate(BaseModel):
    id: str | None = None
    name: str | None = None
    ai_provider: str | None = None
    provider: str | None = None
    api_key: str | None = None
    model: str | None = None
    base_url: str | None = None
    reasoning_effort: str | None = None


class AITestInput(BaseModel):
    ai_provider: str | None = None
    provider: str | None = None
    api_key: str | None = None
    model: str | None = None
    base_url: str | None = None
    reasoning_effort: str | None = None


class AIProviderConfigCreate(BaseModel):
    name: str
    provider: str = "deepseek"
    api_key: str = ""
    model: str = "deepseek-v4-pro"
    base_url: str = "https://api.deepseek.com"
    reasoning_effort: str = "high"


class AIProviderConfigUpdate(BaseModel):
    name: str | None = None
    provider: str | None = None
    api_key: str | None = None
    model: str | None = None
    base_url: str | None = None
    reasoning_effort: str | None = None
