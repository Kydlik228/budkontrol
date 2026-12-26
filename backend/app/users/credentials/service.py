from __future__ import annotations

import re
import secrets
from typing import Any

from app.common.errors import AppError, ConflictError
from app.core.security import hash_password, verify_password
from app.users.credentials.repository import CredentialsRepository

LOGIN_PATTERN = re.compile(r"[a-z0-9][a-z0-9._@-]{2,63}")
MIN_PASSWORD_LENGTH = 10
MAX_PASSWORD_LENGTH = 128
# Без символів, які легко сплутати: 0/o, 1/l/i.
TEMPORARY_ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"


def clean_login(value: str) -> str:
    login = value.strip().lower()
    if not LOGIN_PATTERN.fullmatch(login):
        raise AppError("Логін: від 3 до 64 символів, латинські літери, цифри та . _ - @")
    return login


def generate_password() -> str:
    """Тимчасовий пароль, який зручно продиктувати: xxxx-xxxx-xxxx."""
    return "-".join("".join(secrets.choice(TEMPORARY_ALPHABET) for _ in range(4)) for _ in range(3))


class CredentialsService:
    """Логіни й паролі. У базі зберігається лише хеш пароля."""

    def __init__(self, repo: CredentialsRepository) -> None:
        self.repo = repo
        # Перевіряється замість справжнього хешу, коли логіна немає: час відповіді однаковий.
        self._dummy_hash = ""

    def verify(self, login: str, password: str) -> int | None:
        """ID працівника, якщо логін і пароль правильні."""
        found = self.repo.get_by_login(login.strip().lower())
        if not self._dummy_hash:
            self._dummy_hash = hash_password(secrets.token_hex(16))
        valid = verify_password(password, found["password_hash"] if found else self._dummy_hash)
        return found["uid"] if found and valid else None

    def check_current(self, uid: int, password: str) -> bool:
        found = self.repo.get(uid)
        return bool(found and verify_password(password, found["password_hash"]))

    def must_change(self, uid: int) -> bool:
        found = self.repo.get(uid)
        return bool(found and found["must_change"])

    def check_login_free(self, login: str, uid: int | None = None) -> str:
        login = clean_login(login)
        taken = self.repo.get_by_login(login)
        if taken and taken["uid"] != uid:
            raise ConflictError("Такий логін уже зайнятий.")
        return login

    def issue_temporary(self, uid: int, login: str) -> str:
        """Задає логін і новий тимчасовий пароль. Пароль повертається лише один раз."""
        login = self.check_login_free(login, uid)
        password = generate_password()
        self.repo.save(uid, login, hash_password(password), must_change=True)
        return password

    def create(self, uid: int, login: str, password: str) -> None:
        """Постійний пароль, який людина ввела сама."""
        login = self.check_login_free(login, uid)
        self._check_strength(login, password)
        self.repo.save(uid, login, hash_password(password), must_change=False)

    def set_password(self, uid: int, password: str) -> None:
        found = self._existing(uid)
        self._check_strength(found["login"], password)
        if verify_password(password, found["password_hash"]):
            raise AppError("Новий пароль має відрізнятися від попереднього.")
        self.repo.save(uid, found["login"], hash_password(password), must_change=False)

    def _existing(self, uid: int) -> dict[str, Any]:
        found = self.repo.get(uid)
        if not found:
            raise AppError("Адміністратор ще не видав вам логін.")
        return found

    @staticmethod
    def _check_strength(login: str, password: str) -> None:
        if not MIN_PASSWORD_LENGTH <= len(password) <= MAX_PASSWORD_LENGTH:
            raise AppError(f"Пароль має містити від {MIN_PASSWORD_LENGTH} до {MAX_PASSWORD_LENGTH} символів.")
        if login in password.lower() or len(set(password)) < 5:
            raise AppError("Пароль занадто простий.")
