"""Як сервер віддає зібраний фронтенд."""
import os
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path

TMP = tempfile.TemporaryDirectory()
SITE = Path(TMP.name) / "dist"
os.environ.update(
    DB_PATH=TMP.name + "/test.db", DATA_DIR=TMP.name, BK_ENV_FILE=os.devnull, BK_STORAGE="sqlite",
    TWO_FACTOR_REQUIRED="false", SITE_DIR=str(SITE),
)
os.environ.pop("DATABASE_URL", None)

from tests.live_server import LiveServer


class StaticTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = LiveServer()  # папки з фронтендом ще немає, сервер усе одно запускається

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def get(self, path):
        try:
            response = urllib.request.urlopen(self.server.url + path)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            return response.status, response.read().decode(), response.headers

    def test_1_works_without_build(self):
        status, text, _ = self.get("/")
        self.assertEqual(status, 503)
        self.assertIn("npm run build", text)
        self.assertEqual(self.get("/api/health")[0], 200)

    def test_2_serves_build(self):
        (SITE / "assets").mkdir(parents=True)
        (SITE / "index.html").write_text("<title>site</title>", encoding="utf-8")
        (SITE / "assets" / "index-abc.js").write_text("1", encoding="utf-8")

        # Сторінки React і стара адреса Mini App
        for path in ("/", "/requests", "/login", "/webapp", "/webapp/"):
            status, text, headers = self.get(path)
            self.assertEqual((status, text), (200, "<title>site</title>"), path)
            self.assertEqual(headers["Cache-Control"], "no-store", path)
            self.assertIn("frame-ancestors 'none'", headers["Content-Security-Policy"], path)

        status, text, headers = self.get("/assets/index-abc.js")
        self.assertEqual((status, text), (200, "1"))
        self.assertIn("immutable", headers["Cache-Control"])
        self.assertEqual(headers["X-Content-Type-Options"], "nosniff")

        # Замість відсутнього файлу чи роуту не можна віддавати сторінку
        for path in ("/assets/old.js", "/favicon.ico", "/api/nope", "/api", "/%2e%2e/test.db"):
            self.assertEqual(self.get(path)[0], 404, path)


if __name__ == "__main__":
    unittest.main()
