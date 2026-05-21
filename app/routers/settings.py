from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.config import DEFAULT_AI_BASE_URL, DEFAULT_AI_MODEL, DEFAULT_AI_PROVIDER, DEFAULT_REASONING_EFFORT
from app.database import get_db
from app.schemas import AIConfigUpdate, ProfileUpdate
from app.services.settings import get_or_create_profile, get_setting, set_setting


router = APIRouter(prefix="/api")


@router.get("/settings")
def get_settings(db: Session = Depends(get_db)):
    profile = get_or_create_profile(db)
    return {
        "risk_preference": profile.risk_preference,
        "investment_goal": profile.investment_goal,
        "investment_horizon": profile.investment_horizon,
        "experience_level": profile.experience_level,
        "full_position_limit": profile.full_position_limit,
        "ai_provider": get_setting(db, "ai_provider", DEFAULT_AI_PROVIDER),
        "api_key": get_setting(db, "api_key", ""),
        "model": get_setting(db, "model", DEFAULT_AI_MODEL),
        "base_url": get_setting(db, "base_url", DEFAULT_AI_BASE_URL),
        "reasoning_effort": get_setting(db, "reasoning_effort", DEFAULT_REASONING_EFFORT),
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
    updates = {k: v for k, v in data.model_dump().items() if v is not None}
    for k, v in updates.items():
        set_setting(db, k, v)
    return {"message": "AI 配置已更新"}
