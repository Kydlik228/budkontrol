from __future__ import annotations

import threading
import time
from typing import Any

from app.projects.repository import ProjectRepository
from app.requests.requests.repository import RequestRepository

PRESENCE_LIFETIME = 18
MAX_EDITORS = 2000
REQUEST_ROLES = ("administrator", "pto", "accountant", "foreman")
PROJECT_ROLES = ("administrator", "manager", "pto")

# Живе в пам'яті одного процесу вебсервера: (працівник, вкладка) -> (запис, ПІБ, строк).
_guard = threading.Lock()
_editors: dict[tuple[int, str], tuple[tuple, str, float]] = {}


class EditorService:
    """Показує, хто ще зараз редагує той самий запис."""

    def __init__(self, request_repo: RequestRepository, project_repo: ProjectRepository) -> None:
        self.request_repo = request_repo
        self.project_repo = project_repo

    def announce(self, user: dict[str, Any], data: dict[str, Any]) -> list[str]:
        kind, key, tab = data.get("kind"), data.get("id"), data.get("tab")
        if not isinstance(tab, str) or not 1 <= len(tab) <= 64:
            raise ValueError("Некоректна вкладка")
        self._check_access(user, kind, key)
        scope = (bool(user.get("tester")), kind, key)
        actor = (user["tg_id"], tab)
        now = time.monotonic()
        with _guard:
            for editor in [k for k, (_, _, expires) in _editors.items() if expires <= now]:
                del _editors[editor]
            if data.get("leave"):
                _editors.pop(actor, None)
            else:
                if actor not in _editors and len(_editors) >= MAX_EDITORS:
                    raise ValueError("Забагато активних вкладок")
                _editors[actor] = (scope, user["full_name"], now + PRESENCE_LIFETIME)
            return sorted({name for k, (target, name, _) in _editors.items() if k != actor and target == scope})

    def _check_access(self, user: dict[str, Any], kind: Any, key: Any) -> None:
        if kind == "request" and type(key) is int and 0 < key < 2**53:
            found = self.request_repo.get_owner_and_stage(key)
            if found and user["role"] in REQUEST_ROLES:
                if user["role"] != "foreman" or found[0] == user["tg_id"]:
                    return
        elif kind == "project" and isinstance(key, str) and 0 < len(key) <= 160:
            if user["role"] in PROJECT_ROLES and self.project_repo.exists(key):
                return
        raise ValueError("Запис недоступний")
