from __future__ import annotations

import secrets
import time
from collections.abc import Mapping
from typing import Any

from app.auth.permissions import is_office_admin, is_temporary_admin
from app.auth.repository import WebAccessRepository
from app.common.constants import BLOCKED_ROLES, ENGINEER_BY_ROLE, ENGINEERS, ROLE_LABELS, TEST_ROLES
from app.common.errors import ForbiddenError, UnauthorizedError
from app.core.config import settings
from app.core.database import Database
from app.core.security import token_digest, verify_telegram_init_data
from app.meta.repository import MetaRepository
from app.users.two_factor.service import TwoFactorService
from app.users.users.repository import UserRepository

# Скільки секунд діє кожен вид ключа. Усі, крім session і device, це кроки входу.
TOKEN_LIFETIMES = {
    "session": 28800,
    "device": 30 * 86400,
    "code": 600,
    "mini_code": 600,
    "password": 600,
    "setup": 900,
}


class AuthService:
    def __init__(self, db: Database, repo: WebAccessRepository, user_repo: UserRepository,
                 meta_repo: MetaRepository, two_factor: TwoFactorService) -> None:
        self.db = db
        self.repo = repo
        self.user_repo = user_repo
        self.meta_repo = meta_repo
        self.two_factor = two_factor

    # -- Ключі доступу ------------------------------------------------------

    def create_token(self, uid: int, kind: str) -> str:
        value = secrets.token_hex(32)
        now = time.time()
        expires: float = now + TOKEN_LIFETIMES[kind]
        if is_temporary_admin(uid):
            expires = min(expires, settings.TEMP_ADMIN_END)
        with self.db.lock:
            self.repo.delete_expired(now)
            self.repo.add(token_digest(value), uid, kind, expires)
        return value

    def get_token_uid(self, token: str, kind: str) -> int | None:
        return self.repo.get_uid(token_digest(token), kind, time.time())

    def delete_token(self, token: str) -> bool:
        return self.repo.delete(token_digest(token))

    def revoke_all(self, uid: int) -> None:
        """Завершує всі сеанси працівника та забуває його пристрої."""
        self.repo.delete_for_user(uid)

    def get_session_user(self, token: str) -> dict[str, Any] | None:
        uid = self.get_token_uid(token, "session")
        return self.get_profile(uid) if uid is not None else None

    # -- Профіль ------------------------------------------------------------

    def get_profile(self, tg_id: int) -> dict[str, Any] | None:
        """Профіль, якому дозволено вхід, або None."""
        user = self.user_repo.get(tg_id)
        uid = str(tg_id)
        waiting = bool(user and user["active"] and user["role"] == "pending")
        if user and waiting and is_temporary_admin(tg_id):
            return dict(user, training_only=True)
        listed = uid in settings.TRAINING_ACCOUNTS or uid in settings.OFFICE_ADMINS
        if listed and (not user or waiting):
            name = settings.OFFICE_ADMINS.get(uid) or settings.TRAINING_ACCOUNTS[uid]
            return dict(tg_id=tg_id, full_name=name, training_only=True)
        if user and user["active"] and user["role"] in ROLE_LABELS and user["role"] not in BLOCKED_ROLES:
            return user
        return None

    # -- Автентифікація запиту ----------------------------------------------

    def authenticate(self, headers: Mapping[str, str]) -> dict[str, Any]:
        token = headers.get("X-Web-Session")
        if token:
            return self._authenticate_browser(token, headers.get("X-Test-Role"))
        init_data = headers.get("X-Telegram-Init-Data")
        if init_data:
            return self._authenticate_telegram(init_data)
        raise UnauthorizedError("Unauthorized")

    def _authenticate_browser(self, token: str, requested: str | None) -> dict[str, Any]:
        user = self.get_session_user(token)
        uid = str(user["tg_id"]) if user else ""
        admin = bool(user and is_office_admin(uid))
        if user and (admin or uid == settings.TEST_TG_ID or uid in settings.TRAINING_ACCOUNTS):
            user = self._apply_requested_role(user, admin, requested)
        elif requested:
            raise ForbiddenError("Немає доступу")
        if not user:
            raise UnauthorizedError("Unauthorized")
        return dict(user, source="browser")

    def _apply_requested_role(self, user: dict[str, Any], admin: bool, requested: str | None) -> dict[str, Any]:
        """Адміністратори й тестувальники можуть відкрити інший кабінет."""
        user = dict(user, can_test=True, office_admin=admin, work_role=user.get("role"))
        if admin and not requested:
            if is_temporary_admin(user["tg_id"]) or self.meta_repo.get(f"admin_home:{user['tg_id']}", False):
                requested = "administrator"
        if not requested and user.get("training_only"):
            requested = "foreman"
        if not requested:
            return user
        if admin and requested == "administrator":
            return dict(user, role="administrator", role_label="Адміністратор", engineer="")
        if admin and requested == "officePto":
            return dict(user, role="pto", role_label="ВТВ", engineer="")
        if requested in TEST_ROLES:
            engineer = ENGINEER_BY_ROLE.get(requested, ENGINEERS[0])
            return dict(user, tester=True, role=requested, engineer=engineer)
        raise ForbiddenError("Немає доступу")

    def _authenticate_telegram(self, init_data: str) -> dict[str, Any]:
        profile = verify_telegram_init_data(init_data, settings.BOT_TOKEN, settings.INIT_DATA_MAX_AGE)
        if not profile:
            raise UnauthorizedError("Unauthorized")
        user = self.user_repo.get(int(profile["id"]))
        if not user or not user["active"] or user["role"] in BLOCKED_ROLES:
            raise ForbiddenError("Немає доступу")
        # Цей заголовок не проходить другого кроку входу, тож замість нього потрібна сесія.
        if self.two_factor.is_required(user["tg_id"]) or self.two_factor.is_enabled(user["tg_id"]):
            raise ForbiddenError("Увійдіть через сайт або Mini App.")
        return {
            "tg_id": user["tg_id"],
            "full_name": user["full_name"],
            "role": user["role"],
            "role_label": ROLE_LABELS.get(user["role"], user["role"]),
            "engineer": user["engineer"],
            "source": "telegram",
        }
