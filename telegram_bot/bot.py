"""Збирає частини бота й отримує оновлення від Telegram."""
from __future__ import annotations

import threading

from app.core.config import settings
from app.core.factories import Services
from app.core.logging import log
from telegram_bot.client import TelegramClient, TelegramError
from telegram_bot.handlers.router import Router
from telegram_bot.sender import MessageSender
from telegram_bot.texts import COMMANDS, MENU_BUTTON
from telegram_bot.workers.contacts import ContactsWorker
from telegram_bot.workers.notifications import NotificationsWorker

MAX_PAUSE = 15.0


class Bot:
    def __init__(self, client: TelegramClient, services: Services) -> None:
        self.client = client
        self.stop_event = threading.Event()
        self.router = Router(services, MessageSender(client))
        self.workers = [
            NotificationsWorker(client, services, self.stop_event),
            ContactsWorker(client, services, self.stop_event),
        ]

    def stop(self) -> None:
        self.stop_event.set()

    def run(self) -> None:
        me = self.client.call("getMe", timeout=20)
        log.info("Бот запущено: @%s (%s)", me.get("username"), me.get("first_name"))
        self._configure_menu()
        for worker in self.workers:
            threading.Thread(target=worker.run, daemon=True).start()
        self._poll()
        log.info("Зупинка бота...")

    def _configure_menu(self) -> None:
        button = {"type": "web_app", "text": MENU_BUTTON, "web_app": {"url": settings.APP_URL}}
        try:
            self.client.call("setMyCommands", {"commands": COMMANDS}, timeout=10)
            self.client.call("setChatMenuButton", {"menu_button": button}, timeout=10)
        except Exception as exc:
            log.warning("Не вдалося налаштувати меню бота: %s", exc)

    def _poll(self) -> None:
        offset = 0
        pause = 1.0
        while not self.stop_event.is_set():
            try:
                updates = self.client.call(
                    "getUpdates",
                    {"offset": offset, "timeout": 25, "allowed_updates": ["message", "callback_query"]},
                    timeout=35,
                )
            except TelegramError as exc:
                if exc.code == 409:
                    log.error("Інша копія бота вже працює з цим токеном. Пауза 10 с.")
                    self.stop_event.wait(10)
                    continue
                if exc.code == 429 and exc.retry_after:
                    log.warning("Забагато запитів до Telegram, пауза %s с", exc.retry_after)
                    self.stop_event.wait(exc.retry_after)
                    continue
                log.warning("Telegram API: %s (повтор через %.0f с)", exc, pause)
            except Exception as exc:
                log.warning("Немає зв'язку з Telegram: %s (повтор через %.0f с)", exc, pause)
            else:
                pause = 1.0
                for update in updates or []:
                    offset = int(update["update_id"]) + 1
                    try:
                        self.router.process(update)
                    except Exception:
                        log.exception("Помилка обробки оновлення %s", update.get("update_id"))
                continue
            self.stop_event.wait(pause)
            pause = min(pause * 2, MAX_PAUSE)
