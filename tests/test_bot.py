"""Бот без справжнього Telegram: відповіді, запит на доступ, сповіщення; резервні копії сервера."""
import os
import tempfile
import time
import unittest
from datetime import datetime, timezone

from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.base import BaseSession
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError, TelegramServerError
from aiogram.methods import GetChat, SendMessage
from aiogram.types import Chat, ReplyKeyboardRemove

tmp = tempfile.TemporaryDirectory()
os.environ.update(
    DB_PATH=tmp.name + "/bot.db", DATA_DIR=tmp.name, BOT_TOKEN="test", BK_ENV_FILE=os.devnull,
    BK_STORAGE="sqlite", BK_MINI_URL="https://example.test/webapp/", ADMIN_IDS="50",
    BK_OFFICE_ADMINS='{"1":"Адміністратор","2":"Другий"}', BK_PROTECTED_PTO_ADMINS="1",
)
os.environ.pop("DATABASE_URL", None)

from app.backups import scheduler  # noqa: E402
from app.core.config import settings  # noqa: E402
from app.core.database import Database  # noqa: E402
from app.core.factories import build_services  # noqa: E402
from telegram_bot import keyboards  # noqa: E402
from telegram_bot.main import create_dispatcher  # noqa: E402
from telegram_bot.quiet_hours import is_quiet_time  # noqa: E402
from telegram_bot.workers.contacts import ContactsWorker  # noqa: E402
from telegram_bot.workers.notifications import NotificationsWorker  # noqa: E402


class FakeSession(BaseSession):
    """Записує запити замість надсилання до Telegram."""

    def __init__(self):
        super().__init__()
        self.calls = []
        self.errors = {}

    async def make_request(self, bot, method, timeout=None):
        for uid in (getattr(method, "chat_id", None), None):
            error = self.errors.get((type(method), uid))
            if error:
                raise error(method=method, message="test")
        self.calls.append(method)
        if isinstance(method, GetChat):
            return Chat(id=method.chat_id, type="private", username="admin_name")
        return True

    async def close(self):
        pass

    async def stream_content(self, *args, **kwargs):
        yield b""

    def messages(self, uid=None):
        return [m for m in self.calls if isinstance(m, SendMessage) and uid in (None, m.chat_id)]


