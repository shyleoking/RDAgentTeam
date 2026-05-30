from __future__ import annotations

import os
from dataclasses import dataclass

from app.core import settings_store


def _env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "y", "on"}


@dataclass(frozen=True)
class Settings:
    openai_api_key: str | None
    dashscope_api_key: str | None
    use_llm: bool
    model: str
    llm_provider: str
    saved_api_key: str | None = None


def get_settings() -> Settings:
    saved_settings = settings_store.load_llm_settings()

    if saved_settings is None:
        use_llm = _env_bool("RD_AGENT_USE_LLM", default=False)
        model = os.getenv("RD_AGENT_MODEL", "gpt-4.1-mini").strip() or "gpt-4.1-mini"
        provider = os.getenv("RD_AGENT_LLM_PROVIDER", "openai").strip().lower() or "openai"
        saved_api_key = None
    else:
        provider = str(saved_settings.get("provider") or "rule").strip().lower()
        model = str(saved_settings.get("model") or _default_model(provider)).strip()
        use_llm = bool(saved_settings.get("use_llm", False))
        saved_api_key = _clean_api_key(saved_settings.get("api_key"))

    provider = _normalize_provider(provider)
    if provider == "rule":
        use_llm = False
    if not model:
        model = _default_model(provider)

    return Settings(
        openai_api_key=os.getenv("OPENAI_API_KEY") or (saved_api_key if provider == "openai" else None),
        dashscope_api_key=os.getenv("DASHSCOPE_API_KEY") or (saved_api_key if provider == "dashscope" else None),
        use_llm=use_llm,
        model=model,
        llm_provider=provider,
        saved_api_key=saved_api_key,
    )


def get_effective_api_key(settings: Settings) -> str | None:
    if settings.llm_provider == "openai":
        return settings.openai_api_key
    if settings.llm_provider == "dashscope":
        return settings.dashscope_api_key
    return None


def get_api_key_source(settings: Settings) -> str:
    if settings.llm_provider == "openai" and os.getenv("OPENAI_API_KEY"):
        return "env"
    if settings.llm_provider == "dashscope" and os.getenv("DASHSCOPE_API_KEY"):
        return "env"
    if get_effective_api_key(settings):
        return "saved"
    return "none"


def _clean_api_key(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    stripped = value.strip()
    return stripped or None


def _default_model(provider: str) -> str:
    if provider == "mock":
        return "mock"
    if provider == "dashscope":
        return "qwen-turbo"
    return "gpt-4.1-mini"


def _normalize_provider(provider: str) -> str:
    if provider in {"rule", "mock", "openai", "dashscope"}:
        return provider
    return "openai"
