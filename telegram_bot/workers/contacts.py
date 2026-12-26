from __future__ import annotations

import threading
import time

from app.auth.permissions import office_admin_ids
from app.core.factories import Services
from app.core.logging import log
from telegram_bot.client import TelegramClient


class ContactsWorker:
    """Щогодини оновлює @username адміністраторів для кнопки «Сповістити про проблему»."""

    def __init__(self, client: TelegramClient, services: Services, stop_event: threading.Event) -> None:
        self.client = client
        self.meta = services.meta
        self.stop_event = stop_event

    def run(self) -> None:
        while not self.stop_event.is_set():
            self.update()
            self.stop_event.wait(3600)

    def update(self) -> None:
        for uid, _ in office_admin_ids():
            if not uid.isdigit():
                continue
            try:
                chat = self.client.call("getChat", {"chat_id": int(uid)}, timeout=5)
                if chat.get("id") == int(uid) and chat.get("type") == "private":
                    self.meta.put("contact:" + uid, {"username": chat.get("username") or "", "updated": time.time()})
            except Exception as exc:
                log.warning("Не вдалося оновити контакт адміністратора: %s", exc)