class BotTests(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        cls.services = build_services(Database(settings.DB_PATH))
        cls.dispatcher = create_dispatcher(cls.services)

    @classmethod
    def tearDownClass(cls):
        cls.services.db.close()

    def setUp(self):
        settings.APP_URL = "https://example.test/webapp/"
        self.services.db.conn.execute("DELETE FROM users")
        self.services.db.conn.execute("DELETE FROM meta WHERE key LIKE 'notice:%' OR key LIKE 'contact:%'")
        self.services.user_repo.upsert(1, "", "Адмін", "pto")
        self.services.user_repo.upsert(3, "", "Виконроб", "foreman", "Саша")
        self.telegram = FakeSession()
        self.bot = Bot("42:TEST", session=self.telegram, default=DefaultBotProperties(parse_mode="HTML"))

    def message(self, uid, text, chat="private", name="Іван"):
        return {
            "message_id": 1, "date": 0, "text": text, "chat": {"id": uid if chat == "private" else -uid, "type": chat},
            "from": {"id": uid, "is_bot": False, "first_name": name},
        }

    async def write(self, uid, text, chat="private"):
        update = {"update_id": 1, "message": self.message(uid, text, chat)}
        await self.dispatcher.feed_raw_update(self.bot, update)

    async def press(self, uid, data, name="Іван", chat="private"):
        await self.dispatcher.feed_raw_update(self.bot, {"update_id": 1, "callback_query": {
            "id": "1", "chat_instance": "1", "data": data, "message": self.message(uid, "", chat),
            "from": {"id": uid, "is_bot": False, "first_name": name},
        }})

    async def test_home_shows_role_and_app_button(self):
        for uid, title in ((1, "Адміністратор"), (2, "Адміністратор"), (3, "Виконроб"), (900, "Немає доступу")):
            await self.write(uid, "/start")
            message = self.telegram.messages(uid)[-1]
            self.assertIn(title, message.text)
            markup = message.reply_markup.model_dump_json()
            self.assertIn("https://example.test/webapp/", markup)
            self.assertEqual("apply" in markup, uid == 900)

    async def test_works_without_app_address(self):
        settings.APP_URL = ""
        await self.write(3, "/app")
        await self.press(3, "profile")
        self.assertEqual(len(self.telegram.messages(3)), 2)
        self.assertNotIn('"url":"', self.telegram.messages(3)[0].reply_markup.model_dump_json())
        self.assertIsNone(keyboards.open_app())

    async def test_id_and_group_chat(self):
        await self.write(3, "/id")
        self.assertIn("<code>3</code>", self.telegram.messages(3)[0].text)
        await self.write(3, "/start", chat="group")
        await self.press(900, "apply", chat="group")
        self.assertEqual(len(self.telegram.calls), 1)
        self.assertIsNone(self.services.user_repo.get(900))

    async def test_staff_commands_only_point_to_site(self):
        for text in ("/user add 900 Хтось", "/user delete 3", "/admin res", "👥 Працівники та ролі"):
            await self.write(1, text)
            message = self.telegram.messages(1)[-1]
            self.assertIn("на сайті", message.text)
            self.assertIsInstance(message.reply_markup, ReplyKeyboardRemove)
        await self.press(1, "role:3:blocked")
        self.assertIsNone(self.services.user_repo.get(900))
        self.assertEqual(self.services.user_repo.get(3)["role"], "foreman")

    async def test_access_request_reaches_admins_once(self):
        # Адміністратор 1 заблокував бота, другий усе одно отримує запит.
        self.telegram.errors[SendMessage, 1] = TelegramForbiddenError
        await self.press(900, "apply", name="<Олена>")
        self.assertEqual(self.services.user_repo.get(900)["role"], "pending")
        self.assertIn("&lt;Олена&gt;", self.telegram.messages(2)[0].text)
        await self.press(900, "apply")
        self.assertIn("уже існує", self.telegram.messages(900)[-1].text)
        self.assertEqual(len(self.telegram.messages(2)), 1)
        await self.press(901, "apply", name="🙂")
        self.assertEqual(self.services.user_repo.get(901)["full_name"], "Без імені 901")

    async def test_listed_manager_gets_profile(self):
        await self.write(50, "/start")
        self.assertEqual(self.services.user_repo.get(50)["role"], "manager")

    async def test_notifications(self):
        worker = NotificationsWorker(self.bot, self.services)
        queue = self.services.notifications
        queue.enqueue(3, "foreman", "Актуальне <1>")
        queue.enqueue(3, "pto", "Для іншої ролі")
        self.telegram.errors[SendMessage, None] = TelegramServerError
        with self.assertRaises(TelegramServerError):
            await worker.deliver_pending()
        self.assertEqual(len(queue.get_pending()), 2)
        self.telegram.errors.clear()
        await worker.deliver_pending()
        self.assertEqual([(m.text, m.parse_mode) for m in self.telegram.messages()], [("Актуальне <1>", None)])
        self.assertEqual(queue.get_pending(), [])

        queue.enqueue(3, "foreman", "Бота заблоковано")
        self.telegram.errors[SendMessage, None] = TelegramForbiddenError
        await worker.deliver_pending()
        self.assertEqual(queue.get_pending(), [])

    async def test_contacts(self):
        self.telegram.errors[GetChat, 1] = TelegramBadRequest
        await ContactsWorker(self.bot, self.services).update()
        self.assertIsNone(self.services.meta.get("contact:1"))
        self.assertEqual(self.services.meta.get("contact:2")["username"], "admin_name")

    def test_quiet_time(self):
        self.assertFalse(is_quiet_time(datetime(2026, 1, 15, 10, tzinfo=timezone.utc)))
        self.assertTrue(is_quiet_time(datetime(2026, 1, 15, 20, tzinfo=timezone.utc)))

    def test_protected_admin_profile_created_once(self):
        self.services.db.conn.execute("DELETE FROM users")
        self.services.users.ensure_protected_admins()
        self.assertEqual([u["tg_id"] for u in self.services.user_repo.get_all()], [1])
        self.services.user_repo.upsert(1, "", "Адмін", "accountant")
        self.services.users.ensure_protected_admins()
        self.assertEqual(self.services.user_repo.get(1)["role"], "accountant")

    def test_backup_scheduler(self):
        self.assertEqual(scheduler.seconds_until_next(), 0)
        worker = scheduler.BackupScheduler()
        worker.start()
        deadline = time.time() + 10
        while not scheduler.seconds_until_next() and time.time() < deadline:
            time.sleep(0.05)
        worker.stop()
        self.assertGreater(scheduler.seconds_until_next(), settings.BACKUP_INTERVAL_HOURS * 3600 - 60)
        self.assertEqual(len(list(settings.BACKUPS_DIR.glob("budkontrol-*.db"))), 1)


if __name__ == "__main__":
    unittest.main()
