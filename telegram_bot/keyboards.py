from __future__ import annotations

from urllib.parse import urljoin

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo

from backend.app.core.config import settings

PROFILE = "profile"
REQUEST_ACCESS = "apply"


def open_app() -> InlineKeyboardMarkup | None:
    """None, якщо адресу застосунку не задано, наприклад під час локальної розробки."""
    return InlineKeyboardMarkup(inline_keyboard=[[_app_button()]]) if settings.APP_URL else None


def home(can_request_access: bool = False) -> InlineKeyboardMarkup:
    profile = InlineKeyboardButton(text="Мій профіль", callback_data=PROFILE)
    rows = [[profile]]
    if settings.APP_URL:
        site = InlineKeyboardButton(text="Сайт у браузері", url=urljoin(settings.APP_URL, "/"))
        rows = [[_app_button()], [site, profile]]
    if can_request_access:
        rows.append([InlineKeyboardButton(text="Запросити доступ", callback_data=REQUEST_ACCESS)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def _app_button() -> InlineKeyboardButton:
    return InlineKeyboardButton(text="🏗 Відкрити БудКонтроль", web_app=WebAppInfo(url=settings.APP_URL))
