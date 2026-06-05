import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    AIAdvice,
    AgentCheckpoint,
    ApiCallLog,
    Asset,
    AssetSnapshot,
    AssetTag,
    AssetTransaction,
    InvestmentDecision,
    MarketAnalysis,
    MemoryItem,
    Review,
    Settings,
    StrategyTag,
)
from app.schemas import (
    AIConfigUpdate,
    AIProviderConfigCreate,
    AIProviderConfigUpdate,
    OnboardingUpdate,
    ProfileUpdate,
    RiskSettingsUpdate,
)
from app.services.ai_config import (
    activate_ai_config,
    delete_ai_config,
    get_active_ai_config,
    get_ai_configs,
    sanitize_ai_config,
    sanitize_ai_configs,
    upsert_ai_config,
)
from app.services.settings import get_or_create_profile, get_setting, set_setting


router = APIRouter(prefix="/api")


RISK_SETTING_DEFAULTS = {
    "high_risk_education": True,
    "detailed_risk_explanation": True,
    "concentration_alert": True,
    "market_risk_alert": True,
}


def _bool_setting(db: Session, key: str, default: bool = True) -> bool:
    return get_setting(db, key, "true" if default else "false") == "true"


def _risk_settings(db: Session) -> dict:
    return {key: _bool_setting(db, key, default) for key, default in RISK_SETTING_DEFAULTS.items()}


@router.get("/settings")
def get_settings(db: Session = Depends(get_db)):
    profile = get_or_create_profile(db)
    configs = get_ai_configs(db)
    active = get_active_ai_config(db)
    safe_active = sanitize_ai_config(active)
    return {
        "risk_preference": profile.risk_preference,
        "investment_goal": profile.investment_goal,
        "investment_horizon": profile.investment_horizon,
        "experience_level": profile.experience_level,
        "full_position_limit": profile.full_position_limit,
        "ai_provider": active["provider"],
        "api_key": "",
        "api_key_set": safe_active["api_key_set"],
        "model": active["model"],
        "base_url": active["base_url"],
        "reasoning_effort": active["reasoning_effort"],
        "active_ai_config_id": active["id"],
        "ai_configs": sanitize_ai_configs(configs),
        "risk_settings": _risk_settings(db),
        "onboarding_completed": _bool_setting(db, "onboarding_completed", False),
    }


@router.get("/user/profile")
def get_user_profile(db: Session = Depends(get_db)):
    profile = get_or_create_profile(db)
    return {
        "risk_preference": profile.risk_preference,
        "investment_goal": profile.investment_goal,
        "investment_horizon": profile.investment_horizon,
        "experience_level": profile.experience_level,
        "full_position_limit": profile.full_position_limit,
    }


@router.put("/user/profile")
def update_profile(data: ProfileUpdate, db: Session = Depends(get_db)):
    profile = get_or_create_profile(db)
    updates = data.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(profile, k, v)
    db.commit()
    return {"message": "用户画像已更新"}


@router.put("/settings/risk")
def update_risk_settings(data: RiskSettingsUpdate, db: Session = Depends(get_db)):
    for key, value in data.model_dump().items():
        set_setting(db, key, "true" if value else "false")
    return {"message": "风险提醒设置已更新", "risk_settings": _risk_settings(db)}


@router.put("/settings/onboarding")
def update_onboarding(data: OnboardingUpdate, db: Session = Depends(get_db)):
    set_setting(db, "onboarding_completed", "true" if data.completed else "false")
    return {"message": "新手引导状态已更新", "onboarding_completed": data.completed}


@router.put("/settings/ai")
def update_ai_config(data: AIConfigUpdate, db: Session = Depends(get_db)):
    active = get_active_ai_config(db)
    payload = {
        **active,
        **{k: v for k, v in data.model_dump().items() if v is not None and k != "ai_provider"},
    }
    if data.ai_provider:
        payload["provider"] = data.ai_provider
    updated = upsert_ai_config(db, payload, data.id or active["id"])
    activate_ai_config(db, updated["id"])
    return {"message": "AI 配置已更新"}


@router.get("/settings/ai/providers")
def list_ai_provider_configs(db: Session = Depends(get_db)):
    active = get_active_ai_config(db)
    return {"active_id": active["id"], "configs": sanitize_ai_configs(get_ai_configs(db))}


