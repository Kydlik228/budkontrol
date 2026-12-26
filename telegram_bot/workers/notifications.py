from __future__ import annotations

import asyncio
from typing import Any

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError, TelegramRetryAfter

from app.core.factories import Services
from app.core.logging import log
from telegram_bot import keyboards
from telegram_bot.quiet_hours import is_quiet_time

CHECK_SECONDS = 3
RETRY_SECONDS = 10


class NotificationsWorker:
    """Доставляє повідомлення з черги, яку наповнює бекенд."""

    def __init__(self, bot: Bot, services: Services) -> None:
        self.bot = bot
        self.queue = services.notifications

    async def run(self) -> None:
        while True:
            delay = CHECK_SECONDS
            try:
                await self.deliver_pending()
            except TelegramRetryAfter as exc:
                delay = exc.retry_after
                log.warning("Забагато запитів до Telegram, пауза %s с", delay)
            except Exception as exc:
                delay = RETRY_SECONDS
                log.warning("Сповіщення не доставлено, спробую ще раз: %s", exc)
            await asyncio.sleep(delay)

    async def deliver_pending(self) -> None:
        """Повідомлення зникає з черги лише після доставки."""
        for key, notice in await asyncio.to_thread(self.queue.get_pending):
            if await asyncio.to_thread(self.queue.is_relevant, notice):
                await self._send(notice)
            await asyncio.to_thread(self.queue.remove, key)

    async def _send(self, notice: dict[str, Any]) -> None:
        try:
            await self.bot.send_message(
                notice["uid"], notice["text"], parse_mode=None,
                reply_markup=keyboards.open_app(), disable_notification=is_quiet_time(),
            )
        except (TelegramBadRequest, TelegramForbiddenError) as exc:
            # Чату немає або бота заблоковано: повторювати немає сенсу.
            log.warning("Сповіщення для %s пропущено: %s", notice["uid"], exc)
