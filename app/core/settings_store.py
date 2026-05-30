from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

_SETTINGS_FILE_PATH = Path(os.getenv("RD_AGENT_SETTINGS_FILE", "data/settings.json"))


def set_settings_file_path(path: str | Path) -> None:
    global _SETTINGS_FILE_PATH
    _SETTINGS_FILE_PATH = Path(path)


def get_settings_file_path() -> Path:
    return _SETTINGS_FILE_PATH


def load_llm_settings() -> dict[str, Any] | None:
    if not _SETTINGS_FILE_PATH.exists():
        return None

    raw_text = _SETTINGS_FILE_PATH.read_text(encoding="utf-8").strip()
    if not raw_text:
        return None

    raw_payload = json.loads(raw_text)
    if not isinstance(raw_payload, dict):
        return None

    llm_settings = raw_payload.get("llm", raw_payload)
    if not isinstance(llm_settings, dict):
        return None
    return llm_settings


def save_llm_settings(llm_settings: dict[str, Any]) -> None:
    _SETTINGS_FILE_PATH.parent.mkdir(parents=True, exist_ok=True)
    payload = {"llm": llm_settings}
    temp_path = _SETTINGS_FILE_PATH.with_suffix(f"{_SETTINGS_FILE_PATH.suffix}.tmp")
    temp_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    temp_path.replace(_SETTINGS_FILE_PATH)
