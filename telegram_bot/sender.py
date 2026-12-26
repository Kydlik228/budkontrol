from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

from app.common.dates import kyiv_tz
from app.common.text import split_message
from app.core.logging import log
from telegram_bot.client import TelegramClient, TelegramError


def is_silent_time(now: datetime | None = None) -> bool:
    """Поза робочим часом (9–18 за Києвом) повідомлення надходять без звуку."""
    now = now or datetime.now(timezone.utc)
    return not 9 <= now.astimezone(kyiv_tz(now)).hour < 18


class MessageSender:
    """Відповіді людині. Помилки Telegram лише записує в лог."""

    def __init__(self, client: TelegramClient) -> None:
        self.client = client

    def send(self, chat_id: int, text: str, markup: dict[str, Any] | None = None) -> None:
        parts = split_message(text)
        for part in parts:
            payload = {
                "chat_id": chat_id,
                "text": part,
                "parse_mode": "HTML",
                "disable_web_page_preview": True,
                "disable_notification": is_silent_time(),
            }
            if markup is not None and part is parts[-1]:
                payload["reply_markup"] = markup
            try:
                self._send_part(payload)
            except TelegramError as exc:
                if exc.code == 403:
                    log.warning("Користувач %s заблокував бота.", chat_id)
                else:
                    log.warning("Помилка sendMessage(%s): %s", chat_id, exc)
            except Exception as exc:
                log.warning("Немає зв'язку, sendMessage(%s): %s", chat_id, exc)

    def _send_part(self, payload: dict[str, Any]) -> None:
        try:
            self.client.call("sendMessage", payload, timeout=20)
        except TelegramError as exc:
            if exc.code != 400 or "can't parse entities" not in exc.description.lower():
                raise
            plain = {key: value for key, value in payload.items() if key != "parse_mode"}
            plain["text"] = re.sub(r"<[^>]+>", "", payload["text"])
            self.client.call("sendMessage", plain, timeout=20)

    def answer_callback(self, callback_id: str) -> None:
        """Прибирає годинник на натиснутій кнопці."""
        try:
            self.client.call("answerCallbackQuery", {"callback_query_id": callback_id}, timeout=15)
        except Exception as exc:
            log.warning("Помилка answerCallbackQuery: %s", exc)
