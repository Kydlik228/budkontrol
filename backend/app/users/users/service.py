from __future__ import annotations

from typing import Any

from app.auth.permissions import is_office_admin, is_temporary_admin, office_admin_ids
from app.auth.repository import WebAccessRepository
from app.common.constants import ENGINEER_BY_ROLE, ENGINEERS, ROLE_LABELS
from app.core.config import settings
from app.core.database import Database
from app.meta.repository import MetaRepository
from app.notifications.service import NotificationService
from app.users.user_states.repository import UserStateRepository
from app.users.users.repository import UserRepository
from app.users.users.schemas import MemberOut, StaffOut
from app.users.users.utils import clean_staff_name

ASSIGNABLE_ROLES = ("foreman", "engineerS", "engineerO", "pto", "manager", "accountant", "blocked")


class UserService:
    def __init__(self, db: Database, repo: UserRepository, state_repo: UserStateRepository,
                 access_repo: WebAccessRepository, meta_repo: MetaRepository,
                 notifications: NotificationService) -> None:
        self.db = db
        self.repo = repo
        self.state_repo = state_repo
        self.access_repo = access_repo
        self.meta_repo = meta_repo
        self.notifications = notifications

    def get_members(self) -> list[MemberOut]:
        return [MemberOut(name=user["full_name"], engineer=user["engineer"]) for user in self.repo.get_all("foreman")]

    def get_staff(self, viewer_id: int | None = None) -> list[StaffOut]:
        staff = []
        for user in self.repo.get_all(only_active=False):
            uid = user["tg_id"]
            admin = is_office_admin(uid)
            protected = uid != viewer_id and (admin or uid in settings.ADMIN_IDS)
            staff.append(StaffOut(
                id=uid, name=user["full_name"], role=user["role"], engineer=user["engineer"],
                requested=user["requested_role"], admin=admin, locked=is_temporary_admin(uid) or protected,
            ))
        known = {str(person.id) for person in staff}
        for uid, name in office_admin_ids():
            if uid.isdigit() and uid not in known:
                staff.append(StaffOut(
                    id=int(uid), name=name, role="", engineer="", requested="",
                    admin=True, locked=int(uid) != viewer_id,
                ))
        return staff

    def change_staff(self, actor: dict[str, Any], data: dict[str, Any]) -> None:
        """Змінює роль, команду або ПІБ. newRole=keep змінює лише ПІБ."""
        uid = int(data["id"])
        role = data["newRole"]
        own = uid == actor["tg_id"] and is_office_admin(uid)
        self._check_permissions(actor, uid, role, own)
        if "newName" in data and not isinstance(data.get("oldName"), str):
            raise ValueError("Оновіть профіль працівника.")
        if role != "keep" and role not in ASSIGNABLE_ROLES:
            raise ValueError("Невідома роль")
        engineer = data.get("engineer") if role == "foreman" else ENGINEER_BY_ROLE.get(role, "")
        if role == "foreman" and engineer not in ENGINEERS:
            raise ValueError("Виберіть головного інженера")

        with self.db.transaction():
            old_role = data["oldRole"]
            current = self.repo.get(uid)
            if own and old_role == "" and not current:
                name = settings.OFFICE_ADMINS.get(str(uid)) or settings.OFFICE_ADMINS["primary"]
                current = self.repo.upsert(uid, "", name, "pending")
                old_role = "pending"
            if not current:
                raise ValueError("Профіль не знайдено.")
            values: dict[str, Any] = {
                "full_name": clean_staff_name(data["newName"]) if "newName" in data else current["full_name"]
            }
            if role != "keep":
                values.update(role=role, engineer=engineer, active=int(role != "blocked"), requested_role="")
            expected = {
                "role": old_role,
                "engineer": data["oldEngineer"],
                "full_name": data.get("oldName", current["full_name"]),
            }
            if not self.repo.update_if_unchanged(uid, values, expected):
                raise ValueError("Дані змінилися. Оновіть сторінку.")
            if role == "keep":
                return
            if own:
                self.meta_repo.put(f"admin_home:{uid}", False)
            else:
                self.access_repo.delete_for_user(uid)
            self.state_repo.clear(uid)
            self.notifications.enqueue(uid, role, "Ваш доступ оновлено · " + ROLE_LABELS[role])

    @staticmethod
    def _check_permissions(actor: dict[str, Any], uid: int, role: str, own: bool) -> None:
        if actor["role"] != "administrator" or not actor.get("office_admin") or actor.get("tester"):
            raise ValueError("Недостатньо прав")
        if str(actor["tg_id"]) == settings.TEMP_ADMIN_ID:
            if not is_temporary_admin(actor["tg_id"]) or uid == actor["tg_id"]:
                raise ValueError("Тимчасовий доступ не дозволяє змінювати власну роль.")
        protected = uid == actor["tg_id"] or uid in settings.ADMIN_IDS or is_office_admin(uid)
        if (own and role == "blocked") or (not own and protected):
            raise ValueError("Цей обліковий запис захищений")
