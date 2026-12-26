from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.users.two_factor.schemas import TwoFactorSetupOut

TICKET = (
    "Номерок із попередньої відповіді (поле ticket). Скопіюйте без лапок. "
    "Діє 10 хвилин, для кроку setup 15, і лише один раз"
)
DEVICE = (
    "Необов’язково. Ключ запам’ятованого пристрою з поля device, яке повертає вхід із remember=true. "
    "З ним код не питають. Немає ключа: приберіть поле"
)
REMEMBER = "true: запам’ятати пристрій на 30 днів, у відповіді буде device. false: питати код щоразу"
NEW_PASSWORD = "Новий пароль: від 10 символів, не схожий на логін і не такий, як попередній"


def _example(**values: Any) -> ConfigDict:
    """Приклад, який Swagger підставляє у форму."""
    return ConfigDict(json_schema_extra={"examples": [values]})


class LoginIn(BaseModel):
    model_config = _example(login="admin", password="ваш-пароль")

    login: str = Field(max_length=64, description="Логін, який видав адміністратор. Великі й малі літери однакові")
    password: str = Field(max_length=128, description="Ваш пароль, а під час першого входу тимчасовий")
    device: str = Field("", max_length=64, description=DEVICE)


class MiniAppLoginIn(BaseModel):
    model_config = _example(initData="рядок, який передає Telegram")

    initData: str = Field(description="Підписані дані Telegram (Telegram.WebApp.initData). Вручну їх не скласти")
    device: str = Field("", max_length=64, description=DEVICE)


class CodeIn(BaseModel):
    model_config = _example(ticket="вставте ticket із попередньої відповіді", code="123456", remember=False)

    ticket: str = Field(max_length=64, description=TICKET)
    code: str = Field(max_length=32, description="6 цифр, які Google Authenticator показує саме зараз")
    remember: bool = Field(False, description=REMEMBER)


class NewPasswordIn(BaseModel):
    model_config = _example(ticket="вставте ticket із попередньої відповіді", password="мій-новий-пароль")

    ticket: str = Field(max_length=64, description=TICKET)
    password: str = Field(max_length=128, description=NEW_PASSWORD)


class LoginOut(BaseModel):
    """Або token (вхід завершено), або step і ticket для наступного кроку."""
    token: str | None = Field(None, description="Вхід завершено. Вставте в Authorize → X-Web-Session. Діє 8 годин")
    step: Literal["code", "password", "setup"] | None = Field(
        None, description="Наступний крок: code → /login/code, password → /login/password, setup → /login/setup"
    )
    ticket: str | None = Field(None, description="Номерок для наступного кроку. Вставте його в поле ticket")
    setup: TwoFactorSetupOut | None = Field(None, description="Дані для підключення Google Authenticator")
    recovery_codes: list[str] | None = Field(
        None, description="8 резервних кодів на випадок втрати телефона. Показуються один раз, збережіть їх"
    )
    device: str | None = Field(None, description="Ключ пристрою. Передайте в /api/login, щоб 30 днів не вводити код")


class ChangePasswordIn(BaseModel):
    model_config = _example(current="теперішній-пароль", password="мій-новий-пароль")

    current: str = Field(max_length=128, description="Теперішній пароль")
    password: str = Field(max_length=128, description=NEW_PASSWORD)


class AccountCodeIn(BaseModel):
    model_config = _example(code="123456")

    code: str = Field("", max_length=32, description="6 цифр із Google Authenticator")


class StartTwoFactorIn(BaseModel):
    model_config = _example(code="")

    code: str = Field(
        "", max_length=32, description="Порожньо, якщо підключаєте вперше. Код зі старого телефона, якщо міняєте його"
    )


class AccountSecurityOut(BaseModel):
    login: str = Field(description="Ваш логін. Порожньо, якщо ви заходите лише через Telegram")
    two_factor: bool = Field(description="Чи ввімкнено Google Authenticator")
    two_factor_required: bool = Field(description="Чи він обов’язковий для вашої ролі. Якщо так, вимкнути не можна")


class OkOut(BaseModel):
    ok: bool = Field(True, description="Готово")
