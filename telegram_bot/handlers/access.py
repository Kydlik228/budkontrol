"""Запит на доступ від нової людини. Розглядає його адміністратор на сайті."""
from __future__ import annotations

import asyncio

from aiogram import Bot, F, Router
from aiogram.enums import ChatType
from aiogram.exceptions import TelegramAPIError
from aiogram.types import CallbackQuery

from app.common.text import esc
from app.core.factories import Services
from app.core.logging import log
from telegram_bot import keyboards, texts
from telegram_bot.quiet_hours import is_quiet_time

router = Router(name="access")


@router.callback_query(F.data == keyboards.REQUEST_ACCESS, F.message.chat.type == ChatType.PRIVATE)
async def request_access(callback: CallbackQuery, bot: Bot, services: Services) -> None:
    uid = callback.from_user.id
    name = callback.from_user.full_name[:100]
    # У Telegram ім'я може складатися лише з цифр або емодзі, а ПІБ потребує літер.
    if not any(char.isalpha() for char in name):
        name = f"Без імені {uid}"

    admins = await asyncio.to_thread(save_request, services, uid, name)
    if admins is None:
        await callback.message.answer(texts.ACCESS_EXISTS)
    else:
        for admin in admins:
            await notify_admin(bot, admin, uid, name)
        await callback.message.answer(texts.ACCESS_SENT)
    await callback.answer()


def save_request(services: Services, uid: int, name: str) -> list[int] | None:
    """ID адміністраторів, яких треба сповістити, або None, якщо профіль уже є."""
    if services.auth.get_profile(uid) or not services.users.request_access(uid, name):
        return None
    return services.users.get_active_admin_ids()


async def notify_admin(bot: Bot, admin: int, uid: int, name: str) -> None:
    try:
        await bot.send_message(
            admin, texts.ACCESS_REQUEST.format(name=esc(name), uid=uid),
            reply_markup=keyboards.open_app(), disable_notification=is_quiet_time(),
        )
    except TelegramAPIError as exc:
        # Адміністратор міг ще не відкрити чат із ботом: решта все одно отримає запит.
        log.warning("Адміністратор %s не отримав запит на доступ: %s", admin, exc)
