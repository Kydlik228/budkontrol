from __future__ import annotations

from typing import Any

from app.auth.attempts import CODE_LIMIT, PASSWORD_LIMIT, AttemptLimiter
from app.auth.schemas import LoginOut
from app.auth.service import AuthService
from app.common.errors import AppError, ForbiddenError, UnauthorizedError
from app.users.credentials.service import CredentialsService
from app.users.two_factor.service import TwoFactorService

WRONG_CODE = "Неправильний код."
WRONG_SETUP_CODE = (
    "Код не відповідає останньому ключу. Видаліть із Google Authenticator старі записи «БудКонтроль», "
    "додайте ключ з останньої відповіді й перевірте, що на телефоні ввімкнено автоматичний час."
)


class LoginService:
    """Вхід по кроках: логін і пароль → код → власний пароль → підключення коду → сесія.

    Зайві кроки пропускаються. Між кроками браузер тримає ticket: він не дає доступу до даних.
    """

    def __init__(self, auth: AuthService, credentials: CredentialsService, two_factor: TwoFactorService,
                 attempts: AttemptLimiter) -> None:
        self.auth = auth
        self.credentials = credentials
        self.two_factor = two_factor
        self.attempts = attempts

    # -- Кроки входу --------------------------------------------------------

    def login(self, login: str, password: str, device: str = "") -> LoginOut:
        key = "login:" + login.strip().lower()
        self.attempts.register(key, PASSWORD_LIMIT)
        uid = self.credentials.verify(login, password)
        if uid is None or not self.auth.get_profile(uid):
            raise UnauthorizedError("Неправильний логін або пароль.")
        self.attempts.clear(key)
        if self._needs_code(uid, device):
            return LoginOut(step="code", ticket=self.auth.create_token(uid, "code"))
        return self._after_code(uid)

    def login_telegram(self, uid: int, device: str = "") -> LoginOut:
        """Mini App: особу підтвердив Telegram, тому пароль не потрібен, а код потрібен."""
        if not self.auth.get_profile(uid):
            raise ForbiddenError("Запросіть доступ через /start у боті.")
        if self._needs_code(uid, device):
            return LoginOut(step="code", ticket=self.auth.create_token(uid, "mini_code"))
        return self._after_password(uid)

    def submit_code(self, ticket: str, code: str, remember: bool) -> LoginOut:
        kind = "code"
        uid = self.auth.get_token_uid(ticket, kind)
        if uid is None:
            kind = "mini_code"
            uid = self._require_ticket(ticket, kind)
        self._check_code(uid, code)
        self._use_ticket(ticket)
        result = self._after_code(uid) if kind == "code" else self._after_password(uid)
        if remember:
            result.device = self.auth.create_token(uid, "device")
        return result

    def submit_password(self, ticket: str, password: str) -> LoginOut:
        uid = self._require_ticket(ticket, "password")
        self.credentials.set_password(uid, password)
        self._use_ticket(ticket)
        return self._after_password(uid)

    def submit_setup(self, ticket: str, code: str, remember: bool) -> LoginOut:
        uid = self._require_ticket(ticket, "setup")
        recovery_codes = self._confirm_setup(uid, code)
        self._use_ticket(ticket)
        result = self._open_session(uid)
        result.recovery_codes = recovery_codes
        if remember:
            result.device = self.auth.create_token(uid, "device")
        return result

    def _after_code(self, uid: int) -> LoginOut:
        if self.credentials.must_change(uid):
            return LoginOut(step="password", ticket=self.auth.create_token(uid, "password"))
        return self._after_password(uid)

    def _after_password(self, uid: int) -> LoginOut:
        if self.two_factor.is_required(uid) and not self.two_factor.is_enabled(uid):
            return LoginOut(
                step="setup", ticket=self.auth.create_token(uid, "setup"),
                setup=self.two_factor.start_setup(uid, self._label(uid)),
            )
        return self._open_session(uid)

    def _open_session(self, uid: int) -> LoginOut:
        # Доступ могли відкликати між кроками.
        if not self.auth.get_profile(uid):
            raise UnauthorizedError("Доступ закрито.")
        return LoginOut(token=self.auth.create_token(uid, "session"))

    # -- Безпека у власному кабінеті ----------------------------------------

    def change_password(self, user: dict[str, Any], current: str, password: str) -> LoginOut:
        uid = user["tg_id"]
        key = f"password:{uid}"
        self.attempts.register(key, CODE_LIMIT)
        if not self.credentials.check_current(uid, current):
            raise AppError("Поточний пароль неправильний.")
        self.attempts.clear(key)
        self.credentials.set_password(uid, password)
        # Завершує сеанси на всіх пристроях, крім цього.
        self.auth.revoke_all(uid)
        return self._open_session(uid)

    def start_setup(self, user: dict[str, Any], code: str) -> LoginOut:
        """Підключає новий телефон. Якщо код уже ввімкнено, треба ввести чинний або резервний."""
        uid = user["tg_id"]
        if self.two_factor.is_enabled(uid):
            self._check_code(uid, code)
        return LoginOut(step="setup", setup=self.two_factor.start_setup(uid, self._label(uid)))

    def finish_setup(self, user: dict[str, Any], code: str) -> LoginOut:
        uid = user["tg_id"]
        recovery_codes = self._confirm_setup(uid, code)
        self.auth.revoke_all(uid)
        result = self._open_session(uid)
        result.recovery_codes = recovery_codes
        return result

    def disable(self, user: dict[str, Any], code: str) -> None:
        uid = user["tg_id"]
        if self.two_factor.is_required(uid):
            raise AppError("Для вашої ролі код обов’язковий.")
        self._check_code(uid, code)
        self.two_factor.reset(uid)

    # -- Допоміжне ----------------------------------------------------------

    def _needs_code(self, uid: int, device: str) -> bool:
        if not self.two_factor.is_enabled(uid):
            return False
        return not device or self.auth.get_token_uid(device, "device") != uid

    def _check_code(self, uid: int, code: str) -> None:
        key = f"code:{uid}"
        self.attempts.register(key, CODE_LIMIT)
        if not self.two_factor.verify(uid, code):
            raise AppError(WRONG_CODE)
        self.attempts.clear(key)

    def _confirm_setup(self, uid: int, code: str) -> list[str]:
        key = f"setup:{uid}"
        self.attempts.register(key, CODE_LIMIT)
        recovery_codes = self.two_factor.confirm_setup(uid, code)
        if recovery_codes is None:
            raise AppError(WRONG_SETUP_CODE)
        self.attempts.clear(key)
        return recovery_codes

    def _require_ticket(self, ticket: str, kind: str) -> int:
        uid = self.auth.get_token_uid(ticket, kind)
        if uid is None:
            raise UnauthorizedError("Час вийшов. Увійдіть ще раз.")
        return uid

    def _use_ticket(self, ticket: str) -> None:
        if not self.auth.delete_token(ticket):
            raise UnauthorizedError("Час вийшов. Увійдіть ще раз.")

    def _label(self, uid: int) -> str:
        found = self.credentials.repo.get(uid)
        return found["login"] if found else str(uid)
