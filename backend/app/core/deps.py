from __future__ import annotations

import threading
from typing import Annotated, Any

from fastapi import Depends, Request, Security
from fastapi.security import APIKeyHeader

from app.common.errors import AppError
from app.core.config import settings
from app.core.database import Database
from app.core.factories import Services, build_services
from app.training.service import SHARED_NAME

# Лише для кнопки Authorize у /docs: самі заголовки перевіряє AuthService.
_session_header = APIKeyHeader(
    name="X-Web-Session", scheme_name="1-Session", auto_error=False,
    description="Вставте `token` із відповіді на вхід, без лапок. `ticket` сюди не підходить.",
)
_role_header = APIKeyHeader(
    name="X-Test-Role", scheme_name="2-Role", auto_error=False,
    description=(
        "Необов’язково. Лише для адміністратора, решті лишити порожнім. `administrator`: робочі дані з правами адміністратора. "
        "`officePto`: робочі дані як ВТВ. `foreman`, `pto`, `accountant`, `manager`, `engineerS`, `engineerO`: "
        "навчальний кабінет цієї ролі, справжні заявки не змінюються."
    ),
)
DocsHeaders = Annotated[None, Depends(lambda _s=Security(_session_header), _r=Security(_role_header): None)]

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


def close_services() -> None:
    global _live, _training
    with _guard:
        for services in (_live, _training):
            if services:
                services.db.close()
        _live = _training = None


def get_current_user(request: Request, _docs: DocsHeaders = None) -> dict[str, Any]:
    return get_live_services().auth.authenticate(request.headers)


class BrowserUserDep:
    """Лише вхід через сесію сайту або Mini App. Без status зберігається код самої помилки."""

    def __init__(self, message: str, status: int | None = None) -> None:
        self.message = message
        self.status = status

    def __call__(self, request: Request, _docs: DocsHeaders = None) -> dict[str, Any]:
        try:
            user = get_current_user(request)
        except AppError as exc:
            raise AppError(self.message, self.status or exc.status) from exc
        if user["source"] != "browser":
            raise AppError(self.message, self.status or 401)
        return user


CurrentUser = Annotated[dict[str, Any], Depends(get_current_user)]
BrowserUser = Annotated[dict[str, Any], Depends(BrowserUserDep("Немає доступу", 403))]
LiveServices = Annotated[Services, Depends(get_live_services)]
