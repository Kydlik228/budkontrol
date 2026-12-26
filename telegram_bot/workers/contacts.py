from __future__ import annotations

import asyncio
import time

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError

from app.auth.permissions import office_admin_ids
from app.core.factories import Services
from app.core.logging import log

UPDATE_SECONDS = 3600


class ContactsWorker:
    """Щогодини оновлює @username адміністраторів для кнопки «Сповістити про проблему»."""

    def __init__(self, bot: Bot, services: Services) -> None:
        self.bot = bot
        self.meta = services.meta

    async def run(self) -> None:
        while True:
            try:
                await self.update()
            except Exception:
                log.exception("Не вдалося оновити контакти адміністраторів")
            await asyncio.sleep(UPDATE_SECONDS)

    async def update(self) -> None:
        for uid, _ in office_admin_ids():
            if not uid.isdigit():
                continue
            try:
                chat = await self.bot.get_chat(int(uid))
            except TelegramAPIError as exc:
                log.warning("Контакт адміністратора %s не оновлено: %s", uid, exc)
                continue
            contact = {"username": chat.username or "", "updated": time.time()}
            await asyncio.to_thread(self.meta.put, "contact:" + uid, contact)
