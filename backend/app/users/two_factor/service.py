from __future__ import annotations

import secrets
import time

import pyotp
import segno

from app.auth.permissions import is_office_admin
from app.common.errors import AppError
from app.core.config import settings
from app.core.database import Database
from app.core.security import decrypt_secret, encrypt_secret, token_digest
from app.users.two_factor.repository import TwoFactorRepository
from app.users.two_factor.schemas import TwoFactorSetupOut
from app.users.users.repository import UserRepository

ISSUER = "БудКонтроль"
REQUIRED_ROLES = frozenset({"pto", "accountant"})
STEP_SECONDS = 30
RECOVERY_CODES = 8


def _find_step(secret: str, code: str, after: int) -> int | None:
    """Інтервал, якому відповідає код. Допускає розбіжність годинників у 30 секунд."""
    totp = pyotp.TOTP(secret)
    current = int(time.time()) // STEP_SECONDS
    for step in (current - 1, current, current + 1):
        if step > after and secrets.compare_digest(totp.generate_otp(step), code):
            return step
    return None


class TwoFactorService:
    """Другий крок входу: коди Google Authenticator (стандарт TOTP) та резервні коди."""

    def __init__(self, db: Database, repo: TwoFactorRepository, user_repo: UserRepository) -> None:
        self.db = db
        self.repo = repo
        self.user_repo = user_repo

    def is_required(self, uid: int) -> bool:
        if not settings.TWO_FACTOR_REQUIRED:
            return False
        user = self.user_repo.get(uid)
        return is_office_admin(uid) or bool(user and user["role"] in REQUIRED_ROLES)

    def is_enabled(self, uid: int) -> bool:
        found = self.repo.get(uid)
        return bool(found and found["secret"])

    def start_setup(self, uid: int, label: str) -> TwoFactorSetupOut:
        """Готує новий секрет. Попередній діє, доки новий не підтвердять кодом."""
        secret = pyotp.random_base32()
        self.repo.save_pending(uid, encrypt_secret(secret))
        uri = pyotp.TOTP(secret).provisioning_uri(name=label, issuer_name=ISSUER)
        return TwoFactorSetupOut(secret=secret, qr=segno.make(uri, micro=False).svg_inline(omitsize=True, light="#fff"))

    def confirm_setup(self, uid: int, code: str) -> list[str] | None:
        """Вмикає новий секрет і повертає резервні коди або None, якщо код неправильний."""
        with self.db.transaction():
            found = self.repo.get(uid)
            if not found or not found["pending_secret"]:
                raise AppError("Почніть налаштування ще раз.")
            step = _find_step(decrypt_secret(found["pending_secret"]), _clean(code), 0)
            if step is None:
                return None
            codes = ["-".join(secrets.token_hex(2) for _ in range(3)) for _ in range(RECOVERY_CODES)]
            self.repo.enable(uid, step, [token_digest(_clean(value)) for value in codes])
            return codes

    def verify(self, uid: int, code: str) -> bool:
        """Приймає код застосунку або резервний код. Кожен діє один раз."""
        code = _clean(code)
        with self.db.transaction():
            found = self.repo.get(uid)
            if not found or not found["secret"]:
                return False
            step = _find_step(decrypt_secret(found["secret"]), code, found["last_step"])
            if step is not None:
                self.repo.set_last_step(uid, step)
                return True
            digest = token_digest(code)
            if digest in found["recovery"]:
                self.repo.set_recovery(uid, [value for value in found["recovery"] if value != digest])
                return True
            return False

    def reset(self, uid: int) -> None:
        self.repo.delete(uid)


def _clean(code: str) -> str:
    # compare_digest приймає лише ASCII.
    return "".join(char for char in code.lower() if char.isascii() and char.isalnum())
