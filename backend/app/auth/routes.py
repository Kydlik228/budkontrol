from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header

from app.auth import docs
from app.auth.schemas import (
    AccountCodeIn,
    AccountSecurityOut,
    ChangePasswordIn,
    CodeIn,
    LoginIn,
    LoginOut,
    MiniAppLoginIn,
    NewPasswordIn,
    OkOut,
    StartTwoFactorIn,
)
from app.common.errors import UnauthorizedError
from app.core.config import settings
from app.core.deps import BrowserUserDep, LiveServices
from app.core.openapi import ACCOUNT, LOGIN
from app.core.security import verify_telegram_init_data

router = APIRouter(prefix="/api")

MINI_APP_LOGIN_MAX_AGE = 300
AccountUser = Annotated[dict[str, Any], Depends(BrowserUserDep("Потрібно увійти.", 401))]


# -- Вхід -------------------------------------------------------------------

@router.post(
    "/login", tags=[LOGIN], summary="Крок 1. Логін і пароль",
    response_model_exclude_none=True, responses=docs.LOGIN,
)
def login(body: LoginIn, services: LiveServices) -> LoginOut:
    """
    **Звідси починається вхід.** Впишіть `login` і `password`. Поле `device` можна не додавати.

    **Далі** дивіться на відповідь:
    - `token` → готово, вставте його в **Authorize**;
    - `step: "code"` → **POST /api/login/code**;
    - `step: "password"` → **POST /api/login/password**;
    - `step: "setup"` → **POST /api/login/setup**.

    Якщо є `step`, скопіюйте також `ticket`: він потрібен у наступному роуті.

    Після 10 невдалих спроб цей логін закрито на 15 хвилин.
    """
    return services.login.login(body.login, body.password, body.device)


@router.post(
    "/login/code", tags=[LOGIN], summary="Крок 2. Код із Google Authenticator (якщо step = code)",
    response_model_exclude_none=True, responses=docs.CODE,
)
def submit_code(body: CodeIn, services: LiveServices) -> LoginOut:
    """
    **Коли потрібен:** попередня відповідь містила `step: "code"`.

    1. `ticket`: скопіюйте з тієї відповіді.
    2. `code`: відкрийте Google Authenticator і впишіть 6 цифр. Немає телефона: впишіть резервний код.
    3. `remember`: `true`, щоб 30 днів не вводити код на цьому пристрої.

    **Далі:** `token` → **Authorize**, або знову `step` → відповідний роут із **новим** `ticket`.

    Помилились у коді? Введіть наступний, `ticket` той самий. Кожен код діє один раз.
    Після 5 невдалих спроб доведеться зачекати 15 хвилин.
    """
    return services.login.submit_code(body.ticket, body.code, body.remember)


@router.post(
    "/login/password", tags=[LOGIN], summary="Крок 3. Власний пароль замість тимчасового (якщо step = password)",
    response_model_exclude_none=True, responses=docs.PASSWORD,
)
def submit_password(body: NewPasswordIn, services: LiveServices) -> LoginOut:
    """
    **Коли потрібен:** ви увійшли з тимчасовим паролем і відповідь містила `step: "password"`.

    1. `ticket`: скопіюйте з тієї відповіді.
    2. `password`: придумайте свій пароль, від 10 символів. Старий вводити не треба.

    **Далі:** `token` → **Authorize**, або `step: "setup"` → **POST /api/login/setup**.

    Щоб змінити пароль пізніше, коли ви вже увійшли, є **POST /api/account/password**.
    """
    return services.login.submit_password(body.ticket, body.password)


@router.post(
    "/login/setup", tags=[LOGIN], summary="Крок 4. Підключити Google Authenticator (якщо step = setup)",
    response_model_exclude_none=True, responses=docs.SETUP,
)
def submit_setup(body: CodeIn, services: LiveServices) -> LoginOut:
    """
    **Коли потрібен:** відповідь містила `step: "setup"`. Так буває, коли для ролі код обов’язковий,
    а застосунок ще не підключено.

    1. Скопіюйте `setup.secret` із попередньої відповіді.
    2. У Google Authenticator натисніть **+** → **Ввести ключ налаштування**, вставте ключ, тип «За часом».
       QR-код у Swagger не видно, він показується лише на сайті.
    3. `ticket`: з тієї самої відповіді.
    4. `code`: 6 цифр, які тепер показує застосунок.

    **Далі:** `token` → **Authorize**. Збережіть `recovery_codes`, вдруге їх не покажуть.
    """
    return services.login.submit_setup(body.ticket, body.code, body.remember)


