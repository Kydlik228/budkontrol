from __future__ import annotations

import threading
from typing import Any

from app.core.factories import Services
from app.core.logging import log
from telegram_bot import keyboards
from telegram_bot.client import TelegramClient, TelegramError
from telegram_bot.sender import is_silent_time


class NotificationsWorker:
    """Доставляє повідомлення з черги, яку наповнює бекенд."""

    def __init__(self, client: TelegramClient, services: Services, stop_event: threading.Event) -> None:
        self.client = client
        self.queue = services.notifications
        self.stop_event = stop_event

    def run(self) -> None:
        while not self.stop_event.wait(3):
            try:
                self.deliver_pending()
            except Exception as exc:
                log.warning("Сповіщення не доставлено, спробую ще раз: %s", exc)
                self.stop_event.wait(10)

    def deliver_pending(self) -> None:
        """Повідомлення зникає з черги лише після доставки."""
        for key, notice in self.queue.get_pending():
            if self.queue.is_relevant(notice):
                self._send(notice)
            self.queue.remove(key)

    def _send(self, notice: dict[str, Any]) -> None:
        payload = {
            "chat_id": notice["uid"],
            "text": notice["text"],
            "disable_notification": is_silent_time(),
            "reply_markup": keyboards.open_app(),
        }
        try:
            self.client.call("sendMessage", payload, timeout=10)
        except TelegramError as exc:
            # 400 і 403: чату немає або бота заблоковано, повторювати немає сенсу.
            if exc.code not in (400, 403):
                raise
