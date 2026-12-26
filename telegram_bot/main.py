"""Точка входу бота: python -m telegram_bot.main"""
from __future__ import annotations

import asyncio
import sys

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramAPIError, TelegramNetworkError, TelegramUnauthorizedError
from aiogram.types import MenuButtonDefault, MenuButtonWebApp, WebAppInfo
from aiogram.utils.token import TokenValidationError

from backend.app.core.config import settings
from backend.app.core.database import Database
from backend.app.core.factories import Services, build_services
from backend.app.core.logging import configure_logging, log
from backend.app.training.service import resolve_tester
from telegram_bot.handlers import access, menu
from telegram_bot.middlewares import ListedManagerMiddleware
from telegram_bot.texts import COMMANDS, MENU_BUTTON
from telegram_bot.workers.contacts import ContactsWorker
from telegram_bot.workers.notifications import NotificationsWorker


def create_dispatcher(services: Services) -> Dispatcher:
    dispatcher = Dispatcher(services=services)
    dispatcher.message.middleware(ListedManagerMiddleware())
    # menu останній: він відповідає на все, що не впізнали інші.
    dispatcher.include_routers(access.router, menu.router)
    return dispatcher


def create_bot() -> Bot:
    if not settings.BOT_TOKEN:
        sys.exit("[!] Не задано BOT_TOKEN. Створіть бота через @BotFather і впишіть токен у backend/.env.")
    if settings.APP_URL and not settings.APP_URL.startswith("https://"):
        sys.exit("[!] BK_MINI_URL має починатися з https://, інших адрес Telegram не приймає.")
    try:
        return Bot(settings.BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    except TokenValidationError:
        sys.exit("[!] BOT_TOKEN має неправильний формат. Скопіюйте його з @BotFather ще раз.")


async def wait_for_telegram(bot: Bot) -> None:
    while True:
        try:
            me = await bot.me()
        except TelegramNetworkError as exc:
            log.warning("Немає зв'язку з Telegram, повтор через 5 с: %s", exc)
            await asyncio.sleep(5)
        except TelegramUnauthorizedError:
            sys.exit("[!] Telegram не прийняв BOT_TOKEN. Перевірте його в @BotFather.")
        else:
            log.info("Бот запущено: @%s", me.username)
            return


async def configure_menu(bot: Bot) -> None:
    button = MenuButtonDefault()
    if settings.APP_URL:
        button = MenuButtonWebApp(text=MENU_BUTTON, web_app=WebAppInfo(url=settings.APP_URL))
    else:
        log.warning("Не задано BK_MINI_URL: бот працює без кнопки застосунку.")
    try:
        await bot.set_my_commands(COMMANDS)
        await bot.set_chat_menu_button(menu_button=button)
    except TelegramAPIError as exc:
        log.warning("Не вдалося налаштувати меню бота: %s", exc)


async def run(bot: Bot, services: Services) -> None:
    workers: list[asyncio.Task[None]] = []
    try:
        await wait_for_telegram(bot)
        await configure_menu(bot)
        for worker in (NotificationsWorker(bot, services), ContactsWorker(bot, services)):
            workers.append(asyncio.create_task(worker.run()))
        await create_dispatcher(services).start_polling(bot, close_bot_session=False)
    finally:
        for task in workers:
            task.cancel()
        await asyncio.gather(*workers, return_exceptions=True)
        await bot.session.close()


def main() -> None:
    configure_logging()
    bot = create_bot()
    db = Database(settings.DB_PATH)
    try:
        services = build_services(db)
        resolve_tester(services.meta, services.user_repo)
        log.info("Storage bot: %s", db.engine)
        asyncio.run(run(bot, services))
    except KeyboardInterrupt:
        pass
    finally:
        db.close()


if __name__ == "__main__":
    main()