@router.post("/settings/ai/providers")
def create_ai_provider_config(data: AIProviderConfigCreate, db: Session = Depends(get_db)):
    config = upsert_ai_config(db, data.model_dump())
    return {"message": "AI API 配置已创建", "config": sanitize_ai_config(config)}


@router.put("/settings/ai/providers/{config_id}")
def update_ai_provider_config(config_id: str, data: AIProviderConfigUpdate, db: Session = Depends(get_db)):
    current = next((c for c in get_ai_configs(db) if c["id"] == config_id), None)
    if not current:
        raise HTTPException(404, "AI API 配置不存在")
    payload = {**current, **{k: v for k, v in data.model_dump().items() if v is not None}}
    config = upsert_ai_config(db, payload, config_id)
    if get_active_ai_config(db)["id"] == config_id:
        activate_ai_config(db, config_id)
    return {"message": "AI API 配置已更新", "config": sanitize_ai_config(config)}


@router.post("/settings/ai/providers/{config_id}/activate")
def activate_ai_provider_config(config_id: str, db: Session = Depends(get_db)):
    config = activate_ai_config(db, config_id)
    return {"message": "AI API 配置已启用", "config": sanitize_ai_config(config)}


@router.delete("/settings/ai/providers/{config_id}")
def remove_ai_provider_config(config_id: str, db: Session = Depends(get_db)):
    delete_ai_config(db, config_id)
    return {"message": "AI API 配置已删除"}


@router.get("/data/export")
def export_data(db: Session = Depends(get_db)):
    profile = get_or_create_profile(db)
    settings = [_serialize_settings(row) for row in db.query(Settings).order_by(Settings.id).all()]
    return {
        "version": 1,
        "export_type": "local_ai_investment_agent_backup",
        "note": "导出文件默认不包含 API Key。请妥善保存本地资产和复盘数据。",
        "user_profile": {
            "risk_preference": profile.risk_preference,
            "investment_goal": profile.investment_goal,
            "investment_horizon": profile.investment_horizon,
            "experience_level": profile.experience_level,
            "full_position_limit": profile.full_position_limit,
        },
        "risk_settings": _risk_settings(db),
        "settings": settings,
        "assets": [_columns(row) for row in db.query(Asset).order_by(Asset.id).all()],
        "asset_transactions": [_columns(row) for row in db.query(AssetTransaction).order_by(AssetTransaction.id).all()],
        "asset_snapshots": [_columns(row) for row in db.query(AssetSnapshot).order_by(AssetSnapshot.id).all()],
        "strategy_tags": [_columns(row) for row in db.query(StrategyTag).order_by(StrategyTag.id).all()],
        "asset_tags": [_columns(row) for row in db.query(AssetTag).order_by(AssetTag.id).all()],
        "ai_advices": [_columns(row) for row in db.query(AIAdvice).order_by(AIAdvice.id).all()],
        "market_analyses": [_columns(row) for row in db.query(MarketAnalysis).order_by(MarketAnalysis.id).all()],
        "investment_decisions": [_columns(row) for row in db.query(InvestmentDecision).order_by(InvestmentDecision.id).all()],
        "reviews": [_columns(row) for row in db.query(Review).order_by(Review.id).all()],
        "memory_items": [_columns(row) for row in db.query(MemoryItem).order_by(MemoryItem.id).all()],
        "agent_checkpoints": [_columns(row) for row in db.query(AgentCheckpoint).order_by(AgentCheckpoint.id).all()],
        "api_call_logs": [_columns(row) for row in db.query(ApiCallLog).order_by(ApiCallLog.id).all()],
    }


def _columns(row) -> dict:
    return {prop.key: getattr(row, prop.key) for prop in row.__mapper__.column_attrs}


def _serialize_settings(row: Settings) -> dict:
    data = _columns(row)
    if data["key"] == "api_key":
        data["value"] = ""
    if data["key"] == "ai_api_configs" and data["value"]:
        try:
            configs = json.loads(data["value"])
            for config in configs:
                config["api_key"] = ""
            data["value"] = json.dumps(configs, ensure_ascii=False)
        except json.JSONDecodeError:
            data["value"] = ""
    return data
