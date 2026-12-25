#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
БудКонтроль — Telegram-бот для заявок, погоджень, оплат та фотозвітів.
Працює на стандартній бібліотеці Python (без pip install, сумісний із Python 3.10–3.15+).
"""

from __future__ import annotations

import csv
import html
import hmac
import io
import json
import v23
import logging
import mimetypes
import os
import re
import secrets
import signal
import sqlite3
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any

# Безпечний UTF-8 вивід у консолі Windows
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

BASE_DIR = Path(__file__).resolve().parent
WORK_LIMIT = 15
ENGINEERS = ("Саша", "Олег")
ROLE_LABELS = {
    "foreman": "Прораб",
    "pto": "ПТО",
    "accountant": "Бухгалтерія",
    "manager": "Керівник",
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
import secrets, hashlib, time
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


def load_or_create_admin_pin() -> str:
    env_pin = os.environ.get("ADMIN_PIN", "").strip()
    if env_pin:
        return env_pin
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if PIN_PATH.exists():
        val = PIN_PATH.read_text(encoding="utf-8").strip()
        if val:
            return val
    pin = f"{secrets.randbelow(900000) + 100000}"
    PIN_PATH.write_text(pin, encoding="utf-8")
    return pin


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger("budkontrol")


# ---------------------------------------------------------------------------
# Час (Europe/Kyiv без обов’язкового пакета tzdata на Windows)
# ---------------------------------------------------------------------------

def _last_sunday(year: int, month: int) -> datetime:
    if month == 12:
        last = datetime(year, 12, 31, tzinfo=timezone.utc)
    else:
        last = datetime(year, month + 1, 1, tzinfo=timezone.utc) - timedelta(days=1)
    offset = (last.weekday() - 6) % 7
    return last - timedelta(days=offset)


def _kyiv_tz(dt_utc: datetime) -> timezone:
    try:
        from zoneinfo import ZoneInfo  # type: ignore
        return ZoneInfo("Europe/Kyiv")  # type: ignore[return-value]
    except Exception:
        start = _last_sunday(dt_utc.year, 3).replace(hour=1, minute=0, second=0, microsecond=0)
        end = _last_sunday(dt_utc.year, 10).replace(hour=1, minute=0, second=0, microsecond=0)
        return timezone(timedelta(hours=3 if start <= dt_utc < end else 2))


def now_utc_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def to_kyiv(dt_iso: str | None) -> datetime | None:
    if not dt_iso:
        return None
    s = dt_iso.strip()
    if len(s) == 10 and re.match(r"^\d{4}-\d{2}-\d{2}$", s):
        s += "T12:00:00Z"
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    dt_utc = dt.astimezone(timezone.utc)
    return dt_utc.astimezone(_kyiv_tz(dt_utc))


def today_kyiv() -> str:
    now_u = datetime.now(timezone.utc)
    return now_u.astimezone(_kyiv_tz(now_u)).strftime("%Y-%m-%d")


def fmt_date(s: str | None) -> str:
    dt = to_kyiv(s)
    return dt.strftime("%d.%m.%Y") if dt else "—"


def fmt_time(s: str | None) -> str:
    dt = to_kyiv(s)
    return dt.strftime("%d.%m.%Y %H:%M") if dt else "—"


# ---------------------------------------------------------------------------
# Гроші (у цілих копійках, без IEEE-754 похибок) та форматування
# ---------------------------------------------------------------------------

MAX_MONEY_KOP = 1_000_000_000 * 100  # 1 млрд грн


def parse_decimal_input(raw: str) -> Decimal:
    s = (raw or "").strip()
    s = re.sub(r"(?i)(грн\.?|uah|₴)", "", s)
    s = s.replace("\u00a0", "").replace("\u202f", "").replace(" ", "")
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    else:
        s = s.replace(",", ".")
    if not s or not re.match(r"^[+-]?\d+(\.\d+)?$", s):
        raise ValueError("Введіть коректне число.")
    try:
        val = Decimal(s)
    except InvalidOperation:
        raise ValueError("Введіть коректне число.")
    if not val.is_finite():
        raise ValueError("Введіть скінченне число.")
    return val


def parse_money_kop(raw: str, *, allow_zero: bool = False) -> int:
    val = parse_decimal_input(raw)
    if allow_zero:
        if val < 0:
            raise ValueError("Сума не може бути від’ємною.")
    else:
        if val <= 0:
            raise ValueError("Сума має бути більшою за нуль.")
    kop = int((val * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    if kop > MAX_MONEY_KOP:
        raise ValueError("Сума занадто велика.")
    if not allow_zero and kop <= 0:
        raise ValueError("Сума має бути не меншою за 0,01 ₴.")
    return kop


def parse_qty(raw: str) -> float:
    val = parse_decimal_input(raw)
    if val <= 0:
        raise ValueError("Кількість має бути більшою за нуль.")
    if val > Decimal("100000000"):
        raise ValueError("Кількість занадто велика.")
    return float(val)


def line_amount_kop(qty: float, price_kop: int | None) -> int | None:
    if price_kop is None:
        return None
    d = Decimal(str(qty)) * Decimal(price_kop)
    return int(d.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def kop_to_float(kop: int) -> float:
    return round(kop / 100.0, 2)


def fmt_money(kop: int) -> str:
    sign = "-" if kop < 0 else ""
    abs_kop = abs(int(kop))
    uah, cents = divmod(abs_kop, 100)
    uah_str = f"{uah:,}".replace(",", "\u00a0")
    if cents:
        return f"{sign}{uah_str},{cents:02d}\u00a0₴"
    return f"{sign}{uah_str}\u00a0₴"


def fmt_qty(val: float | None) -> str:
    if val is None or val <= 0:
        return "—"
    d = Decimal(str(val)).normalize()
    s = format(d, "f")
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s.replace(".", ",")


def esc(val: Any) -> str:
    return html.escape("" if val is None else str(val), quote=True)


def sanitize_filename(name: str, fallback: str = "file") -> str:
    base = Path(name or fallback).name
    base = re.sub(r"[^\w.\-() а-яА-ЯіІїЇєЄґҐ]", "_", base, flags=re.UNICODE).strip(" ._")
    if not base:
        base = fallback
    return base[:120]


def csv_safe(val: Any) -> str:
    if val is None:
        return ""
    s = str(val)
    if s and s[0] in ("=", "+", "-", "@", "\t", "\r"):
        s = "'" + s
    return s


def make_csv_bytes(rows: list[list[Any]]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=";", quoting=csv.QUOTE_ALL, lineterminator="\r\n")
    for row in rows:
        writer.writerow([csv_safe(v) for v in row])
    return ("\ufeff" + buf.getvalue()).encode("utf-8")


def split_message(text: str, limit: int = 3900) -> list[str]:
    if len(text) <= limit:
        return [text]
    parts: list[str] = []
    cur = ""
    for line in text.split("\n"):
        while len(line) > limit:
            if cur:
                parts.append(cur)
                cur = ""
            parts.append(line[:limit])
            line = line[limit:]
        candidate = f"{cur}\n{line}" if cur else line
        if len(candidate) > limit:
            parts.append(cur)
            cur = line
        else:
            cur = candidate
    if cur:
        parts.append(cur)
    return parts


def parse_req_id(raw: str) -> int | None:
    s = (raw or "").strip().lstrip("№#").strip()
    if s.isdigit():
        return int(s)
    return None


def engineer_for_role(role: str) -> str | None:
    if role == "engineerS":
        return "Саша"
    if role == "engineerO":
        return "Олег"
    return None


def norm_uk(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").strip()).casefold()


def parse_work_lines(text: str) -> list[dict[str, Any]]:
    """
    Парсить один або кілька рядків формату:
      Назва роботи | од. | кількість | ціна за од.
    Дозволені роздільники: «|» або «;».
    """
    rows: list[dict[str, Any]] = []
    for idx, raw_line in enumerate(text.splitlines(), 1):
        line = raw_line.strip()
        if not line:
            continue
        sep = "|" if "|" in line else ";"
        parts = [p.strip() for p in line.split(sep)]
        if len(parts) != 4:
            raise ValueError(
                f"Рядок {idx}: вкажіть 4 поля через «|»:\n"
                "Назва роботи | од. | кількість | ціна"
            )
        title, unit, qty_raw, price_raw = parts
        if not title or len(title) > 160:
            raise ValueError(f"Рядок {idx}: назва роботи має бути від 1 до 160 символів.")
        if not unit or len(unit) > 30:
            raise ValueError(f"Рядок {idx}: одиниця виміру має бути від 1 до 30 символів.")
        qty = parse_qty(qty_raw)
        price_kop = parse_money_kop(price_raw, allow_zero=True)
        amt = line_amount_kop(qty, price_kop)
        if amt is None or amt > MAX_MONEY_KOP:
            raise ValueError(f"Рядок {idx}: завелика сума.")
        rows.append({"title": title, "unit": unit, "quantity": qty, "price_kop": price_kop})
    if not rows:
        raise ValueError("Не знайдено жодного рядка робіт.")
    return rows


# ---------------------------------------------------------------------------
# Спільне сховище даних
# ---------------------------------------------------------------------------

OFFICE_ADMINS = json.loads(os.getenv("BK_OFFICE_ADMINS") or "{}")


def is_office_admin(tid, primary):
    uid = str(tid)
    return uid in OFFICE_ADMINS or (uid == primary and "primary" in OFFICE_ADMINS)


def resolve_tester(db):
    TEST_ID = os.getenv("BK_TEST_TG_ID","").strip()
    name = os.getenv("BK_TEST_NAME", "").strip().casefold()
    if not name or TEST_ID:
        return TEST_ID
    key = "training_uid:" + name
    with db.lock:
        row = db.conn.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        if not row:
            matches = [u for u in db.list_users(only_active=False)
                       if u["full_name"].strip().casefold() == name]
            uid = str(matches[0]["tg_id"]) if len(matches)==1 and matches[0]["active"] and matches[0]["role"] not in ("pending","blocked") else ""
            db.conn.execute("INSERT INTO meta(key,value) VALUES(?,?) ON CONFLICT DO NOTHING", (key,uid))
            row = db.conn.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        TEST_ID = row[0]
        print("Training account:", "matched" if TEST_ID else "no unique active match", flush=True)


    return TEST_ID


class Database:
    def __init__(self, path: Path, *, training=False) -> None:
        self.path = path
        self.lock = threading.RLock()
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
        BACKUPS_DIR.mkdir(parents=True, exist_ok=True)
        from storage import open_database, open_sqlite
        self.conn = open_sqlite(path) if training else open_database(path)
        self._init_schema()

    def training_db(self):
        with self.lock:
            if not hasattr(self, "_training"):
                shared = Database(self.path.parent / "training-shared.sqlite", training=True)
                shared.merge_training()
                self._training = shared
            return self._training

    def merge_training(self):
        # Both processes serialize the one-time import on the shared volume.
        from contextlib import closing
        self._begin()
        try:
            for path in sorted(self.path.parent.glob("training-*.sqlite")):
                if not path.stem[9:].isdigit():
                    continue
                key = "merged:" + path.name
                if self.conn.execute("SELECT 1 FROM meta WHERE key=?", (key,)).fetchone():
                    continue
                with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro", uri=True)) as src:
                    src.row_factory = sqlite3.Row
                    src.execute("BEGIN")
                    for project in src.execute("SELECT name,added_by,created_at FROM projects"):
                        self.conn.execute("INSERT INTO projects(name,added_by,created_at) VALUES(?,?,?) ON CONFLICT(name) DO NOTHING", tuple(project))
                    def insert(table, record):
                        names = ",".join(record)
                        marks = ",".join("?" for _ in record)
                        self.conn.execute(f"INSERT INTO {table}({names}) VALUES({marks})", tuple(record.values()))
                    count = 0
                    for row in src.execute("SELECT * FROM requests ORDER BY id"):
                        req = dict(row)
                        old = req["id"]
                        if self.conn.execute("SELECT 1 FROM requests WHERE id=?", (old,)).fetchone():
                            req["id"] = self._next_req_id_tx()
                        insert("requests", req)
                        report_ids = {}
                        for table in ("work_items","payments","reports","refunds","attachments","history"):
                            for item in src.execute(f"SELECT * FROM {table} WHERE request_id=?", (old,)):
                                child = dict(item)
                                child["request_id"] = req["id"]
                                pk = child.pop("id")
                                if table == "reports":
                                    child["id"] = secrets.token_hex(12) if self.conn.execute("SELECT 1 FROM reports WHERE id=?", (pk,)).fetchone() else pk
                                    report_ids[pk] = child["id"]
                                if table == "attachments" and child["report_id"]:
                                    child["report_id"] = report_ids[child["report_id"]]
                                insert(table, child)
                        if old != req["id"]:
                            self._add_history_tx(req["id"], "Система", "manager", f"Об’єднання тестових заявок: попередній №{old}")
                        count += 1
                    self.conn.execute("INSERT INTO meta(key,value) VALUES(?,?)", (key,str(count)))
            self._commit()
        except Exception:
            self.conn.rollback()
            raise
        print("Shared training requests:", self.conn.execute("SELECT count(*) FROM requests").fetchone()[0], flush=True)

    def web_token(self, uid, kind="code"):
        with self.lock:
            value = secrets.token_hex(8 if kind=="code" else 32)
            self.conn.execute("DELETE FROM web_access WHERE expires<=? OR (uid=? AND kind='code')",(time.time(),uid))
            self.conn.execute("INSERT INTO web_access VALUES (?,?,?,?)",(web_digest(value),uid,kind,time.time()+(300 if kind=="code" else 28800)))
            return value

    def web_user(self, token, exchange=False):
        with self.lock:
            digest=web_digest(token)
            row=self.conn.execute("SELECT uid FROM web_access WHERE digest=? AND expires>? AND kind=?",(digest,time.time(),"code" if exchange else "session")).fetchone()
            if not row: return None
            if exchange and not self.conn.execute("DELETE FROM web_access WHERE digest=?",(digest,)).rowcount: return None
            user=self.get_user(row[0])
            uid = str(row[0])
            if (uid in TRAINING_ACCOUNTS or uid in OFFICE_ADMINS) and (not user or (user["active"] and user["role"]=="pending")):
                return dict(tg_id=row[0], full_name=OFFICE_ADMINS.get(uid) or TRAINING_ACCOUNTS[uid], training_only=True)
            return user if user and user["active"] and user["role"] in ROLE_LABELS and user["role"] not in ("pending","blocked") else None


    def _init_schema(self) -> None:
        cur = self.conn.execute("SELECT COUNT(*) FROM projects")
        if cur.fetchone()[0] == 0:
            for name in DEFAULT_PROJECTS:
                self.conn.execute(
                    "INSERT INTO projects(name, added_by, created_at) VALUES(?, ?, ?) ON CONFLICT DO NOTHING",
                    (name, "Стартові об’єкти", None),
                )
        self.conn.execute(
            "INSERT INTO meta(key, value) VALUES('next_request_id', '1047') ON CONFLICT DO NOTHING"
        )

    def _begin(self) -> None:
        if hasattr(self.conn, "begin_write"):
            self.conn.begin_write()
        else:
            self.conn.execute("BEGIN IMMEDIATE")

    def _commit(self) -> None:
        self.conn.execute("COMMIT")

    def _rollback(self) -> None:
        try:
            self.conn.rollback()
        except sqlite3.Error:
            pass

    def close(self) -> None:
        with self.lock:
            self.conn.close()

    # -- Користувачі --------------------------------------------------------

    def get_user(self, tg_id: int) -> dict[str, Any] | None:
        with self.lock:
            row = self.conn.execute("SELECT * FROM users WHERE tg_id=?", (tg_id,)).fetchone()
            return dict(row) if row else None

    def upsert_user(
        self,
        tg_id: int,
        username: str,
        full_name: str,
        role: str,
        engineer: str = "",
        requested_role: str = "",
        active: int = 1,
    ) -> dict[str, Any]:
        with self.lock:
            now = now_utc_iso()
            existing = self.conn.execute("SELECT tg_id FROM users WHERE tg_id=?", (tg_id,)).fetchone()
            if existing:
                self.conn.execute(
                    """UPDATE users
                       SET username=?, full_name=?, role=?, engineer=?, requested_role=?, active=?
                       WHERE tg_id=?""",
                    (username or "", full_name, role, engineer, requested_role, active, tg_id),
                )
            else:
                self.conn.execute(
                    """INSERT INTO users(tg_id, username, full_name, role, engineer, requested_role, created_at, active)
                       VALUES(?, ?, ?, ?, ?, ?, ?, ?)""",
                    (tg_id, username or "", full_name, role, engineer, requested_role, now, active),
                )
            return dict(self.conn.execute("SELECT * FROM users WHERE tg_id=?", (tg_id,)).fetchone())

    def list_users(self, role: str | None = None, only_active: bool = True) -> list[dict[str, Any]]:
        with self.lock:
            q = "SELECT * FROM users WHERE 1=1"
            params: list[Any] = []
            if only_active:
                q += " AND active=1"
            if role:
                q += " AND role=?"
                params.append(role)
            q += " ORDER BY CASE role WHEN 'pending' THEN 0 WHEN 'manager' THEN 1 WHEN 'pto' THEN 2 WHEN 'accountant' THEN 3 WHEN 'engineerS' THEN 4 WHEN 'engineerO' THEN 5 WHEN 'foreman' THEN 6 ELSE 7 END, full_name"
            return [dict(r) for r in self.conn.execute(q, params).fetchall()]

    def has_manager(self) -> bool:
        with self.lock:
            row = self.conn.execute(
                "SELECT 1 FROM users WHERE role='manager' AND active=1 LIMIT 1"
            ).fetchone()
            return bool(row)

    def notify_targets(self, roles: set[str], engineer: str = "", exclude_id: int | None = None) -> list[int]:
        with self.lock:
            ids: set[int] = set()
            for u in self.conn.execute("SELECT tg_id, role FROM users WHERE active=1").fetchall():
                tid, r = int(u["tg_id"]), u["role"]
                if exclude_id is not None and tid == exclude_id:
                    continue
                if r in roles:
                    ids.add(tid)
                elif engineer == "Саша" and r == "engineerS" and "engineer" in roles:
                    ids.add(tid)
                elif engineer == "Олег" and r == "engineerO" and "engineer" in roles:
                    ids.add(tid)
            return sorted(ids)

    # -- FSM-стан у БД ------------------------------------------------------

    def get_state(self, tg_id: int) -> dict[str, Any] | None:
        with self.lock:
            row = self.conn.execute("SELECT * FROM user_states WHERE tg_id=?", (tg_id,)).fetchone()
            if not row:
                return None
            return {
                "flow": row["flow"],
                "step": row["step"],
                "data": json.loads(row["data_json"]),
            }

    def set_state(self, tg_id: int, flow: str, step: str, data: dict[str, Any]) -> None:
        with self.lock:
            self.conn.execute(
                """INSERT INTO user_states(tg_id, flow, step, data_json, updated_at)
                   VALUES(?, ?, ?, ?, ?)
                   ON CONFLICT(tg_id) DO UPDATE SET
                     flow=excluded.flow, step=excluded.step,
                     data_json=excluded.data_json, updated_at=excluded.updated_at""",
                (tg_id, flow, step, json.dumps(data, ensure_ascii=False), now_utc_iso()),
            )

    def clear_state(self, tg_id: int) -> None:
        with self.lock:
            self.conn.execute("DELETE FROM user_states WHERE tg_id=?", (tg_id,))

    # -- Об’єкти ------------------------------------------------------------

    def list_projects(self) -> list[dict[str, Any]]:
        with self.lock:
            return [dict(r,engineer=v23.team(self,r["name"])) for r in self.conn.execute("SELECT * FROM projects ORDER BY id").fetchall()]

    def get_project_by_id(self, pid: int) -> dict[str, Any] | None:
        with self.lock:
            r = self.conn.execute("SELECT * FROM projects WHERE id=?", (pid,)).fetchone()
            return dict(r) if r else None

    def add_project(self, name: str, added_by: str) -> dict[str, Any]:
        clean = re.sub(r"\s+", " ", (name or "").strip())
        if not clean or len(clean) > 160:
            raise ValueError("Вкажіть назву об’єкта (до 160 символів).")
        with self.lock:
            for p in self.conn.execute("SELECT name FROM projects").fetchall():
                if norm_uk(p["name"]) == norm_uk(clean):
                    raise ValueError("Об’єкт з такою назвою вже існує.")
            now = now_utc_iso()
            cur = self.conn.execute(
                "INSERT INTO projects(name, added_by, created_at) VALUES(?, ?, ?) RETURNING id",
                (clean, added_by, now),
            )
            return dict(self.conn.execute("SELECT * FROM projects WHERE id=?", (cur.fetchone()[0],)).fetchone())

    # -- Заявки та фінансовий баланс ----------------------------------------

    def _next_req_id_tx(self) -> int:
        row_max = self.conn.execute("SELECT COALESCE(MAX(id), 1046) FROM requests").fetchone()[0]
        row_meta = self.conn.execute("SELECT value FROM meta WHERE key='next_request_id'").fetchone()
        meta_next = int(row_meta["value"]) if row_meta else 1047
        req_id = max(meta_next, int(row_max) + 1)
        self.conn.execute(
            "INSERT INTO meta(key, value) VALUES('next_request_id', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (str(req_id + 1),),
        )
        return req_id

    def _hydrate_request(self, row: sqlite3.Row) -> dict[str, Any]:
        r = dict(row)
        rid = r["id"]
        r["work_items"] = [
            dict(x) for x in self.conn.execute(
                "SELECT * FROM work_items WHERE request_id=? ORDER BY pos, id", (rid,)
            ).fetchall()
        ]
        r["payments"] = [
            dict(x) for x in self.conn.execute(
                "SELECT * FROM payments WHERE request_id=? ORDER BY id", (rid,)
            ).fetchall()
        ]
        r["reports"] = [
            dict(x) for x in self.conn.execute(
                "SELECT * FROM reports WHERE request_id=? ORDER BY date, id", (rid,)
            ).fetchall()
        ]
        r["refunds"] = [
            dict(x) for x in self.conn.execute(
                "SELECT * FROM refunds WHERE request_id=? ORDER BY id", (rid,)
            ).fetchall()
        ]
        r["attachments"] = [
            dict(x) for x in self.conn.execute(
                "SELECT * FROM attachments WHERE request_id=? ORDER BY id", (rid,)
            ).fetchall()
        ]
        r["history"] = [
            dict(x) for x in self.conn.execute(
                "SELECT * FROM history WHERE request_id=? ORDER BY id", (rid,)
            ).fetchall()
        ]
        for rep in r["reports"]:
            rep["files"] = [a for a in r["attachments"] if a["report_id"] == rep["id"]]
        paid_kop = sum(int(x["amount_kop"]) for x in r["payments"])
        reported_kop = sum(int(x["amount_kop"]) for x in r["reports"] if x["state"] == "accepted")
        pending_kop = sum(int(x["amount_kop"]) for x in r["reports"] if x["state"] == "pending")
        refunded_kop = sum(int(x["amount_kop"]) for x in r["refunds"])
        approved_kop = int(r["approved_kop"])
        due_kop = approved_kop - paid_kop
        outstanding_kop = paid_kop - reported_kop - refunded_kop
        if r["category"].startswith("Відшкодування"):
            reported_kop = approved_kop
        outstanding_kop = max(0,paid_kop - reported_kop - refunded_kop)
        available_kop = max(0, approved_kop - reported_kop - refunded_kop - pending_kop)
        r["paid_kop"] = paid_kop
        r["reported_kop"] = reported_kop
        r["pending_kop"] = pending_kop
        r["refunded_kop"] = refunded_kop
        r["due_kop"] = due_kop
        r["outstanding_kop"] = outstanding_kop
        r["available_kop"] = available_kop
        r["refundable_kop"] = max(0,outstanding_kop - pending_kop)
        if r["stage"] == "new":
            st = "new"
        elif r["stage"] == "returned":
            st = "returned"
        elif pending_kop > 0:
            st = "report"
        elif due_kop == 0 and outstanding_kop == 0 and paid_kop > 0:
            st = "closed"
        elif paid_kop == 0:
            st = "approved"
        elif due_kop > 0:
            st = "partial"
        elif reported_kop > 0 or refunded_kop > 0:
            st = "balance"
        else:
            st = "paid"
        r["status"] = st
        return r

    def get_request(self, req_id: int) -> dict[str, Any] | None:
        with self.lock:
            row = self.conn.execute("SELECT * FROM requests WHERE id=? AND NOT EXISTS (SELECT 1 FROM meta WHERE key='cancel:' || CAST(requests.id AS TEXT))", (req_id,)).fetchone()
            return self._hydrate_request(row) if row else None

    def list_requests(self, user: dict[str, Any] | None = None, ids=None, archive=False) -> list[dict[str, Any]]:
        with self.lock:
            sql = "SELECT * FROM requests WHERE " + ("1=1" if archive else "NOT EXISTS (SELECT 1 FROM meta WHERE key='cancel:' || CAST(requests.id AS TEXT))")
            if ids is not None:
                if not ids: return []
                sql += " AND id IN ("+",".join("?" for _ in ids)+")"
            rows = self.conn.execute(sql+" ORDER BY id DESC",tuple(ids or [])).fetchall()
            items = [self._hydrate_request(r) for r in rows]
        if not user:
            return items
        role = user["role"]
        if role == "foreman":
            return [
                r for r in items
                if r["person_tg_id"] == user["tg_id"]
            ]
        eng = engineer_for_role(role)
        if eng:
            return [r for r in items if (r["engineer"] or "") == eng]
        return items

    def _add_history_tx(self, req_id: int, actor: str, role_key: str, action: str) -> None:
        self.conn.execute(
            "INSERT INTO history(request_id, date, actor, role, action) VALUES(?, ?, ?, ?, ?)",
            (req_id, now_utc_iso(), actor, ROLE_LABELS.get(role_key, role_key), action),
        )

    def create_request(
        self,
        user: dict[str, Any],
        project: str,
        executor: str,
        work_items: list[dict[str, Any]],
        description: str = "",
        due_date: str | None = None,
    ) -> dict[str, Any]:
        if not work_items or len(work_items) > WORK_LIMIT:
            raise ValueError(f"У заявці має бути від 1 до {WORK_LIMIT} позицій.")
        total_kop = 0
        for w in work_items:
            amt = line_amount_kop(w["quantity"], w.get("price_kop"))
            if amt is None or amt < 0:
                raise ValueError("Некоректна ціна в позиції робіт.")
            total_kop += amt
        if total_kop <= 0:
            raise ValueError("Загальна сума заявки має бути більшою за нуль.")
        first = work_items[0]
        title = first["title"] if len(work_items) == 1 else f"{first['title']} (+ ще {len(work_items) - 1})"
        unit = first["unit"] if len(work_items) == 1 else ""
        qty = first["quantity"] if len(work_items) == 1 else None
        due = due_date or today_kyiv()
        now = now_utc_iso()
        with self.lock:
            self._begin()
            try:
                if not v23.allowed(self,project,user):raise ValueError("Об’єкт іншої команди.")
                rid = self._next_req_id_tx()
                self.conn.execute(
                    """INSERT INTO requests(
                         id, project, person_tg_id, person, engineer, executor,
                         title, category, unit, quantity, amount_kop, approved_kop,
                         stage, created_at, due_date, review_at, note, description
                       ) VALUES(?, ?, ?, ?, ?, ?, ?, 'Роботи', ?, ?, ?, 0, 'new', ?, ?, NULL, '', ?)""",
                    (
                        rid, project, user["tg_id"], user["full_name"],
                        user.get("engineer", ""), executor.strip(),
                        title, unit, qty, total_kop, now, due, description.strip(),
                    ),
                )
                for pos, w in enumerate(work_items, 1):
                    self.conn.execute(
                        """INSERT INTO work_items(request_id, pos, title, unit, quantity, price_kop)
                           VALUES(?, ?, ?, ?, ?, ?)""",
                        (rid, pos, w["title"], w["unit"], w["quantity"], w.get("price_kop")),
                    )
                self._add_history_tx(
                    rid, user["full_name"], user["role"],
                    f"Подано заявку на {fmt_money(total_kop)} · {len(work_items)} поз."
                )
                self._commit()
            except Exception:
                self._rollback()
                raise
            return self.get_request(rid)  # type: ignore[return-value]

    def resubmit_request(
        self,
        req_id: int,
        user: dict[str, Any],
        executor: str | None,
        work_items: list[dict[str, Any]],
        description: str | None = None,
    ) -> dict[str, Any]:
        total_kop = 0
        for w in work_items:
            amt = line_amount_kop(w["quantity"], w.get("price_kop"))
            if amt is None or amt < 0:
                raise ValueError("Некоректна ціна в позиції.")
            total_kop += amt
        if total_kop <= 0:
            raise ValueError("Сума має бути більшою за нуль.")
        first = work_items[0]
        title = first["title"] if len(work_items) == 1 else f"{first['title']} (+ ще {len(work_items) - 1})"
        unit = first["unit"] if len(work_items) == 1 else ""
        qty = first["quantity"] if len(work_items) == 1 else None
        with self.lock:
            self._begin()
            try:
                row = self.conn.execute("SELECT * FROM requests WHERE id=? AND NOT EXISTS (SELECT 1 FROM meta WHERE key='cancel:' || CAST(requests.id AS TEXT))", (req_id,)).fetchone()
                if not row:
                    raise ValueError("Заявку не знайдено.")
                if row["category"].startswith("Відшкодування"):
                    raise ValueError("Для операцій із чеками відкрийте сайт через /site.")
                if row["person_tg_id"] != user["tg_id"]:
                    raise ValueError("Ви не є автором цієї заявки.")
                if row["stage"] != "returned":
                    raise ValueError("Виправляти можна лише заявку на доопрацюванні.")
                new_exec = row["executor"] if executor is None else executor.strip()
                new_desc = row["description"] if description is None else description.strip()
                self.conn.execute(
                    """UPDATE requests
                       SET executor=?, title=?, unit=?, quantity=?, amount_kop=?,
                           stage='new', note='', description=?
                       WHERE id=?""",
                    (new_exec, title, unit, qty, total_kop, new_desc, req_id),
                )
                self.conn.execute("DELETE FROM work_items WHERE request_id=?", (req_id,))
                for pos, w in enumerate(work_items, 1):
                    self.conn.execute(
                        """INSERT INTO work_items(request_id, pos, title, unit, quantity, price_kop)
                           VALUES(?, ?, ?, ?, ?, ?)""",
                        (req_id, pos, w["title"], w["unit"], w["quantity"], w.get("price_kop")),
                    )
                self._add_history_tx(
                    req_id, user["full_name"], user["role"],
                    f"Повторно подано заявку на {fmt_money(total_kop)} · {len(work_items)} поз."
                )
                self._commit()
            except Exception:
                self._rollback()
                raise
            return self.get_request(req_id)  # type: ignore[return-value]

    def approve_request(self, req_id: int, actor: dict[str, Any], approved_kop: int | None, note: str = "") -> dict[str, Any]:
        with self.lock:
            self._begin()
            try:
                row = self.conn.execute("SELECT * FROM requests WHERE id=? AND NOT EXISTS (SELECT 1 FROM meta WHERE key='cancel:' || CAST(requests.id AS TEXT))", (req_id,)).fetchone()
                if not row:
                    raise ValueError("Заявку не знайдено.")
                if row["category"].startswith("Відшкодування"):
                    raise ValueError("Для операцій із чеками відкрийте сайт через /site.")
                if row["stage"] != "new":
                    raise ValueError("Заявка вже оброблена.")
                amt = int(row["amount_kop"]) if approved_kop is None else int(approved_kop)
                if amt <= 0 or amt > int(row["amount_kop"]):
                    raise ValueError(f"Погоджена сума має бути від 0,01 ₴ до {fmt_money(int(row['amount_kop']))}.")
                self.conn.execute(
                    "UPDATE requests SET approved_kop=?, stage='approved', review_at=?, note=? WHERE id=?",
                    (amt, now_utc_iso(), note.strip(), req_id),
                )
                msg = f"Погоджено {fmt_money(amt)}"
                if note.strip():
                    msg += f": {note.strip()}"
                self._add_history_tx(req_id, actor["full_name"], actor["role"], msg)
                self._commit()
            except Exception:
                self._rollback()
                raise
            return self.get_request(req_id)  # type: ignore[return-value]

    def return_request(self, req_id: int, actor: dict[str, Any], note: str) -> dict[str, Any]:
        reason = (note or "").strip()
        if not reason:
            raise ValueError("Вкажіть причину повернення.")
        with self.lock:
            self._begin()
            try:
                row = self.conn.execute("SELECT * FROM requests WHERE id=? AND NOT EXISTS (SELECT 1 FROM meta WHERE key='cancel:' || CAST(requests.id AS TEXT))", (req_id,)).fetchone()
                if not row:
                    raise ValueError("Заявку не знайдено.")
                if row["stage"] != "new":
                    raise ValueError("Заявка вже не перебуває на погодженні.")
                self.conn.execute(
                    "UPDATE requests SET stage='returned', note=?, review_at=? WHERE id=?",
                    (reason, now_utc_iso(), req_id),
                )
                self._add_history_tx(req_id, actor["full_name"], actor["role"], f"Повернуто на доопрацювання: {reason}")
                self._commit()
            except Exception:
                self._rollback()
                raise
            return self.get_request(req_id)  # type: ignore[return-value]

    def add_payment(
        self, req_id: int, actor: dict[str, Any], amount_kop: int, method: str, note: str = "", pay_date: str | None = None
    ) -> dict[str, Any]:
        with self.lock:
            self._begin()
            try:
                row = self.conn.execute("SELECT * FROM requests WHERE id=? AND NOT EXISTS (SELECT 1 FROM meta WHERE key='cancel:' || CAST(requests.id AS TEXT))", (req_id,)).fetchone()
                if not row:
                    raise ValueError("Заявку не знайдено.")
                if row["stage"] != "approved":
                    raise ValueError("Оплачувати можна лише погоджену заявку.")
                paid_kop = int(
                    self.conn.execute(
                        "SELECT COALESCE(SUM(amount_kop), 0) FROM payments WHERE request_id=?", (req_id,)
                    ).fetchone()[0]
                )
                due_kop = int(row["approved_kop"]) - paid_kop
                if due_kop <= 0:
                    raise ValueError("Цю заявку вже повністю оплачено.")
                if amount_kop <= 0 or amount_kop > due_kop:
                    raise ValueError(f"Сума має бути від 0,01 ₴ до {fmt_money(due_kop)}.")
                m = method if method in PAY_METHODS else "Безготівково"
                d = pay_date or today_kyiv()
                self.conn.execute(
                    """INSERT INTO payments(request_id, amount_kop, pay_date, method, note, created_by, created_at)
                       VALUES(?, ?, ?, ?, ?, ?, ?)""",
                    (req_id, amount_kop, d, m, note.strip(), actor["full_name"], now_utc_iso()),
                )
                self._add_history_tx(
                    req_id, actor["full_name"], actor["role"],
                    f"Зафіксовано видачу {fmt_money(amount_kop)} ({m})" + (f": {note.strip()}" if note.strip() else "")
                )
                self._commit()
            except Exception:
                self._rollback()
                raise
            return self.get_request(req_id)  # type: ignore[return-value]

    def add_refund(
        self, req_id: int, actor: dict[str, Any], amount_kop: int, note: str = "", date_str: str | None = None
    ) -> dict[str, Any]:
        with self.lock:
            self._begin()
            try:
                row = self.conn.execute("SELECT * FROM requests WHERE id=? AND NOT EXISTS (SELECT 1 FROM meta WHERE key='cancel:' || CAST(requests.id AS TEXT))", (req_id,)).fetchone()
                if not row:
                    raise ValueError("Заявку не знайдено.")
                if row["category"].startswith("Відшкодування"):
                    raise ValueError("Для операцій із чеками відкрийте сайт через /site.")
                paid_kop = int(
                    self.conn.execute("SELECT COALESCE(SUM(amount_kop), 0) FROM payments WHERE request_id=?", (req_id,)).fetchone()[0]
                )
                acc_kop = int(
                    self.conn.execute(
                        "SELECT COALESCE(SUM(amount_kop), 0) FROM reports WHERE request_id=? AND state='accepted'", (req_id,)
                    ).fetchone()[0]
                )
                pend_kop = int(
                    self.conn.execute(
                        "SELECT COALESCE(SUM(amount_kop), 0) FROM reports WHERE request_id=? AND state='pending'", (req_id,)
                    ).fetchone()[0]
                )
                ref_kop = int(
                    self.conn.execute("SELECT COALESCE(SUM(amount_kop), 0) FROM refunds WHERE request_id=?", (req_id,)).fetchone()[0]
                )
                avail_kop = paid_kop - acc_kop - ref_kop - pend_kop
                if avail_kop <= 0:
                    raise ValueError("За цією заявкою немає вільного залишку для повернення (перевірте звіти на перевірці).")
                if amount_kop <= 0 or amount_kop > avail_kop:
                    raise ValueError(f"Сума повернення має бути від 0,01 ₴ до {fmt_money(avail_kop)}.")
                d = date_str or today_kyiv()
                self.conn.execute(
                    "INSERT INTO refunds(request_id, amount_kop, date, note, created_by) VALUES(?, ?, ?, ?, ?)",
                    (req_id, amount_kop, d, note.strip(), actor["full_name"]),
                )
                self._add_history_tx(
                    req_id, actor["full_name"], actor["role"],
                    f"Повернено кошти {fmt_money(amount_kop)}" + (f": {note.strip()}" if note.strip() else "")
                )
                self._commit()
            except Exception:
                self._rollback()
                raise
            return self.get_request(req_id)  # type: ignore[return-value]

    def create_report(
        self,
        req_id: int,
        actor: dict[str, Any],
        amount_kop: int,
        note: str,
        files: list[dict[str, Any]],
        report_id: str | None = None,
    ) -> tuple[dict[str, Any], str]:
        rep_id = report_id or f"r_{uuid.uuid4().hex[:12]}"
        with self.lock:
            self._begin()
            try:
                row = self.conn.execute("SELECT * FROM requests WHERE id=? AND NOT EXISTS (SELECT 1 FROM meta WHERE key='cancel:' || CAST(requests.id AS TEXT))", (req_id,)).fetchone()
                if not row:
                    raise ValueError("Заявку не знайдено.")
                if row["category"].startswith("Відшкодування"):
                    raise ValueError("Для операцій із чеками відкрийте сайт через /site.")
                if actor["role"] == "foreman" and row["person_tg_id"] != actor["tg_id"]:
                    raise ValueError("Ви не є автором цієї заявки.")
                paid_kop = int(
                    self.conn.execute("SELECT COALESCE(SUM(amount_kop), 0) FROM payments WHERE request_id=?", (req_id,)).fetchone()[0]
                )
                acc_kop = int(
                    self.conn.execute(
                        "SELECT COALESCE(SUM(amount_kop), 0) FROM reports WHERE request_id=? AND state='accepted'", (req_id,)
                    ).fetchone()[0]
                )
                pend_kop = int(
                    self.conn.execute(
                        "SELECT COALESCE(SUM(amount_kop), 0) FROM reports WHERE request_id=? AND state='pending'", (req_id,)
                    ).fetchone()[0]
                )
                ref_kop = int(
                    self.conn.execute("SELECT COALESCE(SUM(amount_kop), 0) FROM refunds WHERE request_id=?", (req_id,)).fetchone()[0]
                )
                avail_kop = row["approved_kop"] - acc_kop - ref_kop - pend_kop
                if avail_kop <= 0:
                    raise ValueError("За цією заявкою зараз немає доступної суми для звітування.")
                if amount_kop <= 0 or amount_kop > avail_kop:
                    raise ValueError(f"Сума звіту має бути від 0,01 ₴ до {fmt_money(avail_kop)}.")
                now = now_utc_iso()
                self.conn.execute(
                    """INSERT INTO reports(id, request_id, amount_kop, date, note, state, review_at, comment, created_by)
                       VALUES(?, ?, ?, ?, ?, 'pending', NULL, '', ?)""",
                    (rep_id, req_id, amount_kop, now, note.strip(), actor["full_name"]),
                )
                for f in files:
                    self.conn.execute(
                        """INSERT INTO attachments(
                             request_id, report_id, tg_file_id, kind, orig_name,
                             local_path, mime_type, size_bytes, created_at
                           ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                        (
                            req_id, rep_id, f.get("tg_file_id", ""), f["kind"], f["orig_name"],
                            f.get("local_path", ""), f.get("mime_type", ""), int(f.get("size_bytes", 0)), now,
                        ),
                    )
                label = f"Подано звіт {fmt_money(amount_kop)}"
                if files:
                    label += f" ({len(files)} файлів)"
                self._add_history_tx(req_id, actor["full_name"], actor["role"], label)
                self._commit()
            except Exception:
                self._rollback()
                raise
            return self.get_request(req_id), rep_id  # type: ignore[return-value]

    def review_report(
        self, req_id: int, report_id: str, actor: dict[str, Any], accept: bool, comment: str = ""
    ) -> dict[str, Any]:
        c = (comment or "").strip()
        if not accept and not c:
            raise ValueError("Вкажіть причину повернення звіту.")
        with self.lock:
            self._begin()
            try:
                rep = self.conn.execute(
                    "SELECT * FROM reports WHERE id=? AND request_id=?", (report_id, req_id)
                ).fetchone()
                if not rep:
                    raise ValueError("Звіт не знайдено.")
                if rep["state"] != "pending":
                    raise ValueError("Цей звіт уже перевірено.")
                new_state = "accepted" if accept else "rejected"
                self.conn.execute(
                    "UPDATE reports SET state=?, review_at=?, comment=? WHERE id=?",
                    (new_state, now_utc_iso(), c, report_id),
                )
                action = (
                    f"{'Погоджено' if accept else 'Повернуто'} звіт {fmt_money(int(rep['amount_kop']))}"
                    + (f": {c}" if c else "")
                )
                self._add_history_tx(req_id, actor["full_name"], actor["role"], action)
                self._commit()
            except Exception:
                self._rollback()
                raise
            return self.get_request(req_id)  # type: ignore[return-value]

    def build_snapshot(self, viewer=None, ids=None) -> dict[str, Any]:
        reqs = self.list_requests(None if viewer and viewer.get("tester") else viewer, ids, archive=True)
        projects = v23.projects(self,viewer or {})
        users = [viewer] if viewer else self.list_users(only_active=False)

        directory_map: dict[str, str] = {}
        for u in users:
            if u["engineer"] in ENGINEERS and u["full_name"].strip():
                directory_map[u["full_name"].strip()] = u["engineer"]
        for r in reqs:
            if r["engineer"] in ENGINEERS and r["person"].strip():
                directory_map.setdefault(r["person"].strip(), r["engineer"])
        directory = [{"name": k, "engineer": v} for k, v in directory_map.items()]

        out_reqs: list[dict[str, Any]] = []
        for r in sorted(reqs, key=lambda x: x["id"], reverse=True):
            req_obj: dict[str, Any] = {
                "id": int(r["id"]),
                "project": str(r["project"]),
                "person": str(r["person"]),
                "own": bool(viewer and viewer.get("tg_id")==r["person_tg_id"]),
                "title": str(r["title"]),
                "category": r["category"],
                "amount": kop_to_float(int(r["amount_kop"])),
                "approved": kop_to_float(int(r["approved_kop"])),
                "stage": r["stage"],
                "created": r["created_at"],
                "due": r["due_date"] or today_kyiv(),
                "note": r["note"] or "",
                "description": r["description"] or "",
                "executor": r["executor"] or "",
                "files": [a["orig_name"] for a in r["attachments"] if not a["report_id"]],
                "review": r["review_at"],
                "workItems": [
                    {
                        "title": str(w["title"]),
                        "unit": str(w["unit"]),
                        "quantity": float(w["quantity"]),
                        "price": kop_to_float(int(w["price_kop"])) if w["price_kop"] is not None else None,
                    }
                    for w in r["work_items"]
                ],
                "payments": [
                    {
                        "amount": kop_to_float(int(p["amount_kop"])),
                        "date": p["pay_date"] if len(p["pay_date"]) > 10 else p["pay_date"] + "T12:00:00Z",
                        "method": p["method"] or "Не вказано",
                        "note": p["note"] or "",
                    }
                    for p in r["payments"]
                ],
                "reports": [
                    {
                        "id": str(rep["id"]),
                        "amount": kop_to_float(int(rep["amount_kop"])),
                        "date": rep["date"],
                        "note": rep["note"] or "",
                        "state": rep["state"],
                        "review": rep["review_at"],
                        "comment": rep["comment"] or "",
                        "files": [a["orig_name"] for a in rep["files"]],
                    }
                    for rep in r["reports"]
                ],
                "refunds": [
                    {
                        "amount": kop_to_float(int(rf["amount_kop"])),
                        "date": rf["date"] if len(rf["date"]) > 10 else rf["date"] + "T12:00:00Z",
                        "note": rf["note"] or "",
                    }
                    for rf in r["refunds"]
                ],
                "history": [
                    {
                        "date": h["date"],
                        "actor": str(h["actor"]),
                        "role": str(h["role"]),
                        "action": str(h["action"]),
                    }
                    for h in r["history"]
                ],
            }
            if r["engineer"] in ENGINEERS:
                req_obj["engineer"] = r["engineer"]
            if r["unit"]:
                req_obj["unit"] = r["unit"]
            if r["quantity"] is not None:
                req_obj["quantity"] = float(r["quantity"])
            v23.enrich(self,req_obj)
            out_reqs.append(req_obj)

        return {
            "format": "budkontrol-demo-backup",
            "version": 1,
            "createdAt": now_utc_iso(),
            "requests": out_reqs,
            "directory": directory,
            "projects": projects,
        }

    def backup_to_disk(self) -> tuple[Path, Path]:
        BACKUPS_DIR.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        json_path = BACKUPS_DIR / f"budkontrol-backup-{stamp}.json"
        db_bak_path = BACKUPS_DIR / f"budkontrol-{stamp}.db"
        snap = self.build_snapshot()

        tmp_json = json_path.with_suffix(".json.tmp")
        tmp_json.write_text(json.dumps(snap, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp_json, json_path)

        tmp_db = db_bak_path.with_suffix(".db.tmp")
        tmp_db.unlink(missing_ok=True)
        with self.lock:
            dest = sqlite3.connect(str(tmp_db))
            try:
                self.conn.backup(dest)
            finally:
                dest.close()
        os.replace(tmp_db, db_bak_path)

        # Ротація старих копій
        for pattern in ("budkontrol-backup-*.json", "budkontrol-*.db"):
            files = sorted(BACKUPS_DIR.glob(pattern))
            for old in files[:-BACKUP_KEEP_COUNT]:
                try:
                    old.unlink()
                except OSError:
                    pass
        return json_path, db_bak_path

    # -- CSV-експорти -------------------------------------------------------

    def build_register_csv(self, user: dict[str, Any] | None = None) -> bytes:
        reqs = self.list_requests(user)
        header = [
            "№ заявки", "Головний інженер", "Прораб", "Виконавець", "Назва об’єкта",
            "Дата заявки", "Позиції робіт", "Сума заявки", "Погоджено", "Отримав",
            "Дата останньої видачі", "Треба отримати", "Відзвітував",
            "Дата погодження останнього звіту", "Повернено", "Треба відзвітувати",
            "Статус", "Коментар ПТО",
        ]
        rows: list[list[Any]] = [header]
        for r in reqs:
            last_pay = fmt_date(r["payments"][-1]["pay_date"]) if r["payments"] else ""
            accepted = [x for x in r["reports"] if x["state"] == "accepted"]
            last_rep = fmt_date(accepted[-1]["review_at"]) if accepted else ""
            works_str = " | ".join(
                f"{w['title']} ({fmt_qty(w['quantity'])} {w['unit']}"
                + (f" × {kop_to_float(w['price_kop']):.2f}" if w["price_kop"] is not None else "")
                + ")"
                for w in r["work_items"]
            )
            rows.append([
                r["id"],
                r["engineer"] or "Не призначено",
                r["person"],
                r["executor"],
                r["project"],
                fmt_date(r["created_at"]),
                works_str,
                f"{kop_to_float(r['amount_kop']):.2f}".replace(".", ","),
                f"{kop_to_float(r['approved_kop']):.2f}".replace(".", ","),
                f"{kop_to_float(r['paid_kop']):.2f}".replace(".", ","),
                last_pay,
                f"{kop_to_float(r['due_kop']):.2f}".replace(".", ",") if r["stage"] == "approved" else "",
                f"{kop_to_float(r['reported_kop']):.2f}".replace(".", ","),
                last_rep,
                f"{kop_to_float(r['refunded_kop']):.2f}".replace(".", ","),
                f"{kop_to_float(r['outstanding_kop']):.2f}".replace(".", ","),
                STATUS_PLAIN[r["status"]],
                r["note"],
            ])
        return make_csv_bytes(rows)

    def build_works_csv(self, user: dict[str, Any] | None = None) -> bytes:
        reqs = self.list_requests(user)
        rows: list[list[Any]] = [[
            "№ заявки", "Об’єкт", "Інженер", "Прораб", "№ позиції",
            "Назва роботи", "Од. виміру", "Кількість", "Ціна за од.", "Сума",
        ]]
        for r in reqs:
            for w in r["work_items"]:
                amt = line_amount_kop(w["quantity"], w["price_kop"])
                rows.append([
                    r["id"], r["project"], r["engineer"] or "Не призначено", r["person"],
                    w["pos"], w["title"], w["unit"],
                    str(w["quantity"]).replace(".", ","),
                    f"{kop_to_float(w['price_kop']):.2f}".replace(".", ",") if w["price_kop"] is not None else "",
                    f"{kop_to_float(amt):.2f}".replace(".", ",") if amt is not None else "",
                ])
        return make_csv_bytes(rows)

    def build_operations_csv(self, kind: str, user: dict[str, Any] | None = None) -> bytes:
        reqs = self.list_requests(user)
        if kind == "issued":
            rows: list[list[Any]] = [["Дата", "№ заявки", "Інженер", "Прораб", "Об’єкт", "Сума", "Спосіб", "Примітка", "Залишок до видачі"]]
            for r in reqs:
                for p in r["payments"]:
                    rows.append([
                        fmt_date(p["pay_date"]), r["id"], r["engineer"] or "Не призначено", r["person"],
                        r["project"], f"{kop_to_float(p['amount_kop']):.2f}".replace(".", ","),
                        p["method"], p["note"], f"{kop_to_float(r['due_kop']):.2f}".replace(".", ","),
                    ])
            return make_csv_bytes(rows)
        if kind == "reported":
            rows = [["Дата звіту", "№ заявки", "Інженер", "Прораб", "Об’єкт", "Сума", "Статус", "Коментар", "Примітка ПТО", "Дата погодження", "Файли"]]
            state_ua = {"pending": "На перевірці", "accepted": "Погоджено", "rejected": "Повернуто"}
            for r in reqs:
                for rep in r["reports"]:
                    rows.append([
                        fmt_date(rep["date"]), r["id"], r["engineer"] or "Не призначено", r["person"],
                        r["project"], f"{kop_to_float(rep['amount_kop']):.2f}".replace(".", ","),
                        state_ua[rep["state"]], rep["note"], rep["comment"],
                        fmt_date(rep["review_at"]), " | ".join(a["orig_name"] for a in rep["files"]),
                    ])
            return make_csv_bytes(rows)
        rows = [["Дата", "№ заявки", "Інженер", "Прораб", "Об’єкт", "Сума повернення", "Примітка"]]
        for r in reqs:
            for rf in r["refunds"]:
                rows.append([
                    fmt_date(rf["date"]), r["id"], r["engineer"] or "Не призначено", r["person"],
                    r["project"], f"{kop_to_float(rf['amount_kop']):.2f}".replace(".", ","), rf["note"],
                ])
        return make_csv_bytes(rows)


# ---------------------------------------------------------------------------
# Telegram Bot API клієнт (без сторонніх бібліотек)
# ---------------------------------------------------------------------------

class TelegramError(RuntimeError):
    def __init__(self, code: int, description: str, retry_after: int | None = None) -> None:
        super().__init__(f"Telegram API {code}: {description}")
        self.code = code
        self.description = description
        self.retry_after = retry_after


class TelegramClient:
    def __init__(self, token: str) -> None:
        self.token = token
        self.api_base = f"https://api.telegram.org/bot{token}"
        self.file_base = f"https://api.telegram.org/file/bot{token}"

    def call(self, method: str, payload: dict[str, Any] | None = None, timeout: int = 40) -> Any:
        url = f"{self.api_base}/{method}"
        data = json.dumps(payload or {}, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json; charset=utf-8"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
        except urllib.error.HTTPError as e:
            raw = e.read()
            try:
                body = json.loads(raw.decode("utf-8", errors="replace"))
            except Exception:
                raise TelegramError(e.code, raw.decode("utf-8", errors="replace")[:300])
            retry = body.get("parameters", {}).get("retry_after")
            raise TelegramError(e.code, body.get("description", str(e)), retry)
        body = json.loads(raw.decode("utf-8"))
        if not body.get("ok"):
            retry = body.get("parameters", {}).get("retry_after")
            raise TelegramError(int(body.get("error_code", 0)), body.get("description", "unknown"), retry)
        return body.get("result")

    def send_multipart(
        self,
        method: str,
        fields: dict[str, Any],
        file_field: str,
        filename: str,
        file_bytes: bytes,
        content_type: str | None = None,
        timeout: int = 60,
    ) -> Any:
        boundary = f"----BudKontrol{uuid.uuid4().hex}"
        chunks: list[bytes] = []
        for k, v in fields.items():
            if v is None:
                continue
            val = json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else str(v)
            chunks.append(
                (
                    f"--{boundary}\r\n"
                    f'Content-Disposition: form-data; name="{k}"\r\n\r\n'
                    f"{val}\r\n"
                ).encode("utf-8")
            )
        ctype = content_type or mimetypes.guess_type(filename)[0] or "application/octet-stream"
        safe_name = sanitize_filename(filename).replace('"', "_")
        chunks.append(
            (
                f"--{boundary}\r\n"
                f'Content-Disposition: form-data; name="{file_field}"; filename="{safe_name}"\r\n'
                f"Content-Type: {ctype}\r\n\r\n"
            ).encode("utf-8")
        )
        chunks.append(file_bytes)
        chunks.append(f"\r\n--{boundary}--\r\n".encode("utf-8"))
        body = b"".join(chunks)

        req = urllib.request.Request(
            f"{self.api_base}/{method}",
            data=body,
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
        except urllib.error.HTTPError as e:
            raw = e.read()
            try:
                parsed = json.loads(raw.decode("utf-8", errors="replace"))
            except Exception:
                raise TelegramError(e.code, raw.decode("utf-8", errors="replace")[:300])
            raise TelegramError(e.code, parsed.get("description", str(e)))
        parsed = json.loads(raw.decode("utf-8"))
        if not parsed.get("ok"):
            raise TelegramError(int(parsed.get("error_code", 0)), parsed.get("description", "unknown"))
        return parsed.get("result")

    def download_file(self, file_id: str, dest_dir: Path, preferred_name: str) -> tuple[str, int, str]:
        info = self.call("getFile", {"file_id": file_id}, timeout=30)
        file_path = info["file_path"]
        file_size = int(info.get("file_size") or 0)
        if file_size > MAX_UPLOAD_MB * 1024 * 1024:
            raise ValueError(f"Файл завеликий (макс. {MAX_UPLOAD_MB} МБ).")
        url = f"{self.file_base}/{urllib.parse.quote(file_path)}"
        with urllib.request.urlopen(url, timeout=60) as resp:
            data = resp.read()
        if len(data) > MAX_UPLOAD_MB * 1024 * 1024:
            raise ValueError(f"Файл завеликий (макс. {MAX_UPLOAD_MB} МБ).")
        dest_dir.mkdir(parents=True, exist_ok=True)
        ext = Path(file_path).suffix
        clean = sanitize_filename(preferred_name, f"attachment{ext or '.bin'}")
        if ext and not clean.lower().endswith(ext.lower()):
            clean = f"{clean}{ext}"
        unique_name = f"{uuid.uuid4().hex[:6]}_{clean}"
        target = dest_dir / unique_name
        target.write_bytes(data)
        rel = str(target.relative_to(UPLOADS_DIR)).replace("\\", "/")
        return rel, len(data), clean


# ---------------------------------------------------------------------------
# Допоміжні функції для клавіатур і карток
# ---------------------------------------------------------------------------

def ikb(rows: list[list[tuple[str, str]]]) -> dict[str, Any]:
    return {
        "inline_keyboard": [
            [{"text": label, "callback_data": cb} for label, cb in row]
            for row in rows
            if row
        ]
    }


def rkb(rows: list[list[str]]) -> dict[str, Any]:
    return {
        "keyboard": [[{"text": label} for label in row] for row in rows],
        "resize_keyboard": True,
        "is_persistent": True,
    }


def menu_for_role(role: str) -> dict[str, Any]:
    if role == "foreman":
        return rkb([
            ["➕ Нова заявка", "📸 Подати звіт"],
            ["📋 Мої заявки", "↩️ Доопрацювати"],
            ["ℹ️ Довідка"],
        ])
    if role == "pto":
        return rkb([
            ["📥 На погодженні", "🧾 Звіти на перевірці"],
            ["📊 Реєстр", "🏗 Об’єкти"],
            ["📤 Експорт CSV", "ℹ️ Довідка"],
        ])
    if role == "accountant":
        return rkb([
            ["💳 До оплати", "↩️ Повернення коштів"],
            ["📊 Реєстр", "📤 Експорт CSV"],
            ["ℹ️ Довідка"],
        ])
    if role in ("engineerS", "engineerO"):
        return rkb([
            ["📊 Заявки команди", "🧾 Звіти"],
            ["🏗 Об’єкти", "📤 Експорт CSV"],
            ["ℹ️ Довідка"],
        ])
    if role == "manager":
        return rkb([
            ["📊 Зведення", "📥 Реєстр"],
            ["👥 Команда й ролі", "🏗 Об’єкти"],
            ["💾 Бекап / JSON", "📤 Експорт CSV"],
        ])
    return {"remove_keyboard": True}


def format_request_card(r: dict[str, Any], *, detailed: bool = True) -> str:
    eng = r["engineer"] or "Не призначено"
    lines = [
        f"<b>Заявка №{r['id']}</b> · {STATUS_LABELS[r['status']]}",
        f"🏗 <b>{esc(r['project'])}</b>",
        f"👷 {esc(r['person'])} · Інженер: {esc(eng)}",
    ]
    if r["executor"]:
        lines.append(f"🤝 Виконавець: {esc(r['executor'])}")
    lines.append(f"📅 Створено: {fmt_date(r['created_at'])} · Оплата до: {fmt_date(r['due_date'])}")
    lines.append(f"💰 Сума заявки: <b>{fmt_money(r['amount_kop'])}</b>")
    if r["stage"] == "approved":
        lines.append(f"✅ Погоджено: <b>{fmt_money(r['approved_kop'])}</b>")
    lines.append("")
    lines.append(f"• Отримав: <b>{fmt_money(r['paid_kop'])}</b>")
    due_str = fmt_money(r["due_kop"]) if r["stage"] == "approved" else "—"
    lines.append(f"• Треба отримати: <b>{due_str}</b>")
    lines.append(f"• Відзвітував: <b>{fmt_money(r['reported_kop'])}</b>")
    if r["pending_kop"] > 0:
        lines.append(f"• На перевірці ПТО: <b>{fmt_money(r['pending_kop'])}</b>")
    if r["refunded_kop"] > 0:
        lines.append(f"• Повернено: <b>{fmt_money(r['refunded_kop'])}</b>")
    lines.append(f"• Треба відзвітувати: <b>{fmt_money(r['outstanding_kop'])}</b>")

    if r["note"]:
        lines.append(f"\n💬 <b>Коментар ПТО:</b> {esc(r['note'])}")
    if detailed and r["description"]:
        lines.append(f"📝 <b>Опис:</b> {esc(r['description'])}")

    if detailed and r["work_items"]:
        lines.append(f"\n<b>Перелік робіт ({len(r['work_items'])} поз.):</b>")
        for w in r["work_items"]:
            amt = line_amount_kop(w["quantity"], w["price_kop"])
            price_part = f" × {fmt_money(w['price_kop'])}" if w["price_kop"] is not None else ""
            amt_part = f" = <b>{fmt_money(amt)}</b>" if amt is not None else ""
            lines.append(
                f"{w['pos']}. {esc(w['title'])} — {fmt_qty(w['quantity'])} {esc(w['unit'])}{price_part}{amt_part}"
            )
    elif not detailed:
        lines.append(f"\n📌 {esc(r['title'])}")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Основна логіка бота
# ---------------------------------------------------------------------------

class BudKontrolBot:
    def __init__(self, db: Database, tg: TelegramClient, admin_pin: str) -> None:
        self.db = db
        self.primary_tester = resolve_tester(db)
        self.tg = tg
        self.admin_pin = admin_pin
        self.stop_event = threading.Event()
        self._last_album_notice: dict[tuple[int, str], float] = {}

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

    def send_document_bytes(self, chat_id: int, filename: str, data: bytes, caption: str = "") -> None:
        try:
            self.tg.send_multipart(
                "sendDocument",
                {"chat_id": chat_id, "caption": caption[:1000]},
                "document",
                filename,
                data,
            )
        except Exception as e:
            log.warning("Не вдалося відправити документ %s: %s", filename, e)
            self.send(chat_id, f"⚠️ Не вдалося надіслати файл <code>{esc(filename)}</code>: {esc(e)}")

    def send_attachment_to(self, chat_id: int, att: dict[str, Any], caption: str = "") -> None:
        # Спочатку пробуємо по tg_file_id (миттєво), якщо ні — з локального диска
        if att.get("tg_file_id"):
            method = "sendPhoto" if att["kind"] == "photo" else "sendDocument"
            key = "photo" if att["kind"] == "photo" else "document"
            try:
                self.tg.call(
                    method,
                    {"chat_id": chat_id, key: att["tg_file_id"], "caption": caption[:1000]},
                    timeout=30,
                )
                return
            except Exception:
                pass
        local_rel = att.get("local_path") or ""
        if local_rel:
            full = (UPLOADS_DIR / local_rel).resolve()
            if full.exists() and str(full).startswith(str(UPLOADS_DIR.resolve())):
                method = "sendPhoto" if att["kind"] == "photo" else "sendDocument"
                key = "photo" if att["kind"] == "photo" else "document"
                try:
                    self.tg.send_multipart(
                        method,
                        {"chat_id": chat_id, "caption": caption[:1000]},
                        key,
                        att["orig_name"],
                        full.read_bytes(),
                    )
                    return
                except Exception as e:
                    log.warning("Помилка повторної відправки файлу %s: %s", full, e)
        self.send(chat_id, f"⚠️ Файл <code>{esc(att.get('orig_name', 'файл'))}</code> недоступний.")

    def send_report_files(self, chat_id: int, req_id: int, rep: dict[str, Any]) -> None:
        files = rep.get("files") or []
        if not files:
            self.send(chat_id, f"До звіту по заявці №{req_id} файли не прикріплено.")
            return
        for idx, att in enumerate(files, 1):
            cap = f"Заявка №{req_id} · Звіт {fmt_money(rep['amount_kop'])} · файл {idx}/{len(files)}"
            self.send_attachment_to(chat_id, att, caption=cap)

    def can_view_request(self, user: dict[str, Any], r: dict[str, Any]) -> bool:
        role = user["role"]
        if role in ("manager", "pto", "accountant"):
            return True
        if role == "foreman":
            return r["person_tg_id"] == user["tg_id"]
        eng = engineer_for_role(role)
        if eng:
            return (r["engineer"] or "") == eng
        return False

    # -- Реєстрація / вхід --------------------------------------------------

    def ensure_admin_if_listed(self, tg_user: dict[str, Any]) -> dict[str, Any] | None:
        tid = int(tg_user["id"])
        username = tg_user.get("username") or ""
        fallback_name = " ".join(
            x for x in (tg_user.get("first_name") or "", tg_user.get("last_name") or "") if x
        ).strip() or username or str(tid)
        existing = self.db.get_user(tid)
        if tid in ADMIN_IDS:
            if not existing or existing["role"] != "manager" or not existing["active"]:
                return self.db.upsert_user(tid, username, existing["full_name"] if existing else fallback_name, "manager", active=1)
        return existing

    def handle_start(self, chat_id: int, tg_user: dict[str, Any], arg: str) -> None:
        tid = int(tg_user["id"])
        username = tg_user.get("username") or ""
        fallback_name = " ".join(
            x for x in (tg_user.get("first_name") or "", tg_user.get("last_name") or "") if x
        ).strip() or username or str(tid)
        self.db.clear_state(tid)

        user = self.ensure_admin_if_listed(tg_user)
        if user and user["active"] and user["role"] not in ("pending", "blocked"):
            eng_txt = f" ({user['engineer']})" if user["role"] == "foreman" and user["engineer"] else ""
            self.send(
                chat_id,
                f"Вітаю, <b>{esc(user['full_name'])}</b>!\n"
                f"Ваша роль: <b>{ROLE_LABELS[user['role']]}{esc(eng_txt)}</b>.\n\n"
                "Оберіть дію на клавіатурі нижче.",
                reply_markup=menu_for_role(user["role"]),
            )
            return

        if user and (user["role"] == "blocked" or not user["active"]):
            self.send(chat_id, "⛔ Доступ до бота вимкнено. Зверніться до керівника.")
            return

        if user and user["role"] == "pending":
            self.send(
                chat_id,
                f"⏳ Ваша заявка на доступ уже очікує підтвердження.\nВаш Telegram ID: <code>{tid}</code>",
            )
            return

        self.send(
            chat_id,
            "<b>БудКонтроль</b> — закрита система заявок, оплат і фотозвітів.\n\n"
            f"Ваш Telegram ID: <code>{tid}</code>\n"
            "Надішліть заявку на доступ, і керівник підтвердить вашу роль.\n\n"
            "<i>Якщо ви власник системи — введіть команду <code>/admin КОД</code> із консолі сервера.</i>",
            reply_markup=ikb([[("🔑 Запросити доступ", "auth:request")]]),
        )

    def handle_admin_claim(self, chat_id: int, tg_user: dict[str, Any], pin: str) -> None:
        tid = int(tg_user["id"])
        if not pin:
            self.send(chat_id, "Використання: <code>/admin КОД</code> (код виведено у вікні запуску бота).")
            return
        if not hmac.compare_digest(pin.strip(), self.admin_pin):
            self.send(chat_id, "❌ Невірний код адміністратора.")
            return
        username = tg_user.get("username") or ""
        existing = self.db.get_user(tid)
        name = existing["full_name"] if existing else (
            " ".join(x for x in (tg_user.get("first_name") or "", tg_user.get("last_name") or "") if x).strip()
            or username or "Керівник"
        )
        self.db.clear_state(tid)
        self.db.upsert_user(tid, username, name, "manager", active=1)
        self.send(
            chat_id,
            f"✅ Вас призначено <b>Керівником</b> ({esc(name)}).\n"
            "Тепер ви можете підтверджувати інших працівників у меню «👥 Команда й ролі».\n",
            reply_markup=menu_for_role("manager"),
        )

    # -- Обробка вхідних Update --------------------------------------------

    def process_update(self, upd: dict[str, Any]) -> None:
        if "callback_query" in upd:
            self.handle_callback(upd["callback_query"])
        elif "message" in upd:
            self.handle_message(upd["message"])

    def training_user(self, tid):
        uid = str(tid)
        names = {**TRAINING_ACCOUNTS, **OFFICE_ADMINS}
        if uid != self.primary_tester and uid not in names:
            return None
        account = self.db.get_user(tid)
        if account and (not account["active"] or account["role"] == "blocked"):
            return None
        if uid not in names and (not account or account["role"] == "pending"):
            return None
        return dict(tg_id=tid, full_name=account["full_name"] if account else names[uid],
                    role="foreman", engineer="Саша")

    def training_menu(self, user, action="list", number=0, draft="", live=False):
        tid = user["tg_id"]
        admin = is_office_admin(tid, self.primary_tester)
        if live and (not admin or draft):
            return
        db = self.db if live else self.db.training_db()
        prefix = "office" if live else "training"
        label = "🟥 <b>ТЕСТ</b> ▧ "
        back = ikb([[("🟥 Усі тестові заявки","training:list:0")]])
        if live:
            label = "🔵 <b>РОБОЧА · ЛИШЕ ПЕРЕГЛЯД</b> "
            back = ikb([[("Робочі заявки","office:list:0")]])
        if draft:
            try:
                project, title, raw = [v.strip() for v in draft.split("|")]
                if not project or not title or max(len(project),len(title))>120:
                    raise ValueError
                price = parse_money_kop(raw)
            except (ValueError, ArithmeticError):
                self.send(tid,label+"Приклад: <code>/test Об’єкт | Штукатурка | 1500</code>",reply_markup=back)
                return
            req = db.create_request(user, project, user["full_name"], [dict(title=title,unit="посл.",quantity=1,price_kop=price)])
            action, number = "open", req["id"]
        if action == "open":
            req = db.get_request(number)
            if req:
                card = format_request_card(req)
                if len(card)>3700:
                    card = esc(re.sub("<[^>]+>", "", card)[:700])+"…"
                self.send(tid,label+card,reply_markup=back)
                return
        with db.lock:
            count = db.conn.execute("SELECT COUNT(*) FROM requests WHERE NOT EXISTS (SELECT 1 FROM meta WHERE key='cancel:' || CAST(requests.id AS TEXT))").fetchone()[0]
            last = max(0,(count-1)//8)
            page = min(number,last)
            items = db.conn.execute("SELECT id,person,title,amount_kop FROM requests WHERE NOT EXISTS (SELECT 1 FROM meta WHERE key='cancel:' || CAST(requests.id AS TEXT)) ORDER BY id DESC LIMIT 8 OFFSET ?", (page*8,)).fetchall()
        rows = [[(("🔵" if live else "🟥")+f" №{r['id']} · {r['person'][:16]} · {r['title'][:19]} · {fmt_money(r['amount_kop'])}",f"{prefix}:open:{r['id']}")] for r in items]
        nav = []
        if page: nav.append(("←", f"{prefix}:list:{page-1}"))
        nav.append(("Оновити",f"{prefix}:list:{page}"))
        if page<last: nav.append(("→",f"{prefix}:list:{page+1}"))
        rows.append(nav)
        if admin:
            rows.append([("🟥 Тестові заявки","training:list:0") if live else ("🔵 Робочі заявки","office:list:0")])
        hint = "" if live else "\nНова тестова заявка: <code>/test Об’єкт | Робота | 1500</code>"
        self.send(tid,label+f"Заявки · {count} · {page+1}/{last+1}{hint}\nВхід на сайт: /site",reply_markup=ikb(rows))

    def handle_message(self, msg: dict[str, Any]) -> None:
        chat = msg.get("chat") or {}
        if chat.get("type") != "private":
            return  # Працюємо в особистих повідомленнях із ботом
        tg_user = msg.get("from") or {}
        if not tg_user.get("id"):
            return
        tid = int(tg_user["id"])
        chat_id = int(chat["id"])
        text = (msg.get("text") or "").strip()

        if text in ("/test","/start") or text.startswith("/test "):
            tester = self.training_user(tid)
            if tester:
                self.training_menu(tester, draft=text[6:].strip() if text.startswith("/test ") else "")
                if text != "/start" or not self.db.get_user(tid):
                    return
            elif text != "/start":
                self.send(chat_id,"Тестовий доступ відсутній.")
                return
        if text == "/site" and (str(tid) in TRAINING_ACCOUNTS or str(tid) in OFFICE_ADMINS):
            account = self.db.get_user(tid)
            if not account or (account["active"] and account["role"] != "blocked"):
                self.send(chat_id, "Вхід на сайт · код на 5 хвилин. Нікому не передавайте його.\n<code>"+self.db.web_token(tid)+"</code>")
                return
        if text.startswith("/start"):
            parts = text.split(maxsplit=1)
            self.handle_start(chat_id, tg_user, parts[1] if len(parts) > 1 else "")
            return
        if text.startswith("/admin"):
            parts = text.split(maxsplit=1)
            self.handle_admin_claim(chat_id, tg_user, parts[1] if len(parts) > 1 else "")
            return
        if text == "/cancel":
            self.db.clear_state(tid)
            u = self.db.get_user(tid)
            self.send(
                chat_id,
                "Дію скасовано.",
                reply_markup=menu_for_role(u["role"]) if u and u["active"] else None,
            )
            return

        user = self.ensure_admin_if_listed(tg_user)
        state = self.db.get_state(tid)

        # Подача імені під час запиту доступу (коли користувача ще немає в базі)
        if state and state["flow"] == "auth" and state["step"] == "name":
            self._handle_auth_name(chat_id, tg_user, state["data"], text)
            return

        if not user or not user["active"] or user["role"] in ("pending", "blocked"):
            self.handle_start(chat_id, tg_user, "")
            return

        role = user["role"]

        if text == "/app":
            url=os.getenv("WEBAPP_URL","").strip()
            if not url.startswith("https://"):
                self.send(chat_id,"Потрібно налаштувати WEBAPP_URL на сервері.")
                return
            self.send(chat_id,"БудКонтроль",reply_markup={"inline_keyboard":[[{"text":"Відкрити Mini App","web_app":{"url":url}}]]})
            return
        if text == "/site":
            self.send(chat_id, "Вхід на сайт БудКонтроль · одноразовий код на 5 хвилин. Нікому не передавайте його.\n<code>"+self.db.web_token(tid)+"</code>")
            return
        # Команди
        if text == "/id":
            self.send(chat_id, f"Ваш Telegram ID: <code>{tid}</code>")
            return
        if text.startswith("/r") and text[2:].isdigit():
            rid = int(text[2:])
            self.show_request_detail(chat_id, user, rid)
            return
        if text.startswith("/find "):
            self.show_search(chat_id, user, text[6:].strip())
            return

        # Головні кнопки меню (завжди мають пріоритет і скидають чернетку, якщо це не завантаження фото)
        if text in (
            "➕ Нова заявка", "📸 Подати звіт", "📋 Мої заявки", "↩️ Доопрацювати",
            "📥 На погодженні", "🧾 Звіти на перевірці", "🧾 Звіти", "📊 Реєстр", "📥 Реєстр",
            "📊 Заявки команди", "📊 Зведення", "🏗 Об’єкти", "📤 Експорт CSV",
            "💳 До оплати", "↩️ Повернення коштів", "👥 Команда й ролі",
            "💾 Бекап / JSON", "ℹ️ Довідка",
        ):
            self.db.clear_state(tid)
            self.handle_menu_button(chat_id, user, text)
            return

        # Якщо триває багатоетапний сценарій (FSM)
        if state:
            self.handle_state_input(chat_id, user, state, msg)
            return

        # Якщо ввели просто номер заявки (наприклад "1045" або "№1045")
        rid = parse_req_id(text)
        if rid is not None:
            self.show_request_detail(chat_id, user, rid)
            return

        # Інакше — пошук за текстом, якщо це не команда
        if text and not text.startswith("/"):
            self.show_search(chat_id, user, text)
        else:
            self.show_help(chat_id, user)

    def _handle_auth_name(self, chat_id: int, tg_user: dict[str, Any], data: dict[str, Any], text: str) -> None:
        name = re.sub(r"\s+", " ", (text or "").strip())
        if len(name) < 2 or len(name) > 90:
            self.send(chat_id, "Введіть ваше ПІБ (від 2 до 90 символів).")
            return
        tid = int(tg_user["id"])
        req_role = data.get("requested_role", "foreman")
        username = tg_user.get("username") or ""
        self.db.upsert_user(tid, username, name, "pending", requested_role=req_role, active=1)
        self.db.clear_state(tid)
        self.send(
            chat_id,
            f"✅ Запит надіслано!\nІм’я: <b>{esc(name)}</b>\n"
            f"Бажана роль: <b>{ROLE_LABELS.get(req_role, req_role)}</b>\n\n"
            "Очікуйте підтвердження керівника.",
        )
        managers = self.db.notify_targets({"manager"})
        if not managers:
            log.warning("Запит доступу до призначення керівника")
            return
        card = (
            f"🔔 <b>Новий запит на доступ</b>\n"
            f"👤 {esc(name)}" + (f" (@{esc(username)})" if username else "") + "\n"
            f"🆔 <code>{tid}</code>\n"
            f"Бажана роль: <b>{ROLE_LABELS.get(req_role, req_role)}</b>"
        )
        kb = ikb([
            [("👷 Прораб · Саша", f"usr:set:{tid}:foreman:S"), ("👷 Прораб · Олег", f"usr:set:{tid}:foreman:O")],
            [("📋 ПТО", f"usr:set:{tid}:pto:-"), ("💳 Бухгалтерія", f"usr:set:{tid}:accountant:-")],
            [("🧭 Інженер Саша", f"usr:set:{tid}:engineerS:S"), ("🧭 Інженер Олег", f"usr:set:{tid}:engineerO:O")],
            [("👑 Керівник", f"usr:set:{tid}:manager:-"), ("❌ Відхилити", f"usr:block:{tid}")],
        ])
        self.broadcast(managers, card, reply_markup=kb)

    def handle_menu_button(self, chat_id: int, user: dict[str, Any], text: str) -> None:
        role = user["role"]
        if text == "ℹ️ Довідка":
            self.show_help(chat_id, user)
        elif text == "➕ Нова заявка" and role == "foreman":
            self.start_new_request(chat_id, user)
        elif text == "📸 Подати звіт" and role == "foreman":
            self.start_report_select(chat_id, user)
        elif text == "📋 Мої заявки" and role == "foreman":
            self.show_registry(chat_id, user, title="Мої заявки")
        elif text == "↩️ Доопрацювати" and role == "foreman":
            reqs = [r for r in self.db.list_requests(user) if r["stage"] == "returned"]
            self.show_req_list(chat_id, reqs, "Заявки на доопрацюванні", "Немає заявок для виправлення ✅")
        elif text == "📥 На погодженні" and role == "pto":
            reqs = [r for r in self.db.list_requests(user) if r["stage"] == "new"]
            self.show_req_list(chat_id, reqs, "Черга погодження ПТО", "Нових заявок немає ✅", inline_mode="pto")
        elif text in ("🧾 Звіти на перевірці", "🧾 Звіти"):
            self.show_pending_reports(chat_id, user)
        elif text in ("📊 Реєстр", "📥 Реєстр", "📊 Заявки команди"):
            self.show_registry(chat_id, user, title="Реєстр заявок")
        elif text == "📊 Зведення" and role == "manager":
            self.show_dashboard(chat_id, user)
        elif text == "💳 До оплати" and role == "accountant":
            self.show_payments_queue(chat_id, user)
        elif text == "↩️ Повернення коштів" and role == "accountant":
            self.show_refunds_queue(chat_id, user)
        elif text == "🏗 Об’єкти":
            self.show_projects(chat_id, user)
        elif text == "👥 Команда й ролі" and role == "manager":
            self.show_team(chat_id, user)
        elif text == "📤 Експорт CSV" and role in ("pto", "accountant", "manager", "engineerS", "engineerO"):
            self.show_export_menu(chat_id, user)
        elif text == "💾 Бекап / JSON" and role == "manager":
            self.show_backup_menu(chat_id, user)
        else:
            self.show_help(chat_id, user)

    def show_help(self, chat_id: int, user: dict[str, Any]) -> None:
        role = user["role"]
        lines = [
            f"<b>БудКонтроль</b> · {ROLE_LABELS[role]}",
            "",
            "• Введіть номер заявки (напр. <code>1045</code>), щоб миттєво відкрити картку.",
            "• Або введіть частину назви об’єкта, прізвища чи роботи для пошуку.",
            "• <code>/cancel</code> — скасувати поточну форму.",
            "• <code>/id</code> — показати ваш Telegram ID.",
        ]
        if role == "foreman":
            lines.append("\n<b>Як здати фотозвіт:</b> натисніть «📸 Подати звіт», оберіть заявку, вкажіть суму і надішліть 1 або кілька фото чеків чи актів (PDF також підтримується).")
        self.send(chat_id, "\n".join(lines), reply_markup=menu_for_role(role))

    # -- Дашборд, реєстр, пошук --------------------------------------------

    def show_dashboard(self, chat_id: int, user: dict[str, Any]) -> None:
        reqs = self.db.list_requests(user)
        paid = sum(r["paid_kop"] for r in reqs)
        due = sum(r["due_kop"] for r in reqs if r["stage"] == "approved")
        rep = sum(r["reported_kop"] for r in reqs)
        ref = sum(r["refunded_kop"] for r in reqs)
        out = sum(r["outstanding_kop"] for r in reqs)
        cnt_new = sum(1 for r in reqs if r["stage"] == "new")
        cnt_ret = sum(1 for r in reqs if r["stage"] == "returned")
        cnt_pend_rep = sum(1 for r in reqs for p in r["reports"] if p["state"] == "pending")
        cnt_closed = sum(1 for r in reqs if r["status"] == "closed")

        lines = [
            f"<b>📊 Зведення БудКонтроль</b> ({len(reqs)} заявок)",
            "",
            f"🟢 Отримав: <b>{fmt_money(paid)}</b>",
            f"🟠 Треба отримати: <b>{fmt_money(due)}</b>",
            f"🟣 Відзвітував: <b>{fmt_money(rep)}</b>",
            f"↩️ Повернено: <b>{fmt_money(ref)}</b>",
            f"🔵 Треба відзвітувати: <b>{fmt_money(out)}</b>",
            "",
            f"• На погодженні: <b>{cnt_new}</b>",
            f"• На доопрацюванні: <b>{cnt_ret}</b>",
            f"• Звітів на перевірці: <b>{cnt_pend_rep}</b>",
            f"• Закритих заявок: <b>{cnt_closed}</b>",
            "",
            "<b>По об’єктах:</b>",
        ]
        by_proj: dict[str, tuple[int, int, int]] = {}
        for r in reqs:
            c, p, o = by_proj.get(r["project"], (0, 0, 0))
            by_proj[r["project"]] = (c + 1, p + r["paid_kop"], o + r["outstanding_kop"])
        if by_proj:
            for name, (c, p, o) in by_proj.items():
                lines.append(f"• {esc(name)}: {c} шт. · видано {fmt_money(p)} · борг {fmt_money(o)}")
        else:
            lines.append("Заявок ще немає.")
        self.send(chat_id, "\n".join(lines))

    def show_registry(self, chat_id: int, user: dict[str, Any], title: str) -> None:
        reqs = self.db.list_requests(user)
        if not reqs:
            self.send(chat_id, "Заявок поки немає.")
            return
        kb_rows = [
            [("Усі", "reg:all"), ("На погодженні", "reg:new"), ("До оплати", "reg:pay")],
            [("Під звітом", "reg:out"), ("Звіти", "reg:rep"), ("Закриті", "reg:closed")],
        ]
        paid = sum(r["paid_kop"] for r in reqs)
        due = sum(r["due_kop"] for r in reqs if r["stage"] == "approved")
        out = sum(r["outstanding_kop"] for r in reqs)
        lines = [
            f"<b>{esc(title)}</b> ({len(reqs)} шт.)",
            f"Отримано: <b>{fmt_money(paid)}</b> · До видачі: <b>{fmt_money(due)}</b> · Під звітом: <b>{fmt_money(out)}</b>",
            "",
        ]
        btn_rows: list[list[tuple[str, str]]] = []
        for r in reqs[:15]:
            lines.append(
                f"• <b>№{r['id']}</b> {STATUS_LABELS[r['status']]} — {esc(r['project'])}\n"
                f"  {esc(r['person'])} · {esc(r['title'])} · <b>{fmt_money(r['amount_kop'])}</b>"
            )
            btn_rows.append([(f"№{r['id']} · {r['project'][:22]}", f"req:view:{r['id']}")])
        if len(reqs) > 15:
            lines.append(f"\n<i>Показано перші 15 із {len(reqs)}. Використайте фільтр або введіть номер заявки.</i>")
        kb_rows.extend(btn_rows[:10])
        self.send(chat_id, "\n".join(lines), reply_markup=ikb(kb_rows))

    def show_filtered_registry(self, chat_id: int, user: dict[str, Any], flt: str) -> None:
        all_reqs = self.db.list_requests(user)
        if flt == "new":
            reqs = [r for r in all_reqs if r["stage"] == "new"]
            title = "На погодженні"
        elif flt == "pay":
            reqs = [r for r in all_reqs if r["stage"] == "approved" and r["due_kop"] > 0]
            title = "Очікують оплати"
        elif flt == "out":
            reqs = [r for r in all_reqs if r["outstanding_kop"] > 0]
            title = "Залишок під звітом"
        elif flt == "rep":
            reqs = [r for r in all_reqs if r["pending_kop"] > 0]
            title = "Звіти на перевірці"
        elif flt == "closed":
            reqs = [r for r in all_reqs if r["status"] == "closed"]
            title = "Закриті заявки"
        else:
            reqs = all_reqs
            title = "Усі заявки"
        self.show_req_list(chat_id, reqs, title, "За вибраним фільтром заявок немає.")

    def show_search(self, chat_id: int, user: dict[str, Any], query: str) -> None:
        q = norm_uk(query)
        reqs = []
        for r in self.db.list_requests(user):
            hay = " ".join([
                str(r["id"]), r["project"], r["person"], r["executor"],
                r["title"], r["description"], r["note"],
                " ".join(w["title"] for w in r["work_items"]),
            ])
            if q in norm_uk(hay):
                reqs.append(r)
        self.show_req_list(chat_id, reqs, f"Пошук: «{query}»", "Нічого не знайдено.")

    def show_req_list(
        self,
        chat_id: int,
        reqs: list[dict[str, Any]],
        title: str,
        empty_text: str,
        inline_mode: str = "view",
    ) -> None:
        if not reqs:
            self.send(chat_id, empty_text)
            return
        self.send(chat_id, f"<b>{esc(title)}</b> ({len(reqs)} шт.):")
        for r in reqs[:12]:
            btns: list[list[tuple[str, str]]] = []
            if inline_mode == "pto" and r["stage"] == "new":
                btns.append([
                    (f"✅ Погодити {fmt_money(r['amount_kop'])}", f"pto:okfull:{r['id']}"),
                ])
                btns.append([
                    ("✏️ Інша сума", f"pto:okpart:{r['id']}"),
                    ("↩️ Повернути", f"pto:ret:{r['id']}"),
                ])
            btns.append([("🔎 Деталі", f"req:view:{r['id']}")])
            self.send(chat_id, format_request_card(r, detailed=(inline_mode == "pto")), reply_markup=ikb(btns))
        if len(reqs) > 12:
            self.send(chat_id, f"<i>Показано перші 12 із {len(reqs)}. Введіть номер заявки або використайте «📤 Експорт CSV».</i>")

    def show_request_detail(self, chat_id: int, user: dict[str, Any], req_id: int) -> None:
        r = self.db.get_request(req_id)
        if not r or not self.can_view_request(user, r):
            self.send(chat_id, f"Заявку №{req_id} не знайдено або немає доступу.")
            return
        role = user["role"]
        rows: list[list[tuple[str, str]]] = []
        if role == "foreman" and r["person_tg_id"] == user["tg_id"]:
            if r["stage"] == "returned":
                rows.append([("✏️ Виправити заявку", f"req:edit:{r['id']}")])
            if r["available_kop"] > 0:
                rows.append([("📸 Подати звіт", f"rep:new:{r['id']}")])
        if role == "pto" and r["stage"] == "new":
            rows.append([(f"✅ Погодити {fmt_money(r['amount_kop'])}", f"pto:okfull:{r['id']}")])
            rows.append([
                ("✏️ Інша сума", f"pto:okpart:{r['id']}"),
                ("↩️ Повернути", f"pto:ret:{r['id']}"),
            ])
        if role == "accountant" and r["stage"] == "approved" and r["due_kop"] > 0:
            rows.append([
                (f"💵 Оплатити {fmt_money(r['due_kop'])}", f"pay:full:{r['id']}"),
                ("✏️ Частково", f"pay:part:{r['id']}"),
            ])
        if role == "accountant" and r["refundable_kop"] > 0:
            rows.append([("↩️ Записати повернення", f"ref:new:{r['id']}")])
        if r["payments"] or r["reports"] or r["refunds"]:
            rows.append([("🧾 Оплати / звіти / фото", f"req:ops:{r['id']}")])
        if r["history"]:
            rows.append([("🕓 Історія", f"req:hist:{r['id']}")])
        self.send(chat_id, format_request_card(r, detailed=True), reply_markup=ikb(rows) if rows else None)

    def show_request_ops(self, chat_id: int, user: dict[str, Any], req_id: int) -> None:
        r = self.db.get_request(req_id)
        if not r or not self.can_view_request(user, r):
            self.send(chat_id, "Заявку не знайдено.")
            return
        lines = [f"<b>Операції по заявці №{r['id']}</b>"]
        if r["payments"]:
            lines.append("\n<b>Видачі коштів:</b>")
            for p in r["payments"]:
                lines.append(f"• {fmt_date(p['pay_date'])}: <b>{fmt_money(p['amount_kop'])}</b> ({esc(p['method'])}) {esc(p['note'])}")
        if r["refunds"]:
            lines.append("\n<b>Повернення коштів:</b>")
            for rf in r["refunds"]:
                lines.append(f"• {fmt_date(rf['date'])}: <b>{fmt_money(rf['amount_kop'])}</b> {esc(rf['note'])}")
        btn_rows: list[list[tuple[str, str]]] = []
        if r["reports"]:
            lines.append("\n<b>Звіти:</b>")
            st_map = {"pending": "🟣 На перевірці", "accepted": "🟢 Погоджено", "rejected": "🔴 Повернуто"}
            for rep in r["reports"]:
                fcnt = len(rep["files"])
                lines.append(
                    f"• {fmt_date(rep['date'])}: <b>{fmt_money(rep['amount_kop'])}</b> · {st_map[rep['state']]}"
                    + (f" · {fcnt} файлів" if fcnt else "")
                )
                if rep["note"]:
                    lines.append(f"  <i>{esc(rep['note'])}</i>")
                if rep["comment"]:
                    lines.append(f"  ПТО: {esc(rep['comment'])}")
                if fcnt:
                    btn_rows.append([(f"📎 Фото звіту ({fmt_money(rep['amount_kop'])})", f"rep:files:{r['id']}:{rep['id']}")])
                if user["role"] == "pto" and rep["state"] == "pending":
                    btn_rows.append([
                        (f"✅ Погодити {fmt_money(rep['amount_kop'])}", f"rep:ok:{r['id']}:{rep['id']}"),
                        ("↩️ Повернути", f"rep:ret:{r['id']}:{rep['id']}"),
                    ])
        self.send(chat_id, "\n".join(lines), reply_markup=ikb(btn_rows) if btn_rows else None)

    def show_request_history(self, chat_id: int, user: dict[str, Any], req_id: int) -> None:
        r = self.db.get_request(req_id)
        if not r or not self.can_view_request(user, r):
            self.send(chat_id, "Заявку не знайдено.")
            return
        lines = [f"<b>Історія заявки №{r['id']}</b>", ""]
        for h in r["history"]:
            lines.append(f"• {fmt_time(h['date'])} — <b>{esc(h['actor'])}</b> ({esc(h['role'])})\n  {esc(h['action'])}")
        self.send(chat_id, "\n".join(lines))

    # -- Бухгалтерія: оплати та повернення ----------------------------------

    def show_payments_queue(self, chat_id: int, user: dict[str, Any]) -> None:
        reqs = [r for r in self.db.list_requests(user) if r["stage"] == "approved" and r["due_kop"] > 0]
        if not reqs:
            self.send(chat_id, "Немає погоджених заявок до оплати ✅")
            return
        total_due = sum(r["due_kop"] for r in reqs)
        summary = [f"<b>💳 Черга на видачу</b> — всього <b>{fmt_money(total_due)}</b> ({len(reqs)} заявок)"]
        for eng in (*ENGINEERS, ""):
            grp = [r for r in reqs if (r["engineer"] or "") == eng]
            if not grp:
                continue
            label = eng or "Не призначено"
            summary.append(f"\n<b>Інженер: {esc(label)}</b> — {fmt_money(sum(r['due_kop'] for r in grp))}")
            people: dict[str, int] = {}
            for r in grp:
                people[r["person"]] = people.get(r["person"], 0) + r["due_kop"]
            for p_name, p_sum in people.items():
                summary.append(f"  • {esc(p_name)}: <b>{fmt_money(p_sum)}</b>")
        self.send(chat_id, "\n".join(summary))

        for r in reqs[:12]:
            appr_note = f" (заявка {fmt_money(r['amount_kop'])})" if r["approved_kop"] != r["amount_kop"] else ""
            card = (
                f"<b>№{r['id']}</b> · {esc(r['project'])}\n"
                f"👷 {esc(r['person'])} · Інженер: {esc(r['engineer'] or 'Не призначено')}\n"
                f"📌 {esc(r['title'])}\n"
                f"Погоджено: <b>{fmt_money(r['approved_kop'])}</b>{appr_note} · Отримав: {fmt_money(r['paid_kop'])}\n"
                f"🟠 Треба отримати: <b>{fmt_money(r['due_kop'])}</b>"
            )
            kb = ikb([
                [(f"💵 Оплатити {fmt_money(r['due_kop'])}", f"pay:full:{r['id']}"), ("✏️ Частково", f"pay:part:{r['id']}")],
                [("🔎 Деталі", f"req:view:{r['id']}")],
            ])
            self.send(chat_id, card, reply_markup=kb)

    def show_refunds_queue(self, chat_id: int, user: dict[str, Any]) -> None:
        reqs = [r for r in self.db.list_requests(user) if r["refundable_kop"] > 0]
        if not reqs:
            self.send(chat_id, "Немає заявок із вільним залишком для повернення коштів.")
            return
        self.send(chat_id, f"<b>↩️ Повернення невикористаних коштів</b> ({len(reqs)} заявок):")
        for r in reqs[:12]:
            card = (
                f"<b>№{r['id']}</b> · {esc(r['project'])}\n"
                f"👷 {esc(r['person'])} · Отримав: {fmt_money(r['paid_kop'])} · Відзвітував: {fmt_money(r['reported_kop'])}\n"
                f"Доступно до повернення: <b>{fmt_money(r['refundable_kop'])}</b>"
            )
            self.send(chat_id, card, reply_markup=ikb([[("↩️ Записати повернення", f"ref:new:{r['id']}"), ("🔎 Деталі", f"req:view:{r['id']}")]]))

    # -- ПТО / інженер: звіти на перевірці ----------------------------------

    def show_pending_reports(self, chat_id: int, user: dict[str, Any]) -> None:
        reqs = self.db.list_requests(user)
        found: list[tuple[dict[str, Any], dict[str, Any]]] = []
        for r in reqs:
            for rep in r["reports"]:
                if rep["state"] == "pending":
                    found.append((r, rep))
        if not found:
            self.send(chat_id, "Звітів на перевірці немає ✅")
            return
        self.send(chat_id, f"<b>🧾 Звіти на перевірці</b> ({len(found)} шт.):")
        for r, rep in found[:12]:
            fcnt = len(rep["files"])
            card = (
                f"<b>Звіт по заявці №{r['id']}</b> · {esc(r['project'])}\n"
                f"👷 {esc(r['person'])} · Інженер: {esc(r['engineer'] or 'Не призначено')}\n"
                f"💰 Сума звіту: <b>{fmt_money(rep['amount_kop'])}</b> (отримано {fmt_money(r['paid_kop'])}, залишок {fmt_money(r['outstanding_kop'])})\n"
                f"📅 Подано: {fmt_time(rep['date'])}\n"
                f"📝 {esc(rep['note'] or 'Без коментаря')}\n"
                f"📎 Файлів: <b>{fcnt}</b>"
            )
            rows: list[list[tuple[str, str]]] = []
            if fcnt:
                rows.append([(f"📎 Показати фото / файли ({fcnt})", f"rep:files:{r['id']}:{rep['id']}")])
            if user["role"] == "pto":
                rows.append([
                    ("✅ Погодити звіт", f"rep:ok:{r['id']}:{rep['id']}"),
                    ("↩️ Повернути звіт", f"rep:ret:{r['id']}:{rep['id']}"),
                ])
            rows.append([("🔎 Деталі заявки", f"req:view:{r['id']}")])
            self.send(chat_id, card, reply_markup=ikb(rows))

    # -- Об’єкти, команда, експорт, бекапи ----------------------------------

    def show_projects(self, chat_id: int, user: dict[str, Any]) -> None:
        projects = [x for x in self.db.list_projects() if v23.allowed(self.db,x["name"],user)]
        reqs = self.db.list_requests(user)
        lines = [f"<b>🏗 Об’єкти будівництва</b> ({len(projects)} шт.)", ""]
        for i, p in enumerate(projects, 1):
            p_reqs = [r for r in reqs if r["project"] == p["name"]]
            paid = sum(r["paid_kop"] for r in p_reqs)
            lines.append(f"{i}. <b>{esc(p['name'])}</b> — {len(p_reqs)} заявок · видано {fmt_money(paid)}")
        can_add = user["role"] in ("manager", "pto", "engineerS", "engineerO")
        kb = ikb([[("➕ Додати об’єкт", "proj:add")]]) if can_add else None
        self.send(chat_id, "\n".join(lines), reply_markup=kb)

    def show_team(self, chat_id: int, user: dict[str, Any]) -> None:
        users = self.db.list_users(only_active=False)
        pending = [u for u in users if u["role"] == "pending" and u["active"]]
        active = [u for u in users if u["role"] not in ("pending", "blocked") and u["active"]]
        blocked = [u for u in users if u["role"] == "blocked" or not u["active"]]

        lines = [f"<b>👥 Команда й ролі</b> ({len(active)} активних)"]
        if pending:
            lines.append(f"\n<b>⏳ Очікують доступу ({len(pending)}):</b>")
            for u in pending:
                lines.append(f"• {esc(u['full_name'])} (<code>{u['tg_id']}</code>) — хоче: {ROLE_LABELS.get(u['requested_role'], u['requested_role'])}")
        lines.append("\n<b>Активні:</b>")
        rows: list[list[tuple[str, str]]] = []
        for u in active:
            eng = f" · {u['engineer']}" if u["engineer"] else ""
            lines.append(f"• <b>{esc(u['full_name'])}</b> — {ROLE_LABELS.get(u['role'], u['role'])}{esc(eng)}")
            rows.append([(f"⚙️ {u['full_name'][:24]}", f"usr:manage:{u['tg_id']}")])
        if blocked:
            lines.append(f"\n<i>Заблоковано: {len(blocked)}</i>")
        self.send(chat_id, "\n".join(lines))
        for u in pending:
            kb = ikb([
                [("👷 Прораб · Саша", f"usr:set:{u['tg_id']}:foreman:S"), ("👷 Прораб · Олег", f"usr:set:{u['tg_id']}:foreman:O")],
                [("📋 ПТО", f"usr:set:{u['tg_id']}:pto:-"), ("💳 Бухгалтерія", f"usr:set:{u['tg_id']}:accountant:-")],
                [("🧭 Інж. Саша", f"usr:set:{u['tg_id']}:engineerS:S"), ("🧭 Інж. Олег", f"usr:set:{u['tg_id']}:engineerO:O")],
                [("👑 Керівник", f"usr:set:{u['tg_id']}:manager:-"), ("❌ Відхилити", f"usr:block:{u['tg_id']}")],
            ])
            self.send(chat_id, f"Запит від <b>{esc(u['full_name'])}</b> (<code>{u['tg_id']}</code>):", reply_markup=kb)
        if rows:
            self.send(chat_id, "Натисніть на працівника, щоб змінити роль або інженера:", reply_markup=ikb(rows[:20]))

    def show_export_menu(self, chat_id: int, user: dict[str, Any]) -> None:
        self.send(
            chat_id,
            "<b>📤 Експорт CSV для Excel</b>\nОберіть потрібний реєстр:",
            reply_markup=ikb([
                [("📋 Реєстр заявок", "exp:register"), ("📝 Детально роботи", "exp:works")],
                [("💵 Журнал видач", "exp:issued"), ("🧾 Журнал звітів", "exp:reported")],
                [("↩️ Повернення", "exp:refunds")],
            ]),
        )

    def show_backup_menu(self, chat_id: int, user: dict[str, Any]) -> None:
        baks = sorted(BACKUPS_DIR.glob("budkontrol-backup-*.json"))
        last = baks[-1].name if baks else "ще немає"
        photo_count = sum(1 for _ in UPLOADS_DIR.rglob("*") if _.is_file()) if UPLOADS_DIR.exists() else 0
        self.send(
            chat_id,
            f"<b>💾 Резервні копії</b>\n"
            f"Автобекап кожні {BACKUP_INTERVAL_HOURS:g} год (зберігається останніх {BACKUP_KEEP_COUNT}).\n"
            f"Останній файл: <code>{esc(last)}</code>\n"
            f"Збережено файлів/фото на диску: <b>{photo_count}</b>\n\n"
            "<i>JSON-файл повністю сумісний із сайтом BudKontrol_Source (вкладка «Резервні копії» → «Або виберіть JSON»).</i>",
            reply_markup=ikb([
                [("⬇️ Отримати JSON для сайту", "bak:json")],
                [("💾 Зробити бекап на диск зараз", "bak:now")],
            ]),
        )

    # -- Сценарій створення / редагування заявки ----------------------------

    def start_new_request(self, chat_id: int, user: dict[str, Any], edit_req: dict[str, Any] | None = None) -> None:
        if edit_req:
            self.db.set_state(
                user["tg_id"], "req", "mode",
                {
                    "edit_id": edit_req["id"],
                    "project": edit_req["project"],
                    "executor": edit_req["executor"],
                    "items": [],
                },
            )
            self.send(
                chat_id,
                f"<b>Виправлення заявки №{edit_req['id']}</b>\n"
                f"🏗 {esc(edit_req['project'])}\n"
                f"💬 Причина повернення: <i>{esc(edit_req['note'])}</i>\n\n"
                "Оберіть спосіб оновлення позицій:",
                reply_markup=ikb([
                    [("⚡ Швидко (назва + сума)", "newr:mode:quick")],
                    [("📝 Позиції робіт (до 15)", "newr:mode:detail")],
                    [("❌ Скасувати", "flow:cancel")],
                ]),
            )
            return
        projects = [x for x in self.db.list_projects() if v23.allowed(self.db,x["name"],user)]
        if not projects:
            self.send(chat_id, "Список об’єктів порожній. Попросіть керівника або ПТО додати об’єкт.")
            return
        self.db.set_state(user["tg_id"], "req", "project", {"items": []})
        rows = [[(p["name"], f"newr:proj:{p['id']}")] for p in projects]
        rows.append([("❌ Скасувати", "flow:cancel")])
        self.send(chat_id, "<b>Нова заявка · Крок 1/4</b>\nОберіть об’єкт будівництва:", reply_markup=ikb(rows))

    def start_report_select(self, chat_id: int, user: dict[str, Any]) -> None:
        reqs = [r for r in self.db.list_requests(user) if r["available_kop"] > 0]
        if not reqs:
            self.send(chat_id, "У вас зараз немає заявок, за якими можна подати звіт (усі закриті або очікують оплати / перевірки ПТО).")
            return
        rows = [
            [(f"№{r['id']} · {r['project'][:18]} · до {fmt_money(r['available_kop'])}", f"rep:new:{r['id']}")]
            for r in reqs[:15]
        ]
        rows.append([("❌ Скасувати", "flow:cancel")])
        self.send(chat_id, "<b>Подати звіт</b>\nОберіть заявку:", reply_markup=ikb(rows))

    def begin_report_for(self, chat_id: int, user: dict[str, Any], req_id: int) -> None:
        r = self.db.get_request(req_id)
        if not r or r["person_tg_id"] != user["tg_id"]:
            self.send(chat_id, "Заявку не знайдено серед ваших.")
            return
        if r["available_kop"] <= 0:
            self.send(chat_id, "За цією заявкою зараз немає доступної суми для звітування.")
            return
        rep_id = f"r_{uuid.uuid4().hex[:12]}"
        self.db.set_state(
            user["tg_id"], "rep", "amount",
            {"req_id": req_id, "rep_id": rep_id, "max_kop": r["available_kop"], "files": []},
        )
        self.send(
            chat_id,
            f"<b>Звіт по заявці №{req_id}</b> · {esc(r['project'])}\n"
            f"Доступно для звітування: <b>{fmt_money(r['available_kop'])}</b>\n\n"
            "Введіть витрачену суму у грн (наприклад, <code>9800</code> або <code>4500,50</code>):",
            reply_markup=ikb([
                [(f"Вся сума: {fmt_money(r['available_kop'])}", f"rep:fullamt:{r['available_kop']}")],
                [("❌ Скасувати", "flow:cancel")],
            ]),
        )

    def _ask_report_files(self, chat_id: int, data: dict[str, Any]) -> None:
        cnt = len(data.get("files") or [])
        self.send(
            chat_id,
            f"<b>Фотозвіт / документи</b>\n"
            f"Заявка №{data['req_id']} · Сума: <b>{fmt_money(data['amount_kop'])}</b>\n"
            f"Прикріплено файлів: <b>{cnt}</b>\n\n"
            "📸 Надішліть 1 або кілька <b>фото чеків, актів або виконаних робіт</b> (або PDF/документ).\n"
            "Коли все додасте — натисніть кнопку нижче.",
            reply_markup=ikb([
                [(f"✅ Надіслати звіт ({cnt} файлів)" if cnt else "✅ Надіслати звіт без фото", "rep:submit")],
                [("❌ Скасувати", "flow:cancel")],
            ]),
        )

    def _submit_request_draft(self, chat_id: int, user: dict[str, Any], data: dict[str, Any]) -> None:
        items = data.get("items") or []
        if not items:
            self.send(chat_id, "Немає жодної позиції робіт.")
            return
        try:
            if data.get("edit_id"):
                req = self.db.resubmit_request(
                    int(data["edit_id"]),
                    user,
                    data.get("executor", ""),
                    items,
                    data.get("description", ""),
                )
                self.db.clear_state(user["tg_id"])
                self.send(
                    chat_id,
                    f"✅ Заявку №{req['id']} оновлено й повторно передано ПТО!\n"
                    f"Сума: <b>{fmt_money(req['amount_kop'])}</b>",
                    reply_markup=menu_for_role(user["role"]),
                )
                header = f"🔁 <b>Повторно подано заявку №{req['id']}</b>"
            else:
                req = self.db.create_request(
                    user,
                    data["project"],
                    data.get("executor", ""),
                    items,
                    data.get("description", ""),
                )
                self.db.clear_state(user["tg_id"])
                self.send(
                    chat_id,
                    f"✅ <b>Заявку №{req['id']} створено</b> й передано в ПТО!\n"
                    f"Сума: <b>{fmt_money(req['amount_kop'])}</b>",
                    reply_markup=menu_for_role(user["role"]),
                )
                header = f"🆕 <b>Нова заявка №{req['id']}</b>"
        except ValueError as e:
            self.send(chat_id, f"⚠️ {esc(e)}")
            return

        # Пуш-сповіщення ПТО (з кнопками дій), інженеру команди та керівнику
        card = f"{header}\n\n{format_request_card(req, detailed=True)}"
        pto_ids = self.db.notify_targets({"pto"}, exclude_id=user["tg_id"])
        self.broadcast(
            pto_ids, card,
            reply_markup=ikb([
                [(f"✅ Погодити {fmt_money(req['amount_kop'])}", f"pto:okfull:{req['id']}")],
                [("✏️ Інша сума", f"pto:okpart:{req['id']}"), ("↩️ Повернути", f"pto:ret:{req['id']}")],
            ]),
        )
        other_ids = self.db.notify_targets({"engineer", "manager"}, engineer=req["engineer"], exclude_id=user["tg_id"])
        other_ids = [x for x in other_ids if x not in pto_ids]
        self.broadcast(other_ids, card, reply_markup=ikb([[("🔎 Деталі", f"req:view:{req['id']}")]]))

    def _submit_report_draft(self, chat_id: int, user: dict[str, Any], data: dict[str, Any]) -> None:
        try:
            req, rep_id = self.db.create_report(
                int(data["req_id"]),
                user,
                int(data["amount_kop"]),
                data.get("note", ""),
                data.get("files") or [],
                report_id=data["rep_id"],
            )
        except ValueError as e:
            self.db.clear_state(user["tg_id"])
            self.send(chat_id, f"⚠️ {esc(e)}", reply_markup=menu_for_role(user["role"]))
            return
        self.db.clear_state(user["tg_id"])
        rep = next(x for x in req["reports"] if x["id"] == rep_id)
        self.send(
            chat_id,
            f"✅ Звіт на <b>{fmt_money(rep['amount_kop'])}</b> по заявці №{req['id']} передано в ПТО!\n"
            f"Файлів: <b>{len(rep['files'])}</b>",
            reply_markup=menu_for_role(user["role"]),
        )
        card = (
            f"🧾 <b>Новий звіт на перевірці · Заявка №{req['id']}</b>\n"
            f"🏗 {esc(req['project'])}\n"
            f"👷 {esc(req['person'])} · Інженер: {esc(req['engineer'] or 'Не призначено')}\n"
            f"💰 Сума звіту: <b>{fmt_money(rep['amount_kop'])}</b>\n"
            f"📝 {esc(rep['note'] or 'Без коментаря')}\n"
            f"📎 Файлів: <b>{len(rep['files'])}</b>"
        )
        pto_ids = self.db.notify_targets({"pto"}, exclude_id=user["tg_id"])
        for pid in pto_ids:
            self.send(
                pid, card,
                reply_markup=ikb([
                    [("✅ Погодити звіт", f"rep:ok:{req['id']}:{rep_id}"), ("↩️ Повернути", f"rep:ret:{req['id']}:{rep_id}")],
                    [("🔎 Деталі заявки", f"req:view:{req['id']}")],
                ]),
            )
            if rep["files"]:
                self.send_report_files(pid, req["id"], rep)
        other_ids = [
            x for x in self.db.notify_targets({"engineer", "manager"}, engineer=req["engineer"], exclude_id=user["tg_id"])
            if x not in pto_ids
        ]
        self.broadcast(other_ids, card, reply_markup=ikb([[("🔎 Деталі", f"req:view:{req['id']}")]]))

    # -- Обробка текстових і файлових кроків FSM ----------------------------

    def handle_state_input(
        self, chat_id: int, user: dict[str, Any], state: dict[str, Any], msg: dict[str, Any]
    ) -> None:
        flow, step, data = state["flow"], state["step"], state["data"]
        text = (msg.get("text") or "").strip()

        # -- Нова / редагована заявка --
        if flow == "req":
            if step == "executor":
                if not text or len(text) > 100:
                    self.send(chat_id, "Введіть ПІБ або назву бригади (до 100 символів) або натисніть «Пропустити».")
                    return
                data["executor"] = text
                self.db.set_state(user["tg_id"], "req", "mode", data)
                self.send(
                    chat_id,
                    "<b>Крок 3/4</b> · Як зручніше заповнити заявку?",
                    reply_markup=ikb([
                        [("⚡ Швидко (назва + сума)", "newr:mode:quick")],
                        [("📝 Детально по роботах (до 15)", "newr:mode:detail")],
                        [("❌ Скасувати", "flow:cancel")],
                    ]),
                )
            elif step == "quick_title":
                if not text or len(text) > 160:
                    self.send(chat_id, "Опишіть коротко, на що потрібні кошти (до 160 символів).")
                    return
                data["quick_title"] = text
                self.db.set_state(user["tg_id"], "req", "quick_amount", data)
                self.send(chat_id, "Введіть потрібну суму в грн (наприклад, <code>10000</code> або <code>10500,50</code>):")
            elif step == "quick_amount":
                try:
                    amt_kop = parse_money_kop(text)
                except ValueError as e:
                    self.send(chat_id, f"⚠️ {esc(e)}")
                    return
                data["items"] = [{"title": data["quick_title"], "unit": "послуга", "quantity": 1.0, "price_kop": amt_kop}]
                self.db.set_state(user["tg_id"], "req", "desc", data)
                self.send(
                    chat_id,
                    "<b>Крок 4/4</b> · Додатковий коментар (необов’язково):",
                    reply_markup=ikb([[("⏭ Пропустити і перевірити", "newr:skipdesc")], [("❌ Скасувати", "flow:cancel")]]),
                )
            elif step == "detail_items":
                try:
                    parsed = parse_work_lines(text)
                except ValueError as e:
                    self.send(chat_id, f"⚠️ {esc(e)}")
                    return
                items = data.get("items") or []
                if len(items) + len(parsed) > WORK_LIMIT:
                    self.send(chat_id, f"⚠️ Максимум {WORK_LIMIT} позицій. Зараз уже {len(items)}.")
                    return
                items.extend(parsed)
                data["items"] = items
                self.db.set_state(user["tg_id"], "req", "detail_items", data)
                total = sum(line_amount_kop(w["quantity"], w["price_kop"]) or 0 for w in items)
                preview = "\n".join(
                    f"{i}. {esc(w['title'])} — {fmt_qty(w['quantity'])} {esc(w['unit'])} × {fmt_money(w['price_kop'])}"
                    for i, w in enumerate(items, 1)
                )
                self.send(
                    chat_id,
                    f"Додано ({len(items)}/{WORK_LIMIT}):\n{preview}\n\n<b>Разом: {fmt_money(total)}</b>\n"
                    "Можете надіслати ще рядки або продовжити.",
                    reply_markup=ikb([
                        [("✅ Далі", "newr:itemsdone")],
                        [("❌ Скасувати", "flow:cancel")],
                    ]),
                )
            elif step == "desc":
                data["description"] = text[:500]
                self._show_request_confirm(chat_id, user, data)
            else:
                self.send(chat_id, "Скористайтеся кнопками вище або /cancel.")
            return

        # -- Подача звіту з фото --
        if flow == "rep":
            if step == "amount":
                try:
                    amt_kop = parse_money_kop(text)
                except ValueError as e:
                    self.send(chat_id, f"⚠️ {esc(e)}")
                    return
                if amt_kop > int(data["max_kop"]):
                    self.send(chat_id, f"⚠️ Сума перевищує доступну: {fmt_money(int(data['max_kop']))}.")
                    return
                data["amount_kop"] = amt_kop
                self.db.set_state(user["tg_id"], "rep", "note", data)
                self.send(
                    chat_id,
                    "Напишіть короткий коментар (на що витрачено) або пропустіть:",
                    reply_markup=ikb([[("⏭ Пропустити", "rep:skipnote")], [("❌ Скасувати", "flow:cancel")]]),
                )
            elif step == "note":
                data["note"] = text[:500]
                self.db.set_state(user["tg_id"], "rep", "files", data)
                self._ask_report_files(chat_id, data)
            elif step == "files":
                # Приймаємо фото або документ (включно з альбомами)
                if msg.get("photo") or msg.get("document"):
                    self._attach_report_media(chat_id, user, data, msg)
                elif text:
                    self.send(
                        chat_id,
                        "Зараз очікуються фото або файли (PDF/документ).\n"
                        "Коли завершите — натисніть кнопку «✅ Надіслати звіт» нижче.",
                        reply_markup=ikb([
                            [(f"✅ Надіслати звіт ({len(data.get('files') or [])} файлів)", "rep:submit")],
                            [("❌ Скасувати", "flow:cancel")],
                        ]),
                    )
            return

        # -- ПТО: часткове погодження / повернення --
        if flow == "pto_approve":
            try:
                amt_kop = parse_money_kop(text)
                req = self.db.approve_request(int(data["req_id"]), user, amt_kop)
            except ValueError as e:
                self.send(chat_id, f"⚠️ {esc(e)}")
                return
            self.db.clear_state(user["tg_id"])
            self._after_request_approved(chat_id, user, req)
            return

        if flow == "pto_return":
            try:
                req = self.db.return_request(int(data["req_id"]), user, text)
            except ValueError as e:
                self.send(chat_id, f"⚠️ {esc(e)}")
                return
            self.db.clear_state(user["tg_id"])
            self.send(chat_id, f"↩️ Заявку №{req['id']} повернуто прорабу.")
            if req["person_tg_id"]:
                self.send(
                    req["person_tg_id"],
                    f"🔴 <b>Заявку №{req['id']} повернуто на доопрацювання</b>\n"
                    f"🏗 {esc(req['project'])}\n💬 Причина: <b>{esc(req['note'])}</b>",
                    reply_markup=ikb([[("✏️ Виправити заявку", f"req:edit:{req['id']}")]]),
                )
            return

        if flow == "rep_return":
            try:
                req = self.db.review_report(int(data["req_id"]), data["rep_id"], user, accept=False, comment=text)
            except ValueError as e:
                self.send(chat_id, f"⚠️ {esc(e)}")
                return
            self.db.clear_state(user["tg_id"])
            self.send(chat_id, f"↩️ Звіт по заявці №{req['id']} повернуто прорабу.")
            if req["person_tg_id"]:
                self.send(
                    req["person_tg_id"],
                    f"🔴 <b>Звіт по заявці №{req['id']} повернуто</b>\n"
                    f"💬 Причина ПТО: <b>{esc(text)}</b>\nМожете подати новий звіт.",
                    reply_markup=ikb([[("📸 Подати новий звіт", f"rep:new:{req['id']}")]]),
                )
            return

        # -- Бухгалтерія: оплата / повернення --
        if flow == "pay":
            if step == "amount":
                try:
                    amt_kop = parse_money_kop(text)
                except ValueError as e:
                    self.send(chat_id, f"⚠️ {esc(e)}")
                    return
                if amt_kop > int(data["max_kop"]):
                    self.send(chat_id, f"⚠️ Максимум до оплати: {fmt_money(int(data['max_kop']))}.")
                    return
                data["amount_kop"] = amt_kop
                self.db.set_state(user["tg_id"], "pay", "method", data)
                self._ask_payment_method(chat_id, data)
            elif step == "note":
                try:
                    req = self.db.add_payment(int(data["req_id"]), user, int(data["amount_kop"]), data["method"], note=text)
                except ValueError as e:
                    self.db.clear_state(user["tg_id"])
                    self.send(chat_id, f"⚠️ {esc(e)}")
                    return
                self.db.clear_state(user["tg_id"])
                self._after_payment_saved(chat_id, user, req, int(data["amount_kop"]), data["method"])
            return

        if flow == "ref":
            if step == "amount":
                try:
                    amt_kop = parse_money_kop(text)
                except ValueError as e:
                    self.send(chat_id, f"⚠️ {esc(e)}")
                    return
                if amt_kop > int(data["max_kop"]):
                    self.send(chat_id, f"⚠️ Доступно до повернення: {fmt_money(int(data['max_kop']))}.")
                    return
                data["amount_kop"] = amt_kop
                self.db.set_state(user["tg_id"], "ref", "note", data)
                self.send(
                    chat_id,
                    "Примітка до повернення (необов’язково):",
                    reply_markup=ikb([[("⏭ Пропустити і зберегти", "ref:skipnote")], [("❌ Скасувати", "flow:cancel")]]),
                )
            elif step == "note":
                try:
                    req = self.db.add_refund(int(data["req_id"]), user, int(data["amount_kop"]), note=text)
                except ValueError as e:
                    self.db.clear_state(user["tg_id"])
                    self.send(chat_id, f"⚠️ {esc(e)}")
                    return
                self.db.clear_state(user["tg_id"])
                self._after_refund_saved(chat_id, user, req, int(data["amount_kop"]))
            return

        # -- Додати об’єкт --
        if flow == "proj_add":
            try:
                v23.transact(self.db,user,dict(name=text,engineer="Обидва"),True)
                p = {"name":" ".join(text.split())}
            except ValueError as e:
                self.send(chat_id, f"⚠️ {esc(e)}")
                return
            self.db.clear_state(user["tg_id"])
            self.send(chat_id, f"✅ Об’єкт <b>{esc(p['name'])}</b> додано й доступний у формі заявки.")
            return

    def _show_request_confirm(self, chat_id: int, user: dict[str, Any], data: dict[str, Any]) -> None:
        self.db.set_state(user["tg_id"], "req", "confirm", data)
        items = data.get("items") or []
        total = sum(line_amount_kop(w["quantity"], w["price_kop"]) or 0 for w in items)
        lines = [
            "<b>Перевірте заявку перед поданням:</b>",
            f"🏗 {esc(data['project'])}",
            f"👷 {esc(user['full_name'])} · Інженер: {esc(user.get('engineer') or 'Не призначено')}",
        ]
        if data.get("executor"):
            lines.append(f"🤝 Виконавець: {esc(data['executor'])}")
        if data.get("description"):
            lines.append(f"📝 {esc(data['description'])}")
        lines.append("")
        for i, w in enumerate(items, 1):
            amt = line_amount_kop(w["quantity"], w["price_kop"]) or 0
            lines.append(f"{i}. {esc(w['title'])} — {fmt_qty(w['quantity'])} {esc(w['unit'])} × {fmt_money(w['price_kop'])} = <b>{fmt_money(amt)}</b>")
        lines.append(f"\n💰 <b>Всього: {fmt_money(total)}</b>")
        self.send(
            chat_id,
            "\n".join(lines),
            reply_markup=ikb([
                [("✅ Подати заявку", "newr:submit")],
                [("❌ Скасувати", "flow:cancel")],
            ]),
        )

    def _attach_report_media(
        self, chat_id: int, user: dict[str, Any], data: dict[str, Any], msg: dict[str, Any]
    ) -> None:
        dest_dir = UPLOADS_DIR / f"req_{data['req_id']}" / data["rep_id"]
        if msg.get("photo"):
            photo = msg["photo"][-1]  # Найкраща якість
            fid = photo["file_id"]
            kind = "photo"
            pref_name = f"photo_{len(data.get('files') or []) + 1}.jpg"
            mime = "image/jpeg"
        else:
            doc = msg["document"]
            fid = doc["file_id"]
            kind = "document"
            pref_name = doc.get("file_name") or f"doc_{len(data.get('files') or []) + 1}"
            mime = doc.get("mime_type") or ""
        try:
            rel, size, saved_name = self.tg.download_file(fid, dest_dir, pref_name)
        except Exception as e:
            self.send(chat_id, f"⚠️ Не вдалося зберегти файл: {esc(e)}")
            return
        files = data.get("files") or []
        if len(files) >= 15:
            self.send(chat_id, "Максимум 15 файлів на один звіт.")
            return
        files.append({
            "tg_file_id": fid,
            "kind": kind,
            "orig_name": saved_name,
            "local_path": rel,
            "mime_type": mime,
            "size_bytes": size,
        })
        data["files"] = files
        # Також підхоплюємо підпис до першого фото, якщо коментар ще порожній
        if msg.get("caption") and not data.get("note"):
            data["note"] = msg["caption"].strip()[:500]
        self.db.set_state(user["tg_id"], "rep", "files", data)

        mg = msg.get("media_group_id")
        now_t = time.monotonic()
        if mg:
            key = (chat_id, str(mg))
            if now_t - self._last_album_notice.get(key, 0) < 1.2:
                return
            self._last_album_notice[key] = now_t
        self.send(
            chat_id,
            f"📎 Додано! Усього файлів у звіті: <b>{len(files)}</b>.\n"
            "Надішліть ще або завершіть подання:",
            reply_markup=ikb([
                [(f"✅ Надіслати звіт ({len(files)} файлів)", "rep:submit")],
                [("❌ Скасувати", "flow:cancel")],
            ]),
        )

    def _ask_payment_method(self, chat_id: int, data: dict[str, Any]) -> None:
        self.send(
            chat_id,
            f"Оплата по заявці №{data['req_id']} на <b>{fmt_money(int(data['amount_kop']))}</b>.\nОберіть спосіб:",
            reply_markup=ikb([
                [("🏦 Безготівково", "pay:meth:bank"), ("💵 Готівка", "pay:meth:cash")],
                [("❌ Скасувати", "flow:cancel")],
            ]),
        )

    # -- Сповіщення після дій -----------------------------------------------

    def _after_request_approved(self, chat_id: int, actor: dict[str, Any], req: dict[str, Any]) -> None:
        self.send(chat_id, f"✅ Заявку №{req['id']} погоджено на <b>{fmt_money(req['approved_kop'])}</b> і передано в бухгалтерію.")
        if req["person_tg_id"]:
            self.send(
                req["person_tg_id"],
                f"✅ <b>Заявку №{req['id']} погоджено!</b>\n"
                f"🏗 {esc(req['project'])}\n💰 Погоджено: <b>{fmt_money(req['approved_kop'])}</b>\n"
                "Передано в бухгалтерію на оплату.",
            )
        acc_ids = self.db.notify_targets({"accountant"}, exclude_id=actor["tg_id"])
        acc_card = (
            f"💳 <b>Нова заявка на оплату · №{req['id']}</b>\n"
            f"🏗 {esc(req['project'])}\n"
            f"👷 {esc(req['person'])} · Інженер: {esc(req['engineer'] or 'Не призначено')}\n"
            f"📌 {esc(req['title'])}\n"
            f"💰 До видачі: <b>{fmt_money(req['due_kop'])}</b>"
        )
        self.broadcast(
            acc_ids, acc_card,
            reply_markup=ikb([
                [(f"💵 Оплатити {fmt_money(req['due_kop'])}", f"pay:full:{req['id']}"), ("✏️ Частково", f"pay:part:{req['id']}")],
                [("🔎 Деталі", f"req:view:{req['id']}")],
            ]),
        )
        other_ids = [
            x for x in self.db.notify_targets({"engineer", "manager"}, engineer=req["engineer"], exclude_id=actor["tg_id"])
            if x not in acc_ids
        ]
        self.broadcast(other_ids, acc_card)

    def _after_payment_saved(self, chat_id: int, actor: dict[str, Any], req: dict[str, Any], amount_kop: int, method: str) -> None:
        self.send(
            chat_id,
            f"✅ Записано видачу <b>{fmt_money(amount_kop)}</b> ({method}) по заявці №{req['id']}.\n"
            f"Залишок до видачі: <b>{fmt_money(req['due_kop'])}</b>",
        )
        if req["person_tg_id"]:
            self.send(
                req["person_tg_id"],
                f"💵 <b>Оплата по заявці №{req['id']}</b>\n"
                f"🏗 {esc(req['project'])}\n"
                f"Видано: <b>{fmt_money(amount_kop)}</b> ({method})\n"
                f"Всього отримано: {fmt_money(req['paid_kop'])}\n"
                f"Треба відзвітувати: <b>{fmt_money(req['outstanding_kop'])}</b>",
                reply_markup=ikb([[("📸 Подати звіт", f"rep:new:{req['id']}")]]) if req["available_kop"] > 0 else None,
            )
        others = self.db.notify_targets({"manager", "engineer"}, engineer=req["engineer"], exclude_id=actor["tg_id"])
        self.broadcast(
            others,
            f"💵 Видано <b>{fmt_money(amount_kop)}</b> по заявці №{req['id']} ({esc(req['person'])}, {esc(req['project'])}). "
            f"До видачі лишилось: {fmt_money(req['due_kop'])}.",
        )

    def _after_refund_saved(self, chat_id: int, actor: dict[str, Any], req: dict[str, Any], amount_kop: int) -> None:
        closed_txt = "\n🟢 Заявку автоматично <b>закрито</b>!" if req["status"] == "closed" else ""
        self.send(
            chat_id,
            f"↩️ Повернення <b>{fmt_money(amount_kop)}</b> по заявці №{req['id']} записано.{closed_txt}",
        )
        if req["person_tg_id"]:
            self.send(
                req["person_tg_id"],
                f"↩️ Зафіксовано повернення <b>{fmt_money(amount_kop)}</b> по заявці №{req['id']}.\n"
                f"Залишок під звітом: <b>{fmt_money(req['outstanding_kop'])}</b>{closed_txt}",
            )

    # -- Обробка inline-кнопок (callback_query) -----------------------------

    def handle_callback(self, cb: dict[str, Any]) -> None:
        cb_id = cb["id"]
        data = cb.get("data") or ""
        tg_user = cb.get("from") or {}
        tid = int(tg_user.get("id") or 0)
        msg = cb.get("message") or {}
        chat_id = int((msg.get("chat") or {}).get("id") or tid)

        if data.startswith(("training:", "office:")):
            live = data.startswith("office:")
            match = re.fullmatch(r"(?:training|office):(list|open):([0-9]{1,15})", data)
            tester = self.training_user(tid)
            if not match or not tester or (live and not is_office_admin(tid, self.primary_tester)) or chat_id != tid or msg.get("chat",{}).get("type")!="private":
                self.answer_cb(cb_id,"Немає доступу",True)
                return
            self.answer_cb(cb_id)
            self.training_menu(tester,match[1],int(match[2]),live=live)
            return

        # Запит доступу ще не авторизованим користувачем
        if data == "auth:request":
            self.answer_cb(cb_id)
            self.send(
                chat_id,
                "Яка ваша роль у компанії?",
                reply_markup=ikb([
                    [("👷 Прораб", "auth:role:foreman"), ("📋 ПТО", "auth:role:pto")],
                    [("💳 Бухгалтерія", "auth:role:accountant"), ("🧭 Гол. інженер", "auth:role:engineerS")],
                ]),
            )
            return
        if data.startswith("auth:role:"):
            req_role = data.split(":", 2)[2]
            if req_role not in ("foreman", "pto", "accountant", "engineerS"):
                req_role = "foreman"
            self.db.set_state(tid, "auth", "name", {"requested_role": req_role})
            self.answer_cb(cb_id)
            self.send(chat_id, "Введіть ваше прізвище та ім’я (наприклад, <code>Іван Петренко</code>):")
            return

        user = self.ensure_admin_if_listed(tg_user)
        if not user or not user["active"] or user["role"] in ("pending", "blocked"):
            self.answer_cb(cb_id, "Немає доступу. Натисніть /start", alert=True)
            return
        role = user["role"]

        if data == "flow:cancel":
            self.db.clear_state(tid)
            self.answer_cb(cb_id, "Скасовано")
            self.send(chat_id, "Дію скасовано.", reply_markup=menu_for_role(role))
            return

        # Фільтри реєстру
        if data.startswith("reg:"):
            self.answer_cb(cb_id)
            self.show_filtered_registry(chat_id, user, data.split(":", 1)[1])
            return

        # Картки / деталі / операції / історія
        if data.startswith("req:view:"):
            self.answer_cb(cb_id)
            self.show_request_detail(chat_id, user, int(data.split(":")[2]))
            return
        if data.startswith("req:ops:"):
            self.answer_cb(cb_id)
            self.show_request_ops(chat_id, user, int(data.split(":")[2]))
            return
        if data.startswith("req:hist:"):
            self.answer_cb(cb_id)
            self.show_request_history(chat_id, user, int(data.split(":")[2]))
            return
        if data.startswith("req:edit:") and role == "foreman":
            req = self.db.get_request(int(data.split(":")[2]))
            if not req or req["person_tg_id"] != tid or req["stage"] != "returned":
                self.answer_cb(cb_id, "Недоступно", alert=True)
                return
            self.answer_cb(cb_id)
            self.start_new_request(chat_id, user, edit_req=req)
            return

        # Конструктор нової заявки
        state = self.db.get_state(tid)
        if data.startswith("newr:") and role == "foreman":
            if not state or state["flow"] != "req":
                self.answer_cb(cb_id, "Чернетка застаріла — почніть «➕ Нова заявка»", alert=True)
                return
            sdata = state["data"]
            if data.startswith("newr:proj:"):
                proj = self.db.get_project_by_id(int(data.split(":")[2]))
                if not proj or not v23.allowed(self.db,proj["name"],user):
                    self.answer_cb(cb_id, "Об’єкт не знайдено", alert=True)
                    return
                sdata["project"] = proj["name"]
                self.db.set_state(tid, "req", "executor", sdata)
                self.answer_cb(cb_id)
                self.send(
                    chat_id,
                    f"Об’єкт: <b>{esc(proj['name'])}</b>\n\n<b>Крок 2/4</b> · Введіть виконавця (ПІБ або назву бригади):",
                    reply_markup=ikb([[("⏭ Пропустити", "newr:skipexec")], [("❌ Скасувати", "flow:cancel")]]),
                )
            elif data == "newr:skipexec":
                sdata["executor"] = ""
                self.db.set_state(tid, "req", "mode", sdata)
                self.answer_cb(cb_id)
                self.send(
                    chat_id,
                    "<b>Крок 3/4</b> · Як зручніше заповнити заявку?",
                    reply_markup=ikb([
                        [("⚡ Швидко (назва + сума)", "newr:mode:quick")],
                        [("📝 Детально по роботах (до 15)", "newr:mode:detail")],
                        [("❌ Скасувати", "flow:cancel")],
                    ]),
                )
            elif data == "newr:mode:quick":
                self.db.set_state(tid, "req", "quick_title", sdata)
                self.answer_cb(cb_id)
                self.send(chat_id, "Напишіть коротко, на що потрібні кошти (наприклад, <code>Аванс на цемент і доставку</code>):")
            elif data == "newr:mode:detail":
                sdata["items"] = []
                self.db.set_state(tid, "req", "detail_items", sdata)
                self.answer_cb(cb_id)
                self.send(
                    chat_id,
                    "Надсилайте позиції (по одній або кілька рядків одразу) у форматі:\n"
                    "<code>Назва роботи | од. | кількість | ціна</code>\n\n"
                    "<i>Приклад:</i>\n"
                    "<code>Штукатурення стін | м² | 185 | 100\n"
                    "Грунтовка стін | м² | 185 | 25</code>",
                )
            elif data == "newr:itemsdone":
                if not sdata.get("items"):
                    self.answer_cb(cb_id, "Додайте хоча б 1 позицію", alert=True)
                    return
                self.db.set_state(tid, "req", "desc", sdata)
                self.answer_cb(cb_id)
                self.send(
                    chat_id,
                    "<b>Крок 4/4</b> · Додатковий коментар (необов’язково):",
                    reply_markup=ikb([[("⏭ Пропустити і перевірити", "newr:skipdesc")], [("❌ Скасувати", "flow:cancel")]]),
                )
            elif data == "newr:skipdesc":
                sdata["description"] = ""
                self.answer_cb(cb_id)
                self._show_request_confirm(chat_id, user, sdata)
            elif data == "newr:submit":
                self.answer_cb(cb_id, "Зберігаємо...")
                self._submit_request_draft(chat_id, user, sdata)
            return

        # Погодження / повернення ПТО
        if data.startswith("pto:") and role == "pto":
            parts = data.split(":")
            act, rid = parts[1], int(parts[2])
            if act == "okfull":
                try:
                    req = self.db.approve_request(rid, user, None)
                except ValueError as e:
                    self.answer_cb(cb_id, str(e), alert=True)
                    return
                self.answer_cb(cb_id, "Погоджено!")
                self._after_request_approved(chat_id, user, req)
            elif act == "okpart":
                req = self.db.get_request(rid)
                if not req or req["stage"] != "new":
                    self.answer_cb(cb_id, "Заявку вже оброблено", alert=True)
                    return
                self.db.set_state(tid, "pto_approve", "amount", {"req_id": rid})
                self.answer_cb(cb_id)
                self.send(chat_id, f"Введіть погоджену суму для заявки №{rid} (не більше {fmt_money(req['amount_kop'])}):")
            elif act == "ret":
                req = self.db.get_request(rid)
                if not req or req["stage"] != "new":
                    self.answer_cb(cb_id, "Заявку вже оброблено", alert=True)
                    return
                self.db.set_state(tid, "pto_return", "reason", {"req_id": rid})
                self.answer_cb(cb_id)
                self.send(chat_id, f"Вкажіть, що потрібно виправити у заявці №{rid}:")
            return

        # Бухгалтерія: оплати
        if data.startswith("pay:") and role == "accountant":
            parts = data.split(":")
            act = parts[1]
            if act == "full":
                rid = int(parts[2])
                req = self.db.get_request(rid)
                if not req or req["stage"] != "approved" or req["due_kop"] <= 0:
                    self.answer_cb(cb_id, "Немає суми до оплати", alert=True)
                    return
                pdata = {"req_id": rid, "amount_kop": req["due_kop"], "max_kop": req["due_kop"]}
                self.db.set_state(tid, "pay", "method", pdata)
                self.answer_cb(cb_id)
                self._ask_payment_method(chat_id, pdata)
            elif act == "part":
                rid = int(parts[2])
                req = self.db.get_request(rid)
                if not req or req["stage"] != "approved" or req["due_kop"] <= 0:
                    self.answer_cb(cb_id, "Немає суми до оплати", alert=True)
                    return
                self.db.set_state(tid, "pay", "amount", {"req_id": rid, "max_kop": req["due_kop"]})
                self.answer_cb(cb_id)
                self.send(chat_id, f"Введіть фактичну суму видачі по заявці №{rid} (до {fmt_money(req['due_kop'])}):")
            elif act == "meth":
                if not state or state["flow"] != "pay":
                    self.answer_cb(cb_id, "Чернетка застаріла", alert=True)
                    return
                sdata = state["data"]
                sdata["method"] = "Безготівково" if parts[2] == "bank" else "Готівка"
                self.db.set_state(tid, "pay", "note", sdata)
                self.answer_cb(cb_id)
                self.send(
                    chat_id,
                    "Коментар / номер документа (необов’язково):",
                    reply_markup=ikb([[("⏭ Пропустити і записати", "pay:skipnote")], [("❌ Скасувати", "flow:cancel")]]),
                )
            elif act == "skipnote":
                if not state or state["flow"] != "pay":
                    self.answer_cb(cb_id, "Чернетка застаріла", alert=True)
                    return
                sdata = state["data"]
                try:
                    req = self.db.add_payment(int(sdata["req_id"]), user, int(sdata["amount_kop"]), sdata["method"])
                except ValueError as e:
                    self.db.clear_state(tid)
                    self.answer_cb(cb_id, str(e), alert=True)
                    return
                self.db.clear_state(tid)
                self.answer_cb(cb_id, "Записано!")
                self._after_payment_saved(chat_id, user, req, int(sdata["amount_kop"]), sdata["method"])
            return

        # Бухгалтерія: повернення коштів
        if data.startswith("ref:") and role == "accountant":
            parts = data.split(":")
            act = parts[1]
            if act == "new":
                rid = int(parts[2])
                req = self.db.get_request(rid)
                if not req or req["refundable_kop"] <= 0:
                    self.answer_cb(cb_id, "Немає доступного залишку", alert=True)
                    return
                self.db.set_state(tid, "ref", "amount", {"req_id": rid, "max_kop": req["refundable_kop"]})
                self.answer_cb(cb_id)
                self.send(chat_id, f"Введіть суму повернення по заявці №{rid} (до {fmt_money(req['refundable_kop'])}):")
            elif act == "skipnote":
                if not state or state["flow"] != "ref":
                    self.answer_cb(cb_id, "Чернетка застаріла", alert=True)
                    return
                sdata = state["data"]
                try:
                    req = self.db.add_refund(int(sdata["req_id"]), user, int(sdata["amount_kop"]))
                except ValueError as e:
                    self.db.clear_state(tid)
                    self.answer_cb(cb_id, str(e), alert=True)
                    return
                self.db.clear_state(tid)
                self.answer_cb(cb_id, "Збережено!")
                self._after_refund_saved(chat_id, user, req, int(sdata["amount_kop"]))
            return

        # Звіти і фотозвіти
        if data.startswith("rep:"):
            parts = data.split(":")
            act = parts[1]
            if act == "new" and role == "foreman":
                self.answer_cb(cb_id)
                self.begin_report_for(chat_id, user, int(parts[2]))
            elif act == "fullamt" and role == "foreman":
                if not state or state["flow"] != "rep":
                    self.answer_cb(cb_id, "Чернетка застаріла", alert=True)
                    return
                sdata = state["data"]
                sdata["amount_kop"] = min(int(parts[2]), int(sdata["max_kop"]))
                self.db.set_state(tid, "rep", "note", sdata)
                self.answer_cb(cb_id)
                self.send(
                    chat_id,
                    "Напишіть короткий коментар (на що витрачено) або пропустіть:",
                    reply_markup=ikb([[("⏭ Пропустити", "rep:skipnote")], [("❌ Скасувати", "flow:cancel")]]),
                )
            elif act == "skipnote" and role == "foreman":
                if not state or state["flow"] != "rep":
                    self.answer_cb(cb_id, "Чернетка застаріла", alert=True)
                    return
                sdata = state["data"]
                sdata["note"] = ""
                self.db.set_state(tid, "rep", "files", sdata)
                self.answer_cb(cb_id)
                self._ask_report_files(chat_id, sdata)
            elif act == "submit" and role == "foreman":
                if not state or state["flow"] != "rep":
                    self.answer_cb(cb_id, "Чернетка застаріла", alert=True)
                    return
                self.answer_cb(cb_id, "Надсилаємо звіт...")
                self._submit_report_draft(chat_id, user, state["data"])
            elif act == "files":
                rid, rep_id = int(parts[2]), parts[3]
                req = self.db.get_request(rid)
                if not req or not self.can_view_request(user, req):
                    self.answer_cb(cb_id, "Немає доступу", alert=True)
                    return
                rep = next((x for x in req["reports"] if x["id"] == rep_id), None)
                if not rep:
                    self.answer_cb(cb_id, "Звіт не знайдено", alert=True)
                    return
                self.answer_cb(cb_id, "Надсилаю файли...")
                self.send_report_files(chat_id, rid, rep)
            elif act == "ok" and role == "pto":
                rid, rep_id = int(parts[2]), parts[3]
                try:
                    req = self.db.review_report(rid, rep_id, user, accept=True)
                except ValueError as e:
                    self.answer_cb(cb_id, str(e), alert=True)
                    return
                self.answer_cb(cb_id, "Звіт погоджено!")
                closed_txt = "\n🟢 <b>Заявку повністю закрито!</b>" if req["status"] == "closed" else ""
                self.send(chat_id, f"✅ Звіт по заявці №{rid} погоджено.{closed_txt}")
                if req["person_tg_id"]:
                    self.send(
                        req["person_tg_id"],
                        f"✅ <b>Ваш звіт по заявці №{rid} погоджено!</b>\n"
                        f"Залишок під звітом: <b>{fmt_money(req['outstanding_kop'])}</b>{closed_txt}",
                    )
                if req["status"] == "closed":
                    others = self.db.notify_targets({"manager", "engineer", "accountant"}, engineer=req["engineer"], exclude_id=tid)
                    self.broadcast(others, f"🟢 Заявку №{rid} ({esc(req['project'])}, {esc(req['person'])}) повністю закрито!")
            elif act == "ret" and role == "pto":
                rid, rep_id = int(parts[2]), parts[3]
                req = self.db.get_request(rid)
                rep = next((x for x in (req["reports"] if req else []) if x["id"] == rep_id), None)
                if not rep or rep["state"] != "pending":
                    self.answer_cb(cb_id, "Звіт уже оброблено", alert=True)
                    return
                self.db.set_state(tid, "rep_return", "reason", {"req_id": rid, "rep_id": rep_id})
                self.answer_cb(cb_id)
                self.send(chat_id, f"Вкажіть причину повернення звіту по заявці №{rid}:")
            return

        # Об’єкти
        if data == "proj:add" and role in ("manager", "pto", "engineerS", "engineerO"):
            self.db.set_state(tid, "proj_add", "name", {})
            self.answer_cb(cb_id)
            self.send(chat_id, "Введіть назву нового об’єкта:")
            return

        # Управління командою (тільки керівник)
        if data.startswith("usr:") and role == "manager":
            parts = data.split(":")
            act, target_id = parts[1], int(parts[2])
            target = self.db.get_user(target_id)
            if not target:
                self.answer_cb(cb_id, "Користувача не знайдено", alert=True)
                return
            if act == "manage":
                self.answer_cb(cb_id)
                kb = ikb([
                    [("👷 Прораб · Саша", f"usr:set:{target_id}:foreman:S"), ("👷 Прораб · Олег", f"usr:set:{target_id}:foreman:O")],
                    [("📋 ПТО", f"usr:set:{target_id}:pto:-"), ("💳 Бухгалтерія", f"usr:set:{target_id}:accountant:-")],
                    [("🧭 Інж. Саша", f"usr:set:{target_id}:engineerS:S"), ("🧭 Інж. Олег", f"usr:set:{target_id}:engineerO:O")],
                    [("👑 Керівник", f"usr:set:{target_id}:manager:-"), ("🚫 Заблокувати", f"usr:block:{target_id}")],
                ])
                self.send(chat_id, f"Роль для <b>{esc(target['full_name'])}</b>:", reply_markup=kb)
            elif act == "set":
                new_role = parts[3]
                eng_code = parts[4]
                eng = "Саша" if eng_code == "S" else "Олег" if eng_code == "O" else ""
                if new_role not in ("foreman", "pto", "accountant", "engineerS", "engineerO", "manager"):
                    self.answer_cb(cb_id, "Невідома роль", alert=True)
                    return
                if new_role == "engineerS":
                    eng = "Саша"
                elif new_role == "engineerO":
                    eng = "Олег"
                self.db.upsert_user(target_id, target["username"], target["full_name"], new_role, engineer=eng, active=1)
                self.answer_cb(cb_id, "Роль оновлено!")
                eng_lbl = f" ({eng})" if new_role == "foreman" and eng else ""
                self.send(chat_id, f"✅ {esc(target['full_name'])} → <b>{ROLE_LABELS[new_role]}{esc(eng_lbl)}</b>")
                self.send(
                    target_id,
                    f"✅ Вам надано/оновлено доступ!\nРоль: <b>{ROLE_LABELS[new_role]}{esc(eng_lbl)}</b>",
                    reply_markup=menu_for_role(new_role),
                )
            elif act == "block":
                if target_id == tid:
                    self.answer_cb(cb_id, "Не можна заблокувати себе", alert=True)
                    return
                self.db.upsert_user(target_id, target["username"], target["full_name"], "blocked", active=0)
                self.answer_cb(cb_id, "Заблоковано")
                self.send(chat_id, f"🚫 Користувача {esc(target['full_name'])} заблоковано.")
            return

        # Експорт CSV
        if data.startswith("exp:") and role in ("pto", "accountant", "manager", "engineerS", "engineerO"):
            kind = data.split(":", 1)[1]
            self.answer_cb(cb_id, "Формую CSV...")
            if kind == "register":
                self.send_document_bytes(chat_id, "budkontrol-reiestr.csv", self.db.build_register_csv(user), "Загальний реєстр заявок")
            elif kind == "works":
                self.send_document_bytes(chat_id, "budkontrol-roboty.csv", self.db.build_works_csv(user), "Деталізація по позиціях робіт")
            elif kind in ("issued", "reported", "refunds"):
                self.send_document_bytes(chat_id, f"budkontrol-{kind}.csv", self.db.build_operations_csv(kind, user), f"Журнал: {kind}")
            return

        # Бекапи
        if data.startswith("bak:") and role == "manager":
            act = data.split(":", 1)[1]
            if act == "json":
                self.answer_cb(cb_id, "Готую JSON...")
                snap = json.dumps(self.db.build_snapshot(), ensure_ascii=False, indent=2).encode("utf-8")
                self.send_document_bytes(
                    chat_id,
                    "budkontrol-backup.json",
                    snap,
                    "Сумісно з BudKontrol_Source → Резервні копії → Або виберіть JSON",
                )
            elif act == "now":
                self.answer_cb(cb_id, "Зберігаю копію...")
                try:
                    jp, dp = self.db.backup_to_disk()
                    self.send(chat_id, f"✅ Резервну копію збережено:\n• <code>{esc(jp.name)}</code>\n• <code>{esc(dp.name)}</code>")
                except Exception as e:
                    self.send(chat_id, f"⚠️ Помилка резервування: {esc(e)}")
            return

        self.answer_cb(cb_id, "Дія недоступна для вашої ролі.", alert=True)

    # -- Фоновий автобекап і main loop --------------------------------------

    def _backup_loop(self) -> None:
        interval = BACKUP_INTERVAL_HOURS * 3600
        # Перша копія одразу при старті (якщо ще немає)
        if not list(BACKUPS_DIR.glob("budkontrol-backup-*.json")):
            try:
                jp, _ = self.db.backup_to_disk()
                log.info("Створено стартовий бекап: %s", jp.name)
            except Exception as e:
                log.warning("Помилка стартового бекапу: %s", e)
        while not self.stop_event.wait(interval):
            try:
                jp, _ = self.db.backup_to_disk()
                log.info("Автобекап збережено: %s", jp.name)
            except Exception as e:
                log.warning("Помилка автобекапу: %s", e)

    def run(self) -> None:
        me = self.tg.call("getMe", timeout=20)
        log.info("Бот запущено: @%s (%s)", me.get("username"), me.get("first_name"))
        log.info("Storage bot: %s", getattr(self.db.conn, "engine", "sqlite"))
        log.info("Папка фото/документів: %s", UPLOADS_DIR)
        if not self.db.has_manager() and not ADMIN_IDS:
            log.info("==============================================================")
            log.info("ЩЕ НЕМАЄ ЖОДНОГО КЕРІВНИКА. Відкрийте бота в Telegram і введіть:")
            log.info("  /admin %s", self.admin_pin)
            log.info("==============================================================")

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
    if not BOT_TOKEN or BOT_TOKEN == "ВСТАВТЕ_ВАШ_ТОКЕН_ВІД_BOTFATHER":
        print(
            "\n[!] Не знайдено BOT_TOKEN.\n"
            "1. Створіть бота через @BotFather у Telegram (/newbot).\n"
            "2. Скопіюйте файл .env.example у .env\n"
            "3. Впишіть токен у рядок BOT_TOKEN=...\n"
            "4. Запустіть start_bot.bat або: py bot.py\n"
        )
        sys.exit(1)

    db = Database(DB_PATH)
    pin = load_or_create_admin_pin()
    tg = TelegramClient(BOT_TOKEN)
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
