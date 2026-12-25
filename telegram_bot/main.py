from __future__ import annotations

from app.auth.permissions import is_office_admin, is_temporary_admin
from app.common.constants import ROLE_LABELS
from app.common.text import split_message
from app.core.config import settings
from app.core.database import Database
from app.core.factories import build_services
from app.core.logging import configure_logging, log
from app.training.service import resolve_tester
from telegram_bot.client import (
    TelegramClient,
    TelegramError,
    rkb,
    silent_delivery,
)
from telegram_bot.delivery import NotificationDelivery
from telegram_bot.handlers import CommandHandlers
from typing import Any
import re
import signal
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request


class BudKontrolBot(CommandHandlers, NotificationDelivery):
    def protected_key(self, tid):
        key = "primary" if str(tid) == self.primary_tester else str(tid)
        if key in ("primary", *settings.PROTECTED_PTO_ADMINS, *settings.PROTECTED_PENDING_ADMINS) and key in settings.OFFICE_ADMINS:
            return key

    def sync_office_user(self, tid, restore=False):
        key = self.protected_key(tid)
        if not key:
            return False
        with self.services.db.lock:
            u = self.services.user_repo.get(tid) or {}
            if u and (not u['active'] or u['role'] == 'blocked') and (not restore):
                return False
            if not u or not u["active"] or u["role"] == "blocked":
                self.services.user_repo.upsert(tid, u.get("username", ""), u.get("full_name") or settings.OFFICE_ADMINS[key], "pending" if key in settings.PROTECTED_PENDING_ADMINS else "pto")
            if restore:
                self.services.meta.put('admin_home:' + str(tid), True)
        return True

    def menu(self, tid):
        self.services.user_states.clear(tid)
        if self.tg:
            kb = rkb([["👥 Працівники та ролі", "＋ Додати працівника"], ["👤 Моя роль", "🛡 Відновити адміна"], ["🔑 Код для браузера"]]) if self.admin(tid) else {"remove_keyboard":True}
            if is_temporary_admin(tid) and self.admin(tid):
                kb = rkb([['👥 Працівники та ролі', '＋ Додати працівника'], ['🔑 Код для браузера']])
            self.send(tid, "Меню БудКонтролю", kb)
        return self.home(tid)


    def __init__(self, db: Database, tg: TelegramClient, admin_pin: str) -> None:
        self.services = build_services(db)
        resolve_tester(self.services.meta, self.services.user_repo)
        self.primary_tester = settings.TEST_TG_ID
        self.tg = tg
        self.stop_event = threading.Event()

    # -- Безпечна відправка повідомлень ------------------------------------

    def send(
        self,
        chat_id: int,
        text: str,
        reply_markup: dict[str, Any] | None = None,
    ) -> None:
        parts = split_message(text)
        for i, part in enumerate(parts):
            rm = reply_markup if i == len(parts) - 1 else None
            payload: dict[str, Any] = {
                "chat_id": chat_id,
                "text": part,
                "parse_mode": "HTML",
                "disable_web_page_preview": True,
                "disable_notification": silent_delivery(),
            }
            if rm is not None:
                payload["reply_markup"] = rm
            try:
                self.tg.call("sendMessage", payload, timeout=20)
            except TelegramError as e:
                if e.code == 403:
                    log.warning("Користувач %s заблокував бота.", chat_id)
                elif e.code == 400 and "can't parse entities" in e.description.lower():
                    payload.pop("parse_mode", None)
                    payload["text"] = re.sub(r"<[^>]+>", "", part)
                    self.tg.call("sendMessage", payload, timeout=20)
                else:
                    log.warning("Помилка sendMessage(%s): %s", chat_id, e)
            except Exception as e:
                log.warning("Мережева помилка sendMessage(%s): %s", chat_id, e)

    def broadcast(
        self,
        targets: list[int],
        text: str,
        reply_markup: dict[str, Any] | None = None,
    ) -> None:
        for tid in targets:
            self.send(tid, text, reply_markup=reply_markup)

    def answer_cb(self, cb_id: str, text: str = "", alert: bool = False) -> None:
        try:
            self.tg.call(
                "answerCallbackQuery",
                {"callback_query_id": cb_id, "text": text[:190], "show_alert": alert},
                timeout=15,
            )
        except Exception:
            pass

    def ensure_admin_if_listed(self, tg_user: dict[str, Any]) -> dict[str, Any] | None:
        tid = int(tg_user["id"])
        username = tg_user.get("username") or ""
        fallback_name = " ".join(
            x for x in (tg_user.get("first_name") or "", tg_user.get("last_name") or "") if x
        ).strip() or username or str(tid)
        existing = self.services.user_repo.get(tid)
        if self.protected_key(tid) or is_temporary_admin(tid):
            return existing
        if tid in settings.ADMIN_IDS:
            if not existing or existing["role"] != "manager" or not existing["active"]:
                return self.services.user_repo.upsert(tid, username, existing["full_name"] if existing else fallback_name, "manager", active=1)
        return existing

    def admin(self, tid):
        u = self.services.user_repo.get(tid)
        if is_temporary_admin(tid):
            return bool(u and u['active'] and (u['role'] != 'blocked'))
        return is_office_admin(tid) and (not u or (u["active"] and u["role"] != "blocked"))

    def buttons(self, tid):
        rows = [[{"text":"🏗 Відкрити БудКонтроль", "web_app":{"url":settings.APP_URL}}]]
        rows.append([{"text":"Код для браузера", "callback_data":"site"}, {"text":"Мій профіль", "callback_data":"profile"}])
        if self.admin(tid):
            rows.append([{"text":"👥 Працівники та ролі", "callback_data":"staff:0"}, {"text":"＋ Додати", "callback_data":"add"}])
        elif not self.services.auth.get_profile(tid):
            rows.append([{"text":"Запросити доступ", "callback_data":"apply"}])
        return {"inline_keyboard":rows}

    def home(self, tid):
        u = self.services.auth.get_profile(tid)
        title = "Адміністратор" if self.admin(tid) else "Тестер" if u and u.get("training_only") else ROLE_LABELS[u["role"]] if u else "Немає доступу"
        self.send(tid, f"<b>БудКонтроль</b> · {title}\nTelegram ID: <code>{tid}</code>\n\nЗаявки, оплати й звіти відкриваються в застосунку. Сповіщення надходитимуть сюди.", self.buttons(tid))

    def issue_code(self, tid):
        if not self.services.auth.get_profile(tid):
            return self.home(tid)
        code = self.services.auth.create_token(tid)
        link = urllib.parse.urljoin(settings.APP_URL, "/")+"#login="+code
        self.send(tid, f"Одноразовий код: <code>{code}</code>\n\nВідкрийте сайт і натисніть «Увійти». Код підставиться автоматично.\n\nДіє 5 хвилин. Не пересилайте код або посилання.",
                  {"inline_keyboard":[[{"text":"Відкрити сайт БудКонтроль", "url":link}]]})

    def configure(self):
        commands = [dict(command=k, description=v) for k, v in [("start", "Головне меню"), ("app", "Відкрити БудКонтроль"), ("site", "Код для браузера"), ("id", "Мій Telegram ID")]]
        self.tg.call("setMyCommands", {"commands":commands}, timeout=10)
        self.tg.call("setChatMenuButton", {"menu_button":{"type":"web_app", "text":"БудКонтроль", "web_app":{"url":settings.APP_URL}}}, timeout=10)
        log.info("Mini App menu configured")

    def _backup_loop(self) -> None:
        interval = settings.BACKUP_INTERVAL_HOURS * 3600
        # Перша копія одразу при старті (якщо ще немає)
        if not list(settings.BACKUPS_DIR.glob("budkontrol-backup-*.json")):
            try:
                jp, _ = self.services.backups.save_to_disk()
                log.info("Створено стартовий бекап: %s", jp.name)
            except Exception as e:
                log.warning("Помилка стартового бекапу: %s", e)
        while not self.stop_event.wait(interval):
            try:
                jp, _ = self.services.backups.save_to_disk()
                log.info("Автобекап збережено: %s", jp.name)
            except Exception as e:
                log.warning("Помилка автобекапу: %s", e)

    def run(self) -> None:
        me = self.tg.call("getMe", timeout=20)
        log.info("Бот запущено: @%s (%s)", me.get("username"), me.get("first_name"))
        log.info("Storage bot: %s", self.services.db.engine)
        log.info("Папка фото/документів: %s", settings.UPLOADS_DIR)
        for uid in (self.primary_tester, *settings.PROTECTED_PTO_ADMINS):
            if uid.isdigit():
                self.sync_office_user(int(uid))
        try: self.configure()
        except Exception: log.warning("Telegram menu configuration failed")
        threading.Thread(target=self.sync_contacts, daemon=True).start()
        threading.Thread(target=self.notifications, daemon=True).start()
        t = threading.Thread(target=self._backup_loop, daemon=True)
        t.start()

        offset = 0
        backoff = 1.0
        while not self.stop_event.is_set():
            try:
                updates = self.tg.call(
                    "getUpdates",
                    {
                        "offset": offset,
                        "timeout": 25,
                        "allowed_updates": ["message", "callback_query"],
                    },
                    timeout=35,
                )
                backoff = 1.0
                for upd in updates or []:
                    offset = int(upd["update_id"]) + 1
                    try:
                        self.process_update(upd)
                    except Exception:
                        log.exception("Помилка обробки update %s", upd.get("update_id"))
            except TelegramError as e:
                if e.code == 409:
                    log.error("Конфлікт 409: інша копія бота вже запущена з цим токеном! Пауза 10с...")
                    self.stop_event.wait(10)
                elif e.code == 429 and e.retry_after:
                    log.warning("Ліміт запитів 429, пауза %sс", e.retry_after)
                    self.stop_event.wait(e.retry_after)
                else:
                    log.warning("Telegram API помилка: %s (повтор через %.0fс)", e, backoff)
                    self.stop_event.wait(backoff)
                    backoff = min(backoff * 2, 15.0)
            except Exception as e:
                log.warning("Мережева помилка polling: %s (повтор через %.0fс)", e, backoff)
                self.stop_event.wait(backoff)
                backoff = min(backoff * 2, 15.0)

        log.info("Зупинка бота...")


def main() -> None:
    configure_logging()
    if not settings.BOT_TOKEN or settings.BOT_TOKEN == "ВСТАВТЕ_ВАШ_ТОКЕН_ВІД_BOTFATHER":
        print(
            "\n[!] Не знайдено BOT_TOKEN.\n"
            "1. Створіть бота через @BotFather у Telegram (/newbot).\n"
            "2. Скопіюйте файл backend/.env.example у backend/.env\n"
            "3. Впишіть токен у рядок BOT_TOKEN=...\n"
            "4. Запустіть start_bot.bat або: py -m telegram_bot.main\n"
        )
        sys.exit(1)

    if not settings.APP_URL:
        print("[!] Не задано BK_MINI_URL: повна HTTPS-адреса /webapp/ для кнопки Mini App.", flush=True)
        sys.exit(1)

    db = Database(settings.DB_PATH)
    pin = ""
    tg = TelegramClient(settings.BOT_TOKEN)
    bot = BudKontrolBot(db, tg, pin)

    def _stop(_sig: int, _frame: Any) -> None:
        bot.stop_event.set()

    signal.signal(signal.SIGINT, _stop)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _stop)

    try:
        bot.run()
    finally:
        db.close()


if __name__ == "__main__":
    main()
