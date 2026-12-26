"""Бот без справжнього Telegram: відповіді, запит на доступ, сповіщення; резервні копії сервера."""
import json
import os
import tempfile
import time
import unittest
from datetime import datetime, timezone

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
from telegram_bot.bot import Bot  # noqa: E402
from telegram_bot.client import TelegramError  # noqa: E402
from telegram_bot.sender import is_silent_time  # noqa: E402


class FakeTelegram:
    def __init__(self):
        self.calls = []
        self.errors = {}

    def call(self, method, payload=None, timeout=0):
        error = self.errors.get(method)
        if error:
            raise error
        self.calls.append((method, payload))
        if method == "getChat":
            return {"id": payload["chat_id"], "type": "private", "username": "admin_name"}
        return {}

    def messages(self, uid=None):
        return [p for m, p in self.calls if m == "sendMessage" and uid in (None, p["chat_id"])]


class BotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.services = build_services(Database(settings.DB_PATH))

    def setUp(self):
        self.services.db.conn.execute("DELETE FROM users")
        self.services.db.conn.execute("DELETE FROM meta WHERE key LIKE 'notice:%' OR key LIKE 'contact:%'")
        self.services.user_repo.upsert(1, "", "Адмін", "pto")
        self.services.user_repo.upsert(3, "", "Виконроб", "foreman", "Саша")
        self.telegram = FakeTelegram()
        self.bot = Bot(self.telegram, self.services)
        self.notifications, self.contacts = self.bot.workers

    def write(self, uid, text, chat="private", name="Іван"):
        person = {"id": uid, "first_name": name}
        self.bot.router.process({"message": {"from": person, "chat": {"id": uid, "type": chat}, "text": text}})

    def press(self, uid, data, name="Іван"):
        self.bot.router.process({"callback_query": {
            "id": "1", "from": {"id": uid, "first_name": name}, "data": data,
            "message": {"chat": {"id": uid, "type": "private"}},
        }})

    def test_home_shows_role_and_app_button(self):
        for uid, title in ((1, "Адміністратор"), (2, "Адміністратор"), (3, "Виконроб"), (900, "Немає доступу")):
            self.write(uid, "/start")
            message = self.telegram.messages(uid)[-1]
            self.assertIn(title, message["text"])
            self.assertIn("https://example.test/webapp/", json.dumps(message["reply_markup"]))
            self.assertEqual("apply" in json.dumps(message["reply_markup"]), uid == 900)

    def test_id_and_group_chat(self):
        self.write(3, "/id")
        self.assertIn("<code>3</code>", self.telegram.messages(3)[0]["text"])
        self.write(3, "/start", chat="group")
        self.assertEqual(len(self.telegram.messages()), 1)

    def test_staff_commands_only_point_to_site(self):
        for text in ("/user add 900 Хтось", "/user delete 3", "/admin res", "👥 Працівники та ролі"):
            self.write(1, text)
            message = self.telegram.messages(1)[-1]
            self.assertIn("на сайті", message["text"])
            self.assertEqual(message["reply_markup"], {"remove_keyboard": True})
        self.press(1, "role:3:blocked")
        self.assertIsNone(self.services.user_repo.get(900))
        self.assertEqual(self.services.user_repo.get(3)["role"], "foreman")

    def test_access_request_reaches_admins_once(self):
        self.press(900, "apply", name="<Олена>")
        self.assertEqual(self.services.user_repo.get(900)["role"], "pending")
        for admin in (1, 2):
            self.assertIn("&lt;Олена&gt;", self.telegram.messages(admin)[0]["text"])
        self.press(900, "apply")
        self.assertIn("уже існує", self.telegram.messages(900)[-1]["text"])
        self.assertEqual(len(self.telegram.messages(1)), 1)
        self.press(901, "apply", name="🙂")
        self.assertEqual(self.services.user_repo.get(901)["full_name"], "Без імені 901")

    def test_listed_manager_gets_profile(self):
        self.write(50, "/start")
        self.assertEqual(self.services.user_repo.get(50)["role"], "manager")

    def test_notifications(self):
        self.services.notifications.enqueue(3, "foreman", "Актуальне")
        self.services.notifications.enqueue(3, "pto", "Для іншої ролі")
        self.telegram.errors["sendMessage"] = TelegramError(500, "down")
        with self.assertRaises(TelegramError):
            self.notifications.deliver_pending()
        self.assertEqual(len(self.services.notifications.get_pending()), 2)
        self.telegram.errors.clear()
        self.notifications.deliver_pending()
        self.assertEqual([m["text"] for m in self.telegram.messages()], ["Актуальне"])
        self.assertEqual(self.services.notifications.get_pending(), [])

        self.services.notifications.enqueue(3, "foreman", "Бота заблоковано")
        self.telegram.errors["sendMessage"] = TelegramError(403, "blocked")
        self.notifications.deliver_pending()
        self.assertEqual(self.services.notifications.get_pending(), [])

    def test_contacts(self):
        self.contacts.update()
        self.assertEqual(self.services.meta.get("contact:1")["username"], "admin_name")

    def test_poll_survives_errors_and_moves_offset(self):
        offsets = []
        answers = [OSError("offline"), [{"update_id": 7, "message": {"from": {"id": 3}}}]]

        def call(method, payload=None, timeout=0):
            offsets.append(payload["offset"])
            if not answers:
                self.bot.stop()
                return []
            answer = answers.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer

        self.telegram.call = call
        self.bot._poll()
        self.assertEqual(offsets, [0, 0, 8])

    def test_silent_time(self):
        self.assertFalse(is_silent_time(datetime(2026, 1, 15, 10, tzinfo=timezone.utc)))
        self.assertTrue(is_silent_time(datetime(2026, 1, 15, 20, tzinfo=timezone.utc)))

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
