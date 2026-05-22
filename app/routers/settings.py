from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import AIConfigUpdate, AIProviderConfigCreate, AIProviderConfigUpdate, ProfileUpdate
from app.services.ai_config import (
    activate_ai_config,
    delete_ai_config,
    get_active_ai_config,
    get_ai_configs,
    upsert_ai_config,
)
from app.services.settings import get_or_create_profile


router = APIRouter(prefix="/api")


@router.get("/settings")
def get_settings(db: Session = Depends(get_db)):
    profile = get_or_create_profile(db)
    configs = get_ai_configs(db)
    active = get_active_ai_config(db)
    return {
        "risk_preference": profile.risk_preference,
        "investment_goal": profile.investment_goal,
        "investment_horizon": profile.investment_horizon,
        "experience_level": profile.experience_level,
        "full_position_limit": profile.full_position_limit,
        "ai_provider": active["provider"],
        "api_key": active["api_key"],
        "model": active["model"],
        "base_url": active["base_url"],
        "reasoning_effort": active["reasoning_effort"],
        "active_ai_config_id": active["id"],
        "ai_configs": configs,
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
    return {"active_id": active["id"], "configs": get_ai_configs(db)}


@router.post("/settings/ai/providers")
def create_ai_provider_config(data: AIProviderConfigCreate, db: Session = Depends(get_db)):
    config = upsert_ai_config(db, data.model_dump())
    return {"message": "AI API 配置已创建", "config": config}


@router.put("/settings/ai/providers/{config_id}")
def update_ai_provider_config(config_id: str, data: AIProviderConfigUpdate, db: Session = Depends(get_db)):
    current = next((c for c in get_ai_configs(db) if c["id"] == config_id), None)
    if not current:
        raise HTTPException(404, "AI API 配置不存在")
    payload = {**current, **{k: v for k, v in data.model_dump().items() if v is not None}}
    config = upsert_ai_config(db, payload, config_id)
    if get_active_ai_config(db)["id"] == config_id:
        activate_ai_config(db, config_id)
    return {"message": "AI API 配置已更新", "config": config}


@router.post("/settings/ai/providers/{config_id}/activate")
def activate_ai_provider_config(config_id: str, db: Session = Depends(get_db)):
    config = activate_ai_config(db, config_id)
    return {"message": "AI API 配置已启用", "config": config}


@router.delete("/settings/ai/providers/{config_id}")
def remove_ai_provider_config(config_id: str, db: Session = Depends(get_db)):
    delete_ai_config(db, config_id)
    return {"message": "AI API 配置已删除"}
