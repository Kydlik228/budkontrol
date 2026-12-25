from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header

from app.auth.schemas import OkOut, TokenOut
from app.common.errors import ForbiddenError, UnauthorizedError
from app.core.config import settings
from app.core.deps import BrowserUserDep, LiveServices
from app.core.http import JSONBody
from app.core.security import verify_telegram_init_data

router = APIRouter(prefix="/api", tags=["auth"])

MINI_APP_LOGIN_MAX_AGE = 300
LoginBody = Annotated[dict[str, Any], Depends(JSONBody(65535, "Невірні дані", size_error="Невірний розмір"))]


@router.post("/login")
def login(body: LoginBody, services: LiveServices) -> TokenOut:
    user = services.auth.use_code(str(body.get("code", "")))
    if not user:
        raise UnauthorizedError("Код недійсний або вже використаний.")
    return TokenOut(token=services.auth.create_token(user["tg_id"], "session"))


@router.post("/mini")
def login_mini_app(body: LoginBody, services: LiveServices) -> TokenOut:
    init_data = body.get("initData")
    profile = None
    if isinstance(init_data, str):
        profile = verify_telegram_init_data(init_data, settings.BOT_TOKEN, MINI_APP_LOGIN_MAX_AGE)
    if not isinstance(profile, dict) or type(profile.get("id")) is not int:
        raise UnauthorizedError("Відкрийте застосунок знову через меню Telegram.")
    if not services.auth.get_profile(profile["id"]):
        raise ForbiddenError("Запросіть доступ через /start у боті.")
    return TokenOut(token=services.auth.create_token(profile["id"], "session"))


@router.post("/logout", dependencies=[Depends(BrowserUserDep("Потрібно увійти.", 401))])
def logout(services: LiveServices, x_web_session: Annotated[str, Header()]) -> OkOut:
    services.auth.logout(x_web_session)
    return OkOut()
