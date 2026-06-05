import json
import uuid

from fastapi import HTTPException

from app.config import DEFAULT_AI_BASE_URL, DEFAULT_AI_MODEL, DEFAULT_AI_PROVIDER, DEFAULT_REASONING_EFFORT
from app.services.settings import get_setting, set_setting


AI_CONFIGS_KEY = "ai_api_configs"
ACTIVE_AI_CONFIG_KEY = "active_ai_config_id"
SUPPORTED_AI_PROVIDERS = {"deepseek", "openai", "custom", "claude"}
OPENAI_COMPATIBLE_PROVIDERS = {"deepseek", "openai", "custom"}
PROVIDER_DEFAULTS = {
    "deepseek": {
        "name": "DeepSeek 默认",
        "model": DEFAULT_AI_MODEL,
        "base_url": DEFAULT_AI_BASE_URL,
        "reasoning_effort": DEFAULT_REASONING_EFFORT,
    },
    "openai": {
        "name": "OpenAI",
        "model": "gpt-4o-mini",
        "base_url": "https://api.openai.com/v1",
        "reasoning_effort": "high",
    },
    "custom": {
        "name": "自定义 API",
        "model": DEFAULT_AI_MODEL,
        "base_url": DEFAULT_AI_BASE_URL,
        "reasoning_effort": DEFAULT_REASONING_EFFORT,
    },
    "claude": {
        "name": "Claude",
        "model": "claude-3-5-sonnet-latest",
        "base_url": "https://api.anthropic.com/v1",
        "reasoning_effort": "high",
    },
}


def provider_defaults(provider: str):
    return PROVIDER_DEFAULTS.get(provider, PROVIDER_DEFAULTS[DEFAULT_AI_PROVIDER])


def normalize_provider_config(data: dict) -> dict:
    provider = data.get("provider") or data.get("ai_provider") or DEFAULT_AI_PROVIDER
    if provider not in SUPPORTED_AI_PROVIDERS:
        raise HTTPException(400, "AI Provider 不支持")

    defaults = provider_defaults(provider)
    config_id = data.get("id") or f"api-{uuid.uuid4().hex[:10]}"
    name = (data.get("name") or defaults["name"]).strip()
    model = (data.get("model") or defaults["model"]).strip()
    base_url = (data.get("base_url") or defaults["base_url"]).strip()
    reasoning_effort = data.get("reasoning_effort") or defaults["reasoning_effort"]

    if not name:
        raise HTTPException(400, "请填写 API 名称")
    if not model:
        raise HTTPException(400, "请填写模型名称")
    if not base_url:
        raise HTTPException(400, "请填写 API 基础地址")

    return {
        "id": config_id,
        "name": name,
        "provider": provider,
        "api_key": data.get("api_key", ""),
        "model": model,
        "base_url": base_url,
        "reasoning_effort": reasoning_effort,
    }


def legacy_ai_config(db) -> dict:
    provider = get_setting(db, "ai_provider", DEFAULT_AI_PROVIDER)
    defaults = provider_defaults(provider)
    return normalize_provider_config(
        {
            "id": "deepseek-default",
            "name": defaults["name"],
            "provider": provider,
            "api_key": get_setting(db, "api_key", ""),
            "model": get_setting(db, "model", defaults["model"]),
            "base_url": get_setting(db, "base_url", defaults["base_url"]),
            "reasoning_effort": get_setting(db, "reasoning_effort", defaults["reasoning_effort"]),
        }
    )


def get_ai_configs(db) -> list[dict]:
    raw = get_setting(db, AI_CONFIGS_KEY, "")
    if raw:
        try:
            configs = json.loads(raw)
            return [normalize_provider_config(c) for c in configs]
        except (json.JSONDecodeError, TypeError):
            pass

    configs = [legacy_ai_config(db)]
    save_ai_configs(db, configs)
    set_setting(db, ACTIVE_AI_CONFIG_KEY, configs[0]["id"])
    sync_legacy_ai_settings(db, configs[0])
    return configs


def sanitize_ai_config(config: dict) -> dict:
    safe = dict(config)
    safe["api_key"] = ""
    safe["api_key_set"] = bool(config.get("api_key"))
    return safe


def sanitize_ai_configs(configs: list[dict]) -> list[dict]:
    return [sanitize_ai_config(config) for config in configs]


def save_ai_configs(db, configs: list[dict]):
    set_setting(db, AI_CONFIGS_KEY, json.dumps(configs, ensure_ascii=False))


def get_active_ai_config(db) -> dict:
    configs = get_ai_configs(db)
    active_id = get_setting(db, ACTIVE_AI_CONFIG_KEY, configs[0]["id"])
    for config in configs:
        if config["id"] == active_id:
            return config
    set_setting(db, ACTIVE_AI_CONFIG_KEY, configs[0]["id"])
    sync_legacy_ai_settings(db, configs[0])
    return configs[0]


def sync_legacy_ai_settings(db, config: dict):
    set_setting(db, "ai_provider", config["provider"])
    set_setting(db, "api_key", config["api_key"])
    set_setting(db, "model", config["model"])
    set_setting(db, "base_url", config["base_url"])
    set_setting(db, "reasoning_effort", config["reasoning_effort"])


def upsert_ai_config(db, data: dict, config_id: str | None = None) -> dict:
    configs = get_ai_configs(db)
    payload = dict(data)
    if config_id:
        payload["id"] = config_id
    normalized = normalize_provider_config(payload)

    replaced = False
    for idx, config in enumerate(configs):
        if config["id"] == normalized["id"]:
            configs[idx] = normalized
            replaced = True
            break
    if not replaced:
        configs.append(normalized)

    save_ai_configs(db, configs)
    if get_setting(db, ACTIVE_AI_CONFIG_KEY, "") in ("", normalized["id"]):
        set_setting(db, ACTIVE_AI_CONFIG_KEY, normalized["id"])
        sync_legacy_ai_settings(db, normalized)
    return normalized


def activate_ai_config(db, config_id: str) -> dict:
    configs = get_ai_configs(db)
    for config in configs:
        if config["id"] == config_id:
            set_setting(db, ACTIVE_AI_CONFIG_KEY, config_id)
            sync_legacy_ai_settings(db, config)
            return config
    raise HTTPException(404, "AI API 配置不存在")


def delete_ai_config(db, config_id: str):
    configs = get_ai_configs(db)
    if len(configs) <= 1:
        raise HTTPException(400, "至少保留一个 AI API 配置")

    next_configs = [c for c in configs if c["id"] != config_id]
    if len(next_configs) == len(configs):
        raise HTTPException(404, "AI API 配置不存在")

    save_ai_configs(db, next_configs)
    active_id = get_setting(db, ACTIVE_AI_CONFIG_KEY, "")
    if active_id == config_id:
        set_setting(db, ACTIVE_AI_CONFIG_KEY, next_configs[0]["id"])
        sync_legacy_ai_settings(db, next_configs[0])