@router.post(
    "/mini", tags=[LOGIN], summary="Вхід із Telegram Mini App (не для Swagger)",
    response_model_exclude_none=True, responses=docs.MINI_APP,
)
def login_mini_app(body: MiniAppLoginIn, services: LiveServices) -> LoginOut:
    """
    Замінює крок 1, коли сайт відкрито всередині Telegram: особу підтверджує сам Telegram, тому пароля немає.

    `initData` підписує Telegram, і діє воно 5 хвилин. **У Swagger цей роут не перевірити**, для входу
    беріть **POST /api/login**.

    **Далі** так само: `token` або `step` і `ticket`.
    """
    profile = verify_telegram_init_data(body.initData, settings.BOT_TOKEN, MINI_APP_LOGIN_MAX_AGE)
    if not isinstance(profile, dict) or type(profile.get("id")) is not int:
        raise UnauthorizedError("Відкрийте застосунок знову через меню Telegram.")
    return services.login.login_telegram(profile["id"], body.device)


@router.post("/logout", tags=[LOGIN], summary="Вийти")
def logout(
    _user: AccountUser, services: LiveServices, x_web_session: Annotated[str, Header(include_in_schema=False)],
) -> OkOut:
    """
    Нічого вводити не треба: завершується сеанс, `token` якого стоїть в **Authorize**.

    **Далі:** цей `token` більше не діє. Щоб увійти знову, почніть із **POST /api/login**.
    """
    services.auth.delete_token(x_web_session)
    return OkOut()


# -- Безпека власного акаунта -----------------------------------------------

@router.get("/account/security", tags=[ACCOUNT], summary="Мій логін і стан захисту")
def get_security(user: AccountUser, services: LiveServices) -> AccountSecurityOut:
    """Нічого вводити не треба. Показує ваш логін і чи ввімкнено Google Authenticator."""
    credentials = services.credentials.repo.get(user["tg_id"])
    return AccountSecurityOut(
        login=credentials["login"] if credentials else "",
        two_factor=services.two_factor.is_enabled(user["tg_id"]),
        two_factor_required=services.two_factor.is_required(user["tg_id"]),
    )


@router.post(
    "/account/password", tags=[ACCOUNT], summary="Змінити мій пароль",
    response_model_exclude_none=True, responses=docs.CHANGED,
)
def change_password(user: AccountUser, body: ChangePasswordIn, services: LiveServices) -> LoginOut:
    """
    Впишіть теперішній пароль у `current`, а новий у `password`.

    **Далі:** старий `token` більше не діє. Вставте новий із відповіді в **Authorize**
    (спершу натисніть там **Logout**). На всіх інших пристроях доведеться увійти знову.
    """
    return services.login.change_password(user, body.current, body.password)


@router.post(
    "/account/two-factor/setup", tags=[ACCOUNT], summary="Google Authenticator, крок 1: отримати ключ",
    response_model_exclude_none=True, responses=docs.START_SETUP,
)
def start_two_factor(user: AccountUser, body: StartTwoFactorIn, services: LiveServices) -> LoginOut:
    """
    - **Підключаєте вперше:** лишіть `code` порожнім.
    - **Міняєте телефон:** у `code` впишіть код зі старого телефона або резервний код.

    **Далі:**
    1. Скопіюйте `setup.secret` із відповіді.
    2. У Google Authenticator натисніть **+** → **Ввести ключ налаштування**, вставте ключ, тип «За часом».
    3. Відкрийте **POST /api/account/two-factor/enable**. До цього кроку нічого не змінюється.

    ⚠️ Кожен виклик видає **новий** ключ, а попередній більше не підходить. Викликали ще раз: видаліть старий
    запис у застосунку й додайте новий ключ.
    """
    return services.login.start_setup(user, body.code)


@router.post(
    "/account/two-factor/enable", tags=[ACCOUNT], summary="Google Authenticator, крок 2: підтвердити й увімкнути",
    response_model_exclude_none=True, responses=docs.ENABLED,
)
def enable_two_factor(user: AccountUser, body: AccountCodeIn, services: LiveServices) -> LoginOut:
    """
    Спершу виконайте **two-factor/setup** і додайте ключ у застосунок. У `code` впишіть 6 цифр, які він показує.

    **Далі:** збережіть `recovery_codes` і вставте новий `token` в **Authorize**, старий більше не діє.
    Під час наступного входу з’явиться `step: "code"`.
    """
    return services.login.finish_setup(user, body.code)


@router.post("/account/two-factor/disable", tags=[ACCOUNT], summary="Вимкнути Google Authenticator")
def disable_two_factor(user: AccountUser, body: AccountCodeIn, services: LiveServices) -> OkOut:
    """
    У `code` впишіть чинний код із застосунку або резервний код.

    Якщо для вашої ролі код обов’язковий (`two_factor_required: true` в **GET /api/account/security**),
    вимкнути його не можна.
    """
    services.login.disable(user, body.code)
    return OkOut()
