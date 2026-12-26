"""Вхід за логіном і паролем та Google Authenticator через справжній сервер."""
import hashlib
import hmac
import json
import os
import tempfile
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request

from cryptography.fernet import Fernet

tmp = tempfile.TemporaryDirectory()
os.environ.update(
    DB_PATH=tmp.name + "/auth.db", DATA_DIR=tmp.name, BOT_TOKEN="test", BK_ENV_FILE=os.devnull,
    BK_STORAGE="sqlite", TWO_FACTOR_REQUIRED="true", TWO_FACTOR_KEY=Fernet.generate_key().decode(),
    BK_OFFICE_ADMINS='{"1":"Адміністратор","2":"Другий адміністратор"}',
)
os.environ.pop("DATABASE_URL", None)

import pyotp  # noqa: E402

from app.core.deps import get_live_services  # noqa: E402
from tests.live_server import LiveServer  # noqa: E402

PASSWORD = "synthetic-Passw0rd"
OTHER_PASSWORD = "another-Synth3tic"


class AuthTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = get_live_services()
        cls.server = LiveServer()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def setUp(self):
        for table in ("users", "credentials", "two_factor", "web_access", "login_attempts"):
            self.db.db.conn.execute(f"DELETE FROM {table}")
        for uid, name, role, team in (
            (1, "Адмін", "pto", ""), (2, "Другий", "pto", ""), (3, "Виконроб", "foreman", "Саша"),
            (4, "Бухгалтер", "accountant", ""),
        ):
            self.db.user_repo.upsert(uid, "", name, role, team)
        self.admin = self.db.auth.create_token(1, "session")

    def call(self, path, body=None, token="", status=200, role="", headers=None):
        request = urllib.request.Request(
            self.server.url + "/api/" + path, None if body is None else json.dumps(body).encode(),
            {"X-Web-Session": token, "X-Test-Role": role, "Content-Type": "application/json", **(headers or {})},
        )
        try:
            with urllib.request.urlopen(request) as response:
                code, data = response.status, response.read()
        except urllib.error.HTTPError as error:
            with error:
                code, data = error.code, error.read()
        self.assertEqual(code, status, data[:300])
        return json.loads(data)

    def login(self, name, password=PASSWORD, status=200, **extra):
        return self.call("login", {"login": name, "password": password, **extra}, status=status)

    def as_admin(self, path, body, status=200):
        return self.call(path, body, self.admin, status, "administrator")

    @staticmethod
    def code(secret, shift=0):
        return pyotp.TOTP(secret).at(time.time() + shift * 30)

    def enroll(self, uid, name):
        """Акаунт із паролем і вже підключеним кодом."""
        self.db.credentials.create(uid, name, PASSWORD)
        step = self.login(name)
        secret = step["setup"]["secret"]
        # Код попереднього інтервалу, щоб поточний лишився для самої перевірки.
        done = self.call("login/setup", {"ticket": step["ticket"], "code": self.code(secret, -1)})
        return secret, done

    # -- Пароль --

    def test_role_opens_cabinet_without_extra_steps(self):
        self.db.credentials.create(3, "foreman", PASSWORD)
        result = self.login("  Foreman ")
        self.assertEqual(set(result), {"token"})
        self.assertEqual(self.call("office", token=result["token"])["user"]["role"], "foreman")
        self.call("logout", {}, result["token"])
        self.call("office", token=result["token"], status=401)

    def test_wrong_login_and_password_look_the_same(self):
        self.db.credentials.create(3, "foreman", PASSWORD)
        self.assertEqual(self.login("foreman", "x", 401), self.login("nobody", "x", 401))
        self.db.user_repo.upsert(3, "", "Виконроб", "blocked", active=0)
        self.assertEqual(self.login("foreman", status=401), self.login("nobody", "x", 401))

    def test_password_attempts_are_limited(self):
        self.db.credentials.create(3, "foreman", PASSWORD)
        for _ in range(10):
            self.login("foreman", "wrong", 401)
        self.login("foreman", status=429)
        self.db.db.conn.execute("UPDATE login_attempts SET expires=1")
        self.login("foreman")

    def test_password_is_not_stored(self):
        self.db.credentials.create(3, "foreman", PASSWORD)
        stored = self.db.credentials.repo.get(3)["password_hash"]
        self.assertTrue(stored.startswith("$argon2id$"))
        self.assertNotIn(PASSWORD, stored)

    def test_temporary_password_must_be_changed(self):
        created = self.as_admin("staff", {"name": "Новий Виконроб", "role": "foreman", "engineer": "Олег", "login": "New.One"})
        self.assertEqual(created["login"], "new.one")
        step = self.login("new.one", created["password"])
        self.assertEqual(step["step"], "password")
        self.call("office", token=step["ticket"], status=401)
        ticket = step["ticket"]
        for bad in ("short", "aaaaaaaaaaaa", "new.one-12345", created["password"]):
            self.call("login/password", {"ticket": ticket, "password": bad}, status=400)
        token = self.call("login/password", {"ticket": ticket, "password": PASSWORD})["token"]
        user = self.call("office", token=token)["user"]
        self.assertEqual((user["role"], user["engineer"]), ("foreman", "Олег"))
        self.call("login/password", {"ticket": ticket, "password": OTHER_PASSWORD}, status=401)
        self.login("new.one", created["password"], 401)
        self.assertIn("token", self.login("new.one"))

    def test_change_own_password_closes_other_sessions(self):
        self.db.credentials.create(3, "foreman", PASSWORD)
        first, second = self.login("foreman")["token"], self.login("foreman")["token"]
        self.call("account/password", {"current": "wrong", "password": OTHER_PASSWORD}, first, 400)
        token = self.call("account/password", {"current": PASSWORD, "password": OTHER_PASSWORD}, first)["token"]
        self.call("office", token=second, status=401)
        self.call("office", token=token)

    # -- Google Authenticator --

    def test_accountant_must_enroll(self):
        self.db.credentials.create(4, "accountant", PASSWORD)
        step = self.login("accountant")
        self.assertEqual(step["step"], "setup")
        self.assertIn("<svg", step["setup"]["qr"])
        self.call("office", token=step["ticket"], status=401)
        self.call("login/setup", {"ticket": step["ticket"], "code": "000000"}, status=400)
        done = self.call("login/setup", {"ticket": step["ticket"], "code": self.code(step["setup"]["secret"])})
        self.assertEqual(len(done["recovery_codes"]), 8)
        self.assertEqual(self.call("office", token=done["token"])["user"]["role"], "accountant")
        stored = self.db.two_factor.repo.get(4)["secret"]
        self.assertNotIn(step["setup"]["secret"], stored)

    def test_code_works_once(self):
        secret, _ = self.enroll(4, "accountant")
        code = self.code(secret)
        step = self.login("accountant")
        self.assertEqual(step["step"], "code")
        self.assertIn("token", self.call("login/code", {"ticket": step["ticket"], "code": f"{code[:3]} {code[3:]}"}))
        step = self.login("accountant")
        self.call("login/code", {"ticket": step["ticket"], "code": code}, status=400)

    def test_recovery_code_works_once(self):
        _, done = self.enroll(4, "accountant")
        code = done["recovery_codes"][0]
        step = self.login("accountant")
        self.call("login/code", {"ticket": step["ticket"], "code": code})
        step = self.login("accountant")
        self.call("login/code", {"ticket": step["ticket"], "code": code}, status=400)

    def test_code_attempts_are_limited(self):
        secret, _ = self.enroll(4, "accountant")
        ticket = self.login("accountant")["ticket"]
        for _ in range(5):
            self.call("login/code", {"ticket": ticket, "code": "abc"}, status=400)
        ticket = self.login("accountant")["ticket"]
        self.call("login/code", {"ticket": ticket, "code": self.code(secret)}, status=429)

    def test_trusted_device_skips_code(self):
        secret, _ = self.enroll(4, "accountant")
        ticket = self.login("accountant")["ticket"]
        device = self.call("login/code", {"ticket": ticket, "code": self.code(secret), "remember": True})["device"]
        self.assertIn("token", self.login("accountant", device=device))
        self.call("office", token=device, status=401)
        self.db.credentials.create(3, "foreman", PASSWORD)
        self.enroll(1, "admin")
        self.assertEqual(self.login("admin", device=device)["step"], "code")
        self.login("accountant", "wrong", 401, device=device)

    def test_optional_for_foreman(self):
        self.db.credentials.create(3, "foreman", PASSWORD)
        token = self.login("foreman")["token"]
        secret = self.call("account/two-factor/setup", {}, token)["setup"]["secret"]
        self.assertIn("token", self.login("foreman"))
        token = self.call("account/two-factor/enable", {"code": self.code(secret, -1)}, token)["token"]
        self.assertEqual(self.login("foreman")["step"], "code")
        self.call("account/two-factor/setup", {}, token, 400)
        self.call("account/two-factor/disable", {"code": self.code(secret)}, token)
        self.assertIn("token", self.login("foreman"))

    def test_required_code_cannot_be_disabled(self):
        secret, done = self.enroll(4, "accountant")
        self.call("account/two-factor/disable", {"code": self.code(secret)}, done["token"], 400)
        self.assertTrue(self.db.two_factor.is_enabled(4))

    # -- Telegram --

    def init_data(self, uid):
        values = {"user": json.dumps({"id": uid}), "auth_date": str(int(time.time()))}
        key = hmac.digest(b"WebAppData", b"test", "sha256")
        text = "\n".join(f"{name}={values[name]}" for name in sorted(values))
        values["hash"] = hmac.new(key, text.encode(), hashlib.sha256).hexdigest()
        return urllib.parse.urlencode(values)

    def test_mini_app_cannot_bypass_code(self):
        self.assertIn("token", self.call("mini", {"initData": self.init_data(3)}))
        self.assertEqual(self.call("mini", {"initData": self.init_data(4)})["step"], "setup")
        secret, _ = self.enroll(4, "accountant")
        step = self.call("mini", {"initData": self.init_data(4)})
        self.assertEqual(step["step"], "code")
        self.assertIn("token", self.call("login/code", {"ticket": step["ticket"], "code": self.code(secret)}))
        self.call("requests", status=403, headers={"X-Telegram-Init-Data": self.init_data(4)})
        self.call("requests", headers={"X-Telegram-Init-Data": self.init_data(3)})

    # -- Керування доступом --

    def test_only_admin_manages_logins(self):
        body = {"name": "Хтось", "role": "pto", "login": "someone"}
        for uid in (3, 4):
            self.call("staff", body, self.db.auth.create_token(uid, "session"), 400)
        self.call("staff", body, status=403)
        self.as_admin("staff/2/login", {"login": "stolen"}, 400)
        self.as_admin("staff/1/login", {"login": "own"}, 400)
        self.as_admin("staff/77/login", {"login": "nobody"}, 404)
        self.as_admin("staff", dict(body, role="administrator"), 400)
        self.as_admin("staff", dict(body, login="ні"), 400)
        self.as_admin("staff", dict(body, tg_id=2), 400)
        self.as_admin("staff", dict(body, tg_id=3), 409)

    def test_admin_resets_password_and_code(self):
        _, done = self.enroll(4, "accountant")
        self.db.credentials.create(3, "foreman", PASSWORD)
        self.as_admin("staff/4/login", {"login": "foreman"}, 409)
        issued = self.as_admin("staff/4/login", {"login": "accountant"})
        self.call("office", token=done["token"], status=401)
        self.assertEqual(self.login("accountant", issued["password"])["step"], "code")
        self.as_admin("staff/4/two-factor/reset", {})
        step = self.login("accountant", issued["password"])
        self.assertEqual(step["step"], "password")
        step = self.call("login/password", {"ticket": step["ticket"], "password": OTHER_PASSWORD})
        self.assertEqual(step["step"], "setup")
        staff = self.call("office", token=self.admin, role="administrator")["staff"]
        person = next(x for x in staff if x["id"] == 4)
        self.assertEqual((person["login"], person["two_factor"]), ("accountant", False))
        self.assertNotIn("password_hash", json.dumps(staff))

    def test_worker_without_telegram_gets_no_notifications(self):
        uid = self.as_admin("staff", {"name": "Без Телеграму", "role": "pto", "login": "no.tg"})["id"]
        second = self.as_admin("staff", {"name": "Ще Один", "role": "pto", "login": "no.tg2"})["id"]
        self.assertGreater(uid, 2**52)
        self.assertEqual(second, uid + 1)
        before = self.db.db.conn.execute("SELECT count(*) FROM meta WHERE key LIKE 'notice:%'").fetchone()[0]
        self.db.users.notifications.enqueue(uid, "pto", "текст")
        after = self.db.db.conn.execute("SELECT count(*) FROM meta WHERE key LIKE 'notice:%'").fetchone()[0]
        self.assertEqual(before, after)

    def test_large_body_is_rejected(self):
        self.login("x" * 70000, status=413)
        self.login("x" * 65, status=400)


if __name__ == "__main__":
    unittest.main()
