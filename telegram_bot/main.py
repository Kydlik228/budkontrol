"""Точка входу бота: python -m telegram_bot.main"""
from __future__ import annotations

import signal
import sys
from typing import Any

from app.core.config import settings
from app.core.database import Database
from app.core.factories import build_services
from app.core.logging import configure_logging, log
from app.training.service import resolve_tester
from telegram_bot.bot import Bot
from telegram_bot.client import TelegramClient


def check_settings() -> None:
    if not settings.BOT_TOKEN:
        sys.exit("[!] Не задано BOT_TOKEN. Створіть бота через @BotFather і впишіть токен у backend/.env.")
    if not settings.APP_URL:
        sys.exit("[!] Не задано BK_MINI_URL: повна HTTPS-адреса /webapp/ для кнопки Mini App.")


def main() -> None:
    configure_logging()
    check_settings()
    db = Database(settings.DB_PATH)
    try:
        services = build_services(db)
        resolve_tester(services.meta, services.user_repo)
        log.info("Storage bot: %s", db.engine)
        bot = Bot(TelegramClient(settings.BOT_TOKEN), services)

        def stop(_signal: int, _frame: Any) -> None:
            bot.stop()

        signal.signal(signal.SIGINT, stop)
        signal.signal(signal.SIGTERM, stop)
        bot.run()
    finally:
        db.close()


if __name__ == "__main__":
    main()
