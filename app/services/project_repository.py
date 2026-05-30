from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Iterable

from app.schemas.agent import ProjectDetailResponse

_PROJECTS_FILE_PATH = Path(os.getenv("RD_AGENT_PROJECTS_FILE", "data/projects.json"))


def set_projects_file_path(path: str | Path) -> None:
    global _PROJECTS_FILE_PATH
    _PROJECTS_FILE_PATH = Path(path)
    ensure_projects_file()


def get_projects_file_path() -> Path:
    return _PROJECTS_FILE_PATH


def ensure_projects_file() -> Path:
    _PROJECTS_FILE_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not _PROJECTS_FILE_PATH.exists():
        _PROJECTS_FILE_PATH.write_text(
            json.dumps({"projects": []}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    return _PROJECTS_FILE_PATH


def load_projects() -> list[ProjectDetailResponse]:
    path = ensure_projects_file()
    raw_text = path.read_text(encoding="utf-8").strip()
    if not raw_text:
        save_projects([])
        return []

    raw_payload = json.loads(raw_text)
    raw_projects = _extract_projects(raw_payload)
    return [ProjectDetailResponse.model_validate(project) for project in raw_projects]


def save_projects(projects: Iterable[ProjectDetailResponse]) -> None:
    path = ensure_projects_file()
    payload = {
        "projects": [
            project.model_dump(mode="json")
            for project in sorted(projects, key=lambda item: item.project_id)
        ]
    }
    temp_path = path.with_suffix(f"{path.suffix}.tmp")
    temp_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    temp_path.replace(path)


def _extract_projects(raw_payload: object) -> list[object]:
    if isinstance(raw_payload, list):
        return raw_payload
    if isinstance(raw_payload, dict):
        projects = raw_payload.get("projects", [])
        if isinstance(projects, list):
            return projects
    return []
