from __future__ import annotations

from typing import Any

from app.auth.schemas import TokenOut
from app.common.errors import AppError, ForbiddenError, UnauthorizedError
from app.core.config import settings
from app.core.deps import get_browser_user, get_live_services
from app.core.http import HTTPRequest, JSONResponse, Response, Router
from app.core.security import verify_telegram_init_data

router = Router()

MINI_APP_LOGIN_MAX_AGE = 300


def _read_body(request: HTTPRequest) -> dict[str, Any]:
    try:
        return request.json_object(65535, "Невірний розмір", "Невірні дані")
    except ValueError as exc:
        raise AppError(str(exc)) from exc


def _create_session(uid: int) -> Response:
    token = get_live_services().auth.create_token(uid, "session")
    return JSONResponse(TokenOut(token=token).model_dump())


@router.post("/api/login")
def login(request: HTTPRequest) -> Response:
    user = get_live_services().auth.use_code(str(_read_body(request).get("code", "")))
    if not user:
        raise UnauthorizedError("Код недійсний або вже використаний.")
    return _create_session(user["tg_id"])


@router.post("/api/mini")
def login_mini_app(request: HTTPRequest) -> Response:
    init_data = _read_body(request).get("initData")
    profile = None
    if isinstance(init_data, str):
        profile = verify_telegram_init_data(init_data, settings.BOT_TOKEN, MINI_APP_LOGIN_MAX_AGE)
    if not isinstance(profile, dict) or type(profile.get("id")) is not int:
        raise UnauthorizedError("Відкрийте застосунок знову через меню Telegram.")
    if not get_live_services().auth.get_profile(profile["id"]):
        raise ForbiddenError("Запросіть доступ через /start у боті.")
    return _create_session(profile["id"])


@router.post("/api/logout")
def logout(request: HTTPRequest) -> Response:
    _read_body(request)
    get_browser_user(request, "Потрібно увійти.", 401)
    get_live_services().auth.logout(request.headers["X-Web-Session"])
    return JSONResponse({"ok": True})
