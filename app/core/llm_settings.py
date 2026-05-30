from __future__ import annotations

import os

from app.core import settings_store
from app.core.config import (
    Settings,
    get_api_key_source,
    get_effective_api_key,
    get_settings,
)
from app.schemas.agent import (
    LLMConnectionTestResponse,
    LLMSettingsRequest,
    LLMSettingsResponse,
)

PROVIDERS = {"rule", "mock", "openai", "dashscope"}
REMOTE_PROVIDERS = {"openai", "dashscope"}


def get_llm_settings() -> LLMSettingsResponse:
    return _response_from_settings(get_settings())


def save_llm_settings(request: LLMSettingsRequest) -> LLMSettingsResponse:
    provider = _normalize_provider(request.provider)
    model = _normalize_model(request.model, provider)
    use_llm = bool(request.use_llm) and provider != "rule"
    api_key = _api_key_for_save(provider, request.api_key)

    payload: dict[str, object] = {
        "use_llm": use_llm,
        "provider": provider,
        "model": model,
    }
    if provider in REMOTE_PROVIDERS and api_key:
        payload["api_key"] = api_key

    settings_store.save_llm_settings(payload)
    return get_llm_settings()


def test_llm_settings(
    request: LLMSettingsRequest | None = None,
) -> LLMConnectionTestResponse:
    settings = _settings_from_request(request) if request is not None else get_settings()

    if settings.llm_provider == "rule" or not settings.use_llm:
        return LLMConnectionTestResponse(
            ok=True,
            provider="rule",
            model=settings.model,
            message="规则模式可用，不需要 LLM 连接。",
        )

    if settings.llm_provider == "mock" or settings.model == "mock":
        return LLMConnectionTestResponse(
            ok=True,
            provider="mock",
            model=settings.model,
            message="Mock LLM 可用，不需要 API Key。",
        )

    if not get_effective_api_key(settings):
        return LLMConnectionTestResponse(
            ok=False,
            provider=settings.llm_provider,  # type: ignore[arg-type]
            model=settings.model,
            message=f"{settings.llm_provider} 需要 API Key。",
        )

    try:
        from app.services import llm_client

        llm_client.test_connection(settings)
    except Exception as exc:
        return LLMConnectionTestResponse(
            ok=False,
            provider=settings.llm_provider,  # type: ignore[arg-type]
            model=settings.model,
            message=f"连接测试失败：{exc}",
        )

    return LLMConnectionTestResponse(
        ok=True,
        provider=settings.llm_provider,  # type: ignore[arg-type]
        model=settings.model,
        message="连接测试成功。",
    )


def _settings_from_request(request: LLMSettingsRequest) -> Settings:
    provider = _normalize_provider(request.provider)
    model = _normalize_model(request.model, provider)
    use_llm = bool(request.use_llm) and provider != "rule"
    api_key = _api_key_for_save(provider, request.api_key)

    return Settings(
        openai_api_key=os.getenv("OPENAI_API_KEY") or (api_key if provider == "openai" else None),
        dashscope_api_key=os.getenv("DASHSCOPE_API_KEY") or (api_key if provider == "dashscope" else None),
        use_llm=use_llm,
        model=model,
        llm_provider=provider,
        saved_api_key=api_key,
    )


def _response_from_settings(settings: Settings) -> LLMSettingsResponse:
    api_key = get_effective_api_key(settings)
    return LLMSettingsResponse(
        use_llm=settings.use_llm,
        provider=settings.llm_provider,  # type: ignore[arg-type]
        model=settings.model,
        api_key=_mask_api_key(api_key),
        has_api_key=bool(api_key),
        api_key_source=get_api_key_source(settings),  # type: ignore[arg-type]
    )


def _api_key_for_save(provider: str, incoming_api_key: str | None) -> str | None:
    if provider not in REMOTE_PROVIDERS:
        return None

    existing = settings_store.load_llm_settings() or {}
    existing_key = existing.get("api_key") if existing.get("provider") == provider else None
    if isinstance(existing_key, str):
        existing_key = existing_key.strip() or None
    else:
        existing_key = None

    if incoming_api_key is None:
        return existing_key

    cleaned = incoming_api_key.strip()
    if not cleaned or _looks_masked(cleaned):
        return existing_key
    return cleaned


def _mask_api_key(api_key: str | None) -> str | None:
    if not api_key:
        return None
    if len(api_key) <= 4:
        return "****"
    prefix = "sk-" if api_key.startswith("sk-") else api_key[:3]
    return f"{prefix}****{api_key[-4:]}"


def _looks_masked(api_key: str) -> bool:
    return "*" in api_key


def _normalize_provider(provider: str) -> str:
    normalized = provider.strip().lower()
    return normalized if normalized in PROVIDERS else "rule"


def _normalize_model(model: str, provider: str) -> str:
    normalized = model.strip()
    if normalized:
        return normalized
    if provider == "mock":
        return "mock"
    if provider == "dashscope":
        return "qwen-turbo"
    return "gpt-4.1-mini"
