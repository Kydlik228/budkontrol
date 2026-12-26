from typing import Annotated

from fastapi import APIRouter, Path

from app.auth.schemas import OkOut
from app.core.deps import BrowserUser, CurrentUser, LiveServices
from app.core.http import bad_request_errors
from app.core.openapi import STAFF
from app.users.users.schemas import MeOut, StaffCreateIn, StaffLoginIn, StaffPasswordOut, UserOut

router = APIRouter(prefix="/api", tags=[STAFF])

StaffId = Annotated[int, Path(description="Номер працівника: поле id у списку staff з GET /api/office")]


@router.get("/me", summary="Хто я")
def get_me(user: CurrentUser) -> MeOut:
    """Нічого вводити не треба. Зручно перевірити, чи спрацював **Authorize** і яка роль зараз активна."""
    return MeOut(user=UserOut.from_user(user))


# Права адміністратора перевіряє UserService.
@router.post("/staff", summary="Додати працівника")
def create_staff(user: BrowserUser, body: StaffCreateIn, services: LiveServices) -> StaffPasswordOut:
    """
    **Хто:** адміністратор. Якщо відповідь «Недостатньо прав», впишіть в **Authorize**
    `X-Test-Role: administrator`.

    **Далі:** передайте працівнику `login` і `password` із відповіді. Він увійде через **POST /api/login**
    і одразу замінить пароль на власний.

    Адміністратора тут створити не можна: їх задає `BK_OFFICE_ADMINS` у `.env`.
    """
    with bad_request_errors():
        return services.users.create_staff(user, body)


@router.post("/staff/{uid}/login", summary="Видати логін або скинути пароль")
def issue_login(user: BrowserUser, uid: StaffId, body: StaffLoginIn, services: LiveServices) -> StaffPasswordOut:
    """
    **Хто:** адміністратор. Для працівника без логіна або того, хто забув пароль.

    1. `uid`: візьміть `id` працівника зі списку `staff` у **GET /api/office**.
    2. `login`: новий логін або теперішній, якщо треба лише новий пароль.

    **Далі:** передайте працівнику тимчасовий пароль. Його попередні сеанси вже завершено.
    """
    with bad_request_errors():
        return services.users.issue_login(user, uid, body.login)


@router.post("/staff/{uid}/two-factor/reset", summary="Скинути Google Authenticator працівника")
def reset_two_factor(user: BrowserUser, uid: StaffId, services: LiveServices) -> OkOut:
    """
    **Хто:** адміністратор. Коли працівник втратив телефон і резервні коди.

    Потрібен лише `uid`: `id` працівника зі списку `staff` у **GET /api/office**.

    **Далі:** працівник входить лише за паролем. Якщо для його ролі код обов’язковий, він одразу
    підключить новий телефон (`step: "setup"`).
    """
    with bad_request_errors():
        services.users.reset_two_factor(user, uid)
    return OkOut()
