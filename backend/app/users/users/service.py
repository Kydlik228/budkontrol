from __future__ import annotations

from typing import Any

from app.auth.permissions import is_office_admin, is_temporary_admin, office_admin_ids
from app.auth.repository import WebAccessRepository
from app.common.constants import ENGINEER_BY_ROLE, ENGINEERS, LOCAL_ID_START, ROLE_LABELS
from app.common.errors import AppError, ConflictError, NotFoundError
from app.core.config import settings
from app.core.database import Database
from app.meta.repository import MetaRepository
from app.notifications.service import NotificationService
from app.users.credentials.service import CredentialsService
from app.users.two_factor.service import TwoFactorService
from app.users.user_states.repository import UserStateRepository
from app.users.users.repository import UserRepository
from app.users.users.schemas import MemberOut, StaffCreateIn, StaffOut, StaffPasswordOut
from app.users.users.utils import clean_staff_name

ASSIGNABLE_ROLES = ("foreman", "engineerS", "engineerO", "pto", "manager", "accountant", "blocked")


class UserService:
    def __init__(self, db: Database, repo: UserRepository, state_repo: UserStateRepository,
                 access_repo: WebAccessRepository, meta_repo: MetaRepository,
                 notifications: NotificationService, credentials: CredentialsService,
                 two_factor: TwoFactorService) -> None:
        self.db = db
        self.repo = repo
        self.state_repo = state_repo
        self.access_repo = access_repo
        self.meta_repo = meta_repo
        self.notifications = notifications
        self.credentials = credentials
        self.two_factor = two_factor

    def get_members(self) -> list[MemberOut]:
        return [MemberOut(name=user["full_name"], engineer=user["engineer"]) for user in self.repo.get_all("foreman")]

    def get_staff(self, viewer_id: int | None = None) -> list[StaffOut]:
        staff = []
        logins = self.credentials.repo.get_logins()
        protected_by_code = self.two_factor.repo.get_enabled_ids()
        for user in self.repo.get_all(only_active=False):
            uid = user["tg_id"]
            admin = is_office_admin(uid)
            protected = uid != viewer_id and (admin or uid in settings.ADMIN_IDS)
            staff.append(StaffOut(
                id=uid, name=user["full_name"], role=user["role"], engineer=user["engineer"],
                requested=user["requested_role"], admin=admin, locked=is_temporary_admin(uid) or protected,
                login=logins.get(uid, ""), two_factor=uid in protected_by_code, telegram=uid < LOCAL_ID_START,
            ))
        known = {str(person.id) for person in staff}
        for uid, name in office_admin_ids():
            if uid.isdigit() and uid not in known:
                staff.append(StaffOut(
                    id=int(uid), name=name, role="", engineer="", requested="",
                    admin=True, locked=int(uid) != viewer_id,
                    login=logins.get(int(uid), ""), two_factor=int(uid) in protected_by_code,
                ))
        return staff

    # -- Для Telegram-бота --------------------------------------------------

    def is_active_admin(self, uid: int) -> bool:
        user = self.repo.get(uid)
        if is_temporary_admin(uid):
            return bool(user and user["active"] and user["role"] != "blocked")
        return is_office_admin(uid) and (not user or bool(user["active"] and user["role"] != "blocked"))

    def request_access(self, uid: int, name: str) -> bool:
        """Запит на доступ від нової людини. False, якщо профіль уже є."""
        if is_office_admin(uid) or uid in settings.ADMIN_IDS:
            return False
        return self.repo.add_pending(uid, clean_staff_name(name))

    def get_active_admin_ids(self) -> list[int]:
        return sorted({int(uid) for uid, _ in office_admin_ids() if uid.isdigit() and self.is_active_admin(int(uid))})

    def ensure_listed_manager(self, uid: int, username: str, name: str) -> None:
        """Людина з ADMIN_IDS стає керівником, щойно напише боту."""
        if uid not in settings.ADMIN_IDS or is_office_admin(uid):
            return
        user = self.repo.get(uid)
        if not user or user["role"] != "manager" or not user["active"]:
            self.repo.upsert(uid, username, user["full_name"] if user else name, "manager")

    def ensure_protected_admins(self) -> None:
        """Створює профілі адміністраторів ВТВ, яких ще немає в базі. Наявних не змінює."""
        protected = {settings.TEST_TG_ID, *settings.PROTECTED_PTO_ADMINS}
        for uid, name in office_admin_ids():
            if uid.isdigit() and uid in protected and not self.repo.get(int(uid)):
                role = "pending" if uid in settings.PROTECTED_PENDING_ADMINS else "pto"
                self.repo.upsert(int(uid), "", name, role)

    # -- Зміни на сторінці «Працівники» -------------------------------------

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
        engineer = self._check_engineer(role, data.get("engineer"))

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

    def create_staff(self, actor: dict[str, Any], data: StaffCreateIn) -> StaffPasswordOut:
        """Новий працівник з логіном. Telegram ID потрібен лише для сповіщень і Mini App."""
        self._check_permissions(actor, data.tg_id or 0, data.role, own=False)
        if data.role not in ASSIGNABLE_ROLES or data.role == "blocked":
            raise AppError("Оберіть роль.")
        engineer = self._check_engineer(data.role, data.engineer)
        name = clean_staff_name(data.name)
        login = self.credentials.check_login_free(data.login)
        with self.db.transaction():
            if data.tg_id is not None and self.repo.get(data.tg_id):
                raise ConflictError("Працівник із таким Telegram ID уже є в списку.")
            uid = data.tg_id or self.repo.next_local_id()
            self.repo.upsert(uid, "", name, data.role, engineer)
            password = self.credentials.issue_temporary(uid, login)
        return StaffPasswordOut(id=uid, login=login, password=password)

    def issue_login(self, actor: dict[str, Any], uid: int, login: str) -> StaffPasswordOut:
        """Задає логін і новий тимчасовий пароль. Попередні сеанси завершуються."""
        self._check_access_change(actor, uid)
        password = self.credentials.issue_temporary(uid, login)
        self.access_repo.delete_for_user(uid)
        return StaffPasswordOut(id=uid, login=login.strip().lower(), password=password)

    def reset_two_factor(self, actor: dict[str, Any], uid: int) -> None:
        """Працівник втратив телефон: під час наступного входу він підключить новий."""
        self._check_access_change(actor, uid)
        self.two_factor.reset(uid)
        self.access_repo.delete_for_user(uid)

    def _check_access_change(self, actor: dict[str, Any], uid: int) -> None:
        self._check_permissions(actor, uid, "keep", own=False)
        if not self.repo.get(uid):
            raise NotFoundError("Профіль не знайдено.")

    @staticmethod
    def _check_engineer(role: str, engineer: str | None) -> str:
        """Виконробу команду обирають, інженер належить до своєї."""
        if role != "foreman":
            return ENGINEER_BY_ROLE.get(role, "")
        if engineer not in ENGINEERS:
            raise ValueError("Виберіть головного інженера")
        return engineer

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
