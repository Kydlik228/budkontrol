from __future__ import annotations

from pathlib import Path
import hashlib
import json
import logging
import os
import re
import sys
import time


# Безпечний UTF-8 вивід у консолі Windows
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

BASE_DIR = Path(__file__).resolve().parents[1]
WORK_LIMIT = 15
ENGINEERS = ("Саша", "Олег")
ROLE_LABELS = {
    "foreman": "Прораб",
    "pto": "ПТО",
    "accountant": "Бухгалтерія",
    "manager": "Керуючий (ГІП)",
    "engineerS": "Гол. інженер · Саша",
    "engineerO": "Гол. інженер · Олег",
    "pending": "Очікує доступу",
    "blocked": "Заблоковано",
}
STATUS_LABELS = {
    "new": "🟡 На погодженні",
    "returned": "🔴 На доопрацюванні",
    "approved": "🟠 Очікує оплати",
    "partial": "🟠 Частково оплачено",
    "paid": "🔵 Оплачено · під звітом",
    "report": "🟣 Звіт на перевірці",
    "balance": "🔵 Залишок під звітом",
    "closed": "🟢 Закрито",
}
STATUS_PLAIN = {
    "new": "На погодженні",
    "returned": "На доопрацюванні",
    "approved": "Очікує оплати",
    "partial": "Частково оплачено",
    "paid": "Оплачено · під звітом",
    "report": "Звіт на перевірці",
    "balance": "Залишок під звітом",
    "closed": "Закрито",
}
DEFAULT_PROJECTS = ()
PAY_METHODS = ("Безготівково", "Готівка")
UNIT_PRESETS = ("м²", "м³", "м.п.", "м", "шт.", "год.", "днів", "зміна", "комплект", "послуга")


# ---------------------------------------------------------------------------
# Конфігурація та .env
# ---------------------------------------------------------------------------

def load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip()
        v = v.strip().strip('"').strip("'")
        if k and k not in os.environ:
            os.environ[k] = v


load_dotenv(BASE_DIR / ".env")

BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip()
DATA_DIR = Path(os.environ.get("DATA_DIR", str(BASE_DIR / "data")))
if not DATA_DIR.is_absolute():
    DATA_DIR = (BASE_DIR / DATA_DIR).resolve()
UPLOADS_DIR = DATA_DIR / "uploads"
BACKUPS_DIR = DATA_DIR / "backups"
DB_PATH = (BASE_DIR / (os.getenv("DB_PATH") or DATA_DIR / "budkontrol.db")).resolve()

def web_digest(value):
    return hashlib.sha256(value.encode()).hexdigest()

PIN_PATH = DATA_DIR / "admin_pin.txt"

try:
    BACKUP_INTERVAL_HOURS = max(0.5, float(os.environ.get("BACKUP_INTERVAL_HOURS", "3")))
except ValueError:
    BACKUP_INTERVAL_HOURS = 3.0
try:
    BACKUP_KEEP_COUNT = max(3, int(os.environ.get("BACKUP_KEEP_COUNT", "20")))
except ValueError:
    BACKUP_KEEP_COUNT = 20
try:
    MAX_UPLOAD_MB = max(1, min(20, int(os.environ.get("MAX_UPLOAD_MB", "20"))))
except ValueError:
    MAX_UPLOAD_MB = 20


def parse_admin_ids(raw: str) -> set[int]:
    out: set[int] = set()
    for part in re.split(r"[,\s;]+", raw.strip()):
        if part.isdigit():
            out.add(int(part))
    return out


ADMIN_IDS = parse_admin_ids(os.environ.get("ADMIN_IDS", ""))
TRAINING_ACCOUNTS = json.loads(os.getenv("BK_TRAINING_ACCOUNTS") or "{}")


APP_URL = os.getenv("BK_MINI_URL", "https://budkontrol-production-c11b6cfd.up.railway.app/webapp/")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger("budkontrol")


OFFICE_ADMINS = json.loads(os.getenv("BK_OFFICE_ADMINS") or "{}")


TEMP_ADMIN_ID = os.getenv("BK_TEMP_ADMIN_ID", "").strip()
TEMP_ADMIN_END = int(os.getenv("BK_TEMP_ADMIN_END", "0") or "0")

def temporary_admin(tid):
    return TEMP_ADMIN_ID.isdigit() and str(tid) == TEMP_ADMIN_ID and time.time()<TEMP_ADMIN_END


def is_office_admin(tid, primary):
    uid = str(tid)
    return temporary_admin(tid) or uid in OFFICE_ADMINS or (uid == primary and "primary" in OFFICE_ADMINS)


def resolve_tester(db):
    TEST_ID = os.getenv("BK_TEST_TG_ID", "").strip()
    name = os.getenv("BK_TEST_NAME", "").strip().casefold()
    if not name or TEST_ID:
        return TEST_ID
    key = "training_uid:" + name
    with db.lock:
        row = db.conn.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        if not row:
            matches = [u for u in db.list_users(only_active=False)
                       if u["full_name"].strip().casefold() == name]
            uid = str(matches[0]["tg_id"]) if len(matches) == 1 and matches[0]["active"] and matches[0]["role"] not in ("pending", "blocked") else ""
            db.conn.execute("INSERT INTO meta(key,value) VALUES(?,?) ON CONFLICT DO NOTHING", (key, uid))
            row = db.conn.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        TEST_ID = row[0]
        print("Training account:", "matched" if TEST_ID else "no unique active match", flush=True)


    return TEST_ID
