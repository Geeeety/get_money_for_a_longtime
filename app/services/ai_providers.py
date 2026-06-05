import httpx
from fastapi import HTTPException

from app.services.ai_config import OPENAI_COMPATIBLE_PROVIDERS


class OpenAICompatibleProvider:
    def __init__(self, config: dict):
        self.config = config

    def chat(self, system_prompt: str, user_prompt: str) -> str:
        api_key = self.config.get("api_key", "")
        if not api_key:
            raise HTTPException(400, "请先在「设置」中配置 AI API Key")

        payload = {
            "model": self.config["model"],
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.7,
            "max_tokens": 2000,
        }
        reasoning_effort = self.config.get("reasoning_effort")
        if reasoning_effort in ("high", "max"):
            payload["reasoning_effort"] = reasoning_effort

        try:
            resp = httpx.post(
                f"{self.config['base_url'].rstrip('/')}/chat/completions",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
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


def create_ai_provider(config: dict):
    provider = config.get("provider", "")
    if provider in OPENAI_COMPATIBLE_PROVIDERS:
        return OpenAICompatibleProvider(config)
    if provider == "claude":
        raise HTTPException(501, "Claude Provider 尚未接入，请使用 DeepSeek、OpenAI 或自定义兼容接口")
    raise HTTPException(400, "AI Provider 不支持")
