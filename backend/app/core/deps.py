from __future__ import annotations

import threading
from typing import Any

from app.common.errors import AppError
from app.core.config import settings
from app.core.database import Database
from app.core.factories import Services, build_services
from app.core.http import HTTPRequest
from app.training.service import SHARED_NAME

_guard = threading.Lock()
_live: Services | None = None
_training: Services | None = None


def get_live_services() -> Services:
    """Сервіси робочої бази. З'єднання відкривається під час першого звернення."""
    global _live
    with _guard:
        if _live is None:
            _live = build_services(Database(settings.DB_PATH))
        return _live


def get_training_services() -> Services:
    """Сервіси спільного навчального реєстру."""
    global _training
    with _guard:
        if _training is None:
            services = build_services(Database(settings.DB_PATH.parent / SHARED_NAME, training=True))
            services.training.merge_personal_databases()
            _training = services
        return _training


def get_office_services(user: dict[str, Any]) -> Services:
    return get_training_services() if user.get("tester") else get_live_services()


def get_current_user(request: HTTPRequest) -> dict[str, Any]:
    return get_live_services().auth.authenticate(request.headers)


def get_browser_user(request: HTTPRequest, message: str = "Немає доступу", status: int = 403) -> dict[str, Any]:
    """Лише вхід через сесію сайту або Mini App."""
    try:
        user = get_current_user(request)
    except AppError as exc:
        raise AppError(message, status) from exc
    if user["source"] != "browser":
        raise AppError(message, status)
    return user
