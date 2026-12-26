from __future__ import annotations

import re
from typing import Any

from app.auth.permissions import ensure_can_change
from app.common.constants import BOTH_TEAMS, ENGINEER_BY_ROLE, ENGINEERS
from app.common.dates import now_utc_iso
from app.common.errors import ConflictError
from app.common.text import norm_uk
from app.core.database import Database
from app.meta.repository import MetaRepository
from app.projects.repository import ProjectRepository
from app.projects.schemas import ProjectOut

EDITOR_ROLES = ("administrator", "manager", "pto", "engineerS", "engineerO")
ASSIGN_ROLES = ("administrator", "manager", "pto")


class ProjectService:
    def __init__(self, db: Database, repo: ProjectRepository, meta_repo: MetaRepository) -> None:
        self.db = db
        self.repo = repo
        self.meta_repo = meta_repo

    def get_team(self, name: str) -> str:
        return self.meta_repo.get(f"project:{name}", BOTH_TEAMS)

    def is_allowed(self, name: str, user: dict[str, Any]) -> bool:
        return user.get("role") != "foreman" or self.get_team(name) in (BOTH_TEAMS, user.get("engineer"))

    def get_all(self) -> list[dict[str, Any]]:
        return [dict(project, engineer=self.get_team(project["name"])) for project in self.repo.get_all()]

    def get_allowed(self, user: dict[str, Any]) -> list[dict[str, Any]]:
        return [project for project in self.get_all() if self.is_allowed(project["name"], user)]

    def get_visible(self, user: dict[str, Any]) -> list[ProjectOut]:
        """Об'єкти для кабінету: інженер бачить лише свою команду."""
        team = ENGINEER_BY_ROLE.get(user.get("role") or "")
        return [
            ProjectOut(name=p["name"], addedBy=p["added_by"], date=p["created_at"], engineer=p["engineer"])
            for p in self.get_allowed(user)
            if not team or p["engineer"] in (team, BOTH_TEAMS)
        ]

    def add(self, name: str, added_by: str) -> dict[str, Any]:
        clean = re.sub(r"\s+", " ", (name or "").strip())
        if not clean or len(clean) > 160:
            raise ValueError("Вкажіть назву об’єкта (до 160 символів).")
        with self.db.lock:
            if any(norm_uk(project["name"]) == norm_uk(clean) for project in self.repo.get_all()):
                raise ValueError("Об’єкт з такою назвою вже існує.")
            return self.repo.add(clean, added_by, now_utc_iso())

    def save(self, user: dict[str, Any], data: dict[str, Any]) -> dict[str, Any]:
        """Створює об'єкт або (action=assign) змінює його команду."""
        ensure_can_change(user)
        if data.get("_uploads"):
            raise ValueError("Перевірте файли")
        role = user["role"]
        if role not in EDITOR_ROLES:
            raise ValueError("Немає доступу")
        team = ENGINEER_BY_ROLE.get(role, data.get("engineer"))
        if team not in (*ENGINEERS, BOTH_TEAMS):
            raise ValueError("Виберіть команду")
        name = " ".join(data["name"].split())
        with self.db.transaction():
            if data.get("action") == "assign":
                if role not in ASSIGN_ROLES or not self.repo.exists(name):
                    raise ValueError("Перевірте права і назву")
                if "previous" in data and data["previous"] != self.get_team(name):
                    raise ConflictError("Інший працівник уже змінив команду об’єкта. Перевірте оновлені дані.")
            else:
                self.add(name, user["full_name"])
            self.meta_repo.put(f"project:{name}", team)
        return {"ok": True}
