from __future__ import annotations

from typing import Any
from urllib.parse import urljoin

from app.core.config import settings

REMOVE_KEYBOARD = {"remove_keyboard": True}


def open_app() -> dict[str, Any]:
    return {"inline_keyboard": [[_app_button()]]}


def home(can_request_access: bool = False) -> dict[str, Any]:
    rows = [
        [_app_button()],
        [
            {"text": "Сайт у браузері", "url": urljoin(settings.APP_URL, "/")},
            {"text": "Мій профіль", "callback_data": "profile"},
        ],
    ]
    if can_request_access:
        rows.append([{"text": "Запросити доступ", "callback_data": "apply"}])
    return {"inline_keyboard": rows}


def _app_button() -> dict[str, Any]:
    return {"text": "🏗 Відкрити БудКонтроль", "web_app": {"url": settings.APP_URL}}
