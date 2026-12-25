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


APP_URL=os.getenv("BK_MINI_URL","https://budkontrol-production-c11b6cfd.up.railway.app/webapp/")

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


TEMP_ADMIN_ID=os.getenv("BK_TEMP_ADMIN_ID","").strip()
TEMP_ADMIN_END=int(os.getenv("BK_TEMP_ADMIN_END","0") or "0")

def temporary_admin(tid):
    return TEMP_ADMIN_ID.isdigit() and str(tid)==TEMP_ADMIN_ID and time.time()<TEMP_ADMIN_END


def is_office_admin(tid, primary):
    uid = str(tid)
    return temporary_admin(tid) or uid in OFFICE_ADMINS or (uid == primary and "primary" in OFFICE_ADMINS)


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
            until=time.time()+(300 if kind=="code" else 28800)
            if temporary_admin(uid):until=min(until,TEMP_ADMIN_END)
            self.conn.execute("INSERT INTO web_access VALUES (?,?,?,?)",(web_digest(value),uid,kind,until))
            return value

    def web_user(self, token, exchange=False):
        with self.lock:
            digest=web_digest(token)
            row=self.conn.execute("SELECT uid FROM web_access WHERE digest=? AND expires>? AND kind=?",(digest,time.time(),"code" if exchange else "session")).fetchone()
            if not row: return None
            if exchange and not self.conn.execute("DELETE FROM web_access WHERE digest=?",(digest,)).rowcount: return None
            return self.login_profile(row[0])

    def login_profile(self,tid):
        user=self.get_user(tid)
        uid = str(tid)
        if temporary_admin(tid) and user and user["active"] and user["role"]=="pending":
            return dict(user,training_only=True)
        if (uid in TRAINING_ACCOUNTS or uid in OFFICE_ADMINS) and (not user or (user["active"] and user["role"]=="pending")):
            return dict(tg_id=tid, full_name=OFFICE_ADMINS.get(uid) or TRAINING_ACCOUNTS[uid], training_only=True)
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
            (req_id, now_utc_iso(), actor, "Адміністратор" if role_key=="administrator" else ROLE_LABELS.get(role_key, role_key), action),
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


def staff_name(value):
    name=" ".join(value.split()) if isinstance(value,str) else ""
    if not name or len(name)>100 or not any(c.isalpha() for c in name) or "\x00" in name:
        raise ValueError("Введіть ПІБ до 100 символів.")
    return name


def change_staff(db, actor, data, primary):
    tid = int(data["id"])
    role = data["newRole"]
    if actor["role"]!="administrator" or not actor.get("office_admin") or actor.get("tester"):
        raise ValueError("Недостатньо прав")
    if str(actor["tg_id"])==TEMP_ADMIN_ID and (not temporary_admin(actor["tg_id"]) or tid==actor["tg_id"]):
        raise ValueError("Тимчасовий доступ не дозволяє змінювати власну роль.")
    own = tid==actor["tg_id"] and is_office_admin(tid,primary)
    if (own and role=="blocked") or (not own and (tid==actor["tg_id"] or tid in ADMIN_IDS or is_office_admin(tid,primary))):
        raise ValueError("Цей обліковий запис захищений")
    if "newName" in data and not isinstance(data.get("oldName"),str):
        raise ValueError("Оновіть профіль працівника.")
    if role not in ("keep","foreman","engineerS","engineerO","pto","manager","accountant","blocked"):
        raise ValueError("Невідома роль")
    engineer = data.get("engineer") if role=="foreman" else engineer_for_role(role) or ""
    if role=="foreman" and engineer not in ENGINEERS:
        raise ValueError("Виберіть головного інженера")
    with db.lock:
        db._begin()
        try:
            if own and data.get("oldRole")=="" and not db.get_user(tid):
                db.upsert_user(tid,"",OFFICE_ADMINS.get(str(tid)) or OFFICE_ADMINS["primary"],"pending")
                data=dict(data,oldRole="pending")
            current=db.get_user(tid)
            if not current:raise ValueError("Профіль не знайдено.")
            old_name=data.get("oldName",current["full_name"])
            name=staff_name(data["newName"]) if "newName" in data else current["full_name"]
            match=(tid,data["oldRole"],data["oldEngineer"],old_name)
            where=" WHERE tg_id=? AND role=? AND engineer=? AND full_name=?"
            if role=="keep":
                changed=db.conn.execute("UPDATE users SET full_name=?"+where,(name,*match))
            else:
                changed=db.conn.execute("UPDATE users SET full_name=?,role=?,engineer=?,active=?,requested_role=''"+where,
                                        (name,role,engineer,int(role!="blocked"),*match))
            if changed.rowcount != 1:
                raise ValueError("Дані змінилися. Оновіть сторінку.")
            if role=="keep":
                db._commit()
                return
            if own:
                v23.put(db,"admin_home:"+str(tid),False)
            else:
                db.conn.execute("DELETE FROM web_access WHERE uid=?", (tid,))
            db.conn.execute("DELETE FROM user_states WHERE tg_id=?", (tid,))
            v23.notice(db,tid,role,"Ваш доступ оновлено · "+ROLE_LABELS[role])
            db._commit()
        except Exception:
            db._rollback()
            raise


def silent_delivery(now=None):
    now=now or datetime.now(timezone.utc)
    return not 9 <= now.astimezone(_kyiv_tz(now)).hour < 18


class BudKontrolBot:
    def protected_key(self,tid):
        key="primary" if str(tid)==self.primary_tester else str(tid)
        if key in ("primary","1885736974","861453634") and key in OFFICE_ADMINS:
            return key

    def sync_office_user(self,tid,restore=False):
        key=self.protected_key(tid)
        if not key:return False
        with self.db.lock:
            u=self.db.get_user(tid) or {}
            if u and (not u["active"] or u["role"]=="blocked") and not restore:return False
            if not u or not u["active"] or u["role"]=="blocked":
                self.db.upsert_user(tid,u.get("username",""),u.get("full_name") or OFFICE_ADMINS[key],"pending" if key=="861453634" else "pto")
            if restore:v23.put(self.db,"admin_home:"+str(tid),True)
        return True

    def menu(self,tid):
        self.db.clear_state(tid)
        if self.tg:
            kb=rkb([["👥 Працівники та ролі","＋ Додати працівника"],["👤 Моя роль","🛡 Відновити адміна"],["🔑 Код для браузера"]]) if self.admin(tid) else {"remove_keyboard":True}
            if temporary_admin(tid) and self.admin(tid):kb=rkb([["👥 Працівники та ролі","＋ Додати працівника"],["🔑 Код для браузера"]])
            self.send(tid,"Меню БудКонтролю",kb)
        return self.home(tid)


    def __init__(self, db: Database, tg: TelegramClient, admin_pin: str) -> None:
        self.db = db
        self.primary_tester = resolve_tester(db)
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
                "disable_notification":silent_delivery(),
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
        existing = self.db.get_user(tid)
        if self.protected_key(tid) or temporary_admin(tid):return existing
        if tid in ADMIN_IDS:
            if not existing or existing["role"] != "manager" or not existing["active"]:
                return self.db.upsert_user(tid, username, existing["full_name"] if existing else fallback_name, "manager", active=1)
        return existing

    def admin(self, tid):
        u=self.db.get_user(tid)
        if temporary_admin(tid):return bool(u and u["active"] and u["role"]!="blocked")
        return is_office_admin(tid,self.primary_tester) and (not u or (u["active"] and u["role"]!="blocked"))

    def buttons(self,tid):
        rows=[[{"text":"🏗 Відкрити БудКонтроль","web_app":{"url":APP_URL}}]]
        rows.append([{"text":"Код для браузера","callback_data":"site"},{"text":"Мій профіль","callback_data":"profile"}])
        if self.admin(tid):
            rows.append([{"text":"👥 Працівники та ролі","callback_data":"staff:0"},{"text":"＋ Додати","callback_data":"add"}])
        elif not self.db.login_profile(tid):
            rows.append([{"text":"Запросити доступ","callback_data":"apply"}])
        return {"inline_keyboard":rows}

    def home(self,tid):
        u=self.db.login_profile(tid)
        title="Адміністратор" if self.admin(tid) else "Тестер" if u and u.get("training_only") else ROLE_LABELS[u["role"]] if u else "Немає доступу"
        self.send(tid,f"<b>БудКонтроль</b> · {title}\nTelegram ID: <code>{tid}</code>\n\nЗаявки, оплати й звіти відкриваються в застосунку. Сповіщення надходитимуть сюди.",self.buttons(tid))

    def issue_code(self,tid):
        if not self.db.login_profile(tid):
            return self.home(tid)
        code=self.db.web_token(tid)
        link=urllib.parse.urljoin(APP_URL,"/")+"#login="+code
        self.send(tid,f"Одноразовий код: <code>{code}</code>\n\nВідкрийте сайт і натисніть «Увійти». Код підставиться автоматично.\n\nДіє 5 хвилин. Не пересилайте код або посилання.",
                  {"inline_keyboard":[[{"text":"Відкрити сайт БудКонтроль","url":link}]]})

    def staff(self,tid,page=0):
        users=self.db.list_users(only_active=False)
        seen={x["tg_id"] for x in users}
        for key,name in OFFICE_ADMINS.items():
            raw=self.primary_tester if key=="primary" else key
            if raw.isdigit() and int(raw) not in seen:
                users.append(dict(tg_id=int(raw),full_name=name,role="administrator"))
        page=min(page,max(0,(len(users)-1)//8))
        rows=[]
        for x in users[page*8:page*8+8]:
            name=x["full_name"][:28]
            role="Адміністратор" if is_office_admin(x["tg_id"],self.primary_tester) else ROLE_LABELS.get(x["role"],x["role"])
            rows.append([(f"{name} · {role}",f"person:{x['tg_id']}")])
        nav=[]
        if page:nav.append(("←",f"staff:{page-1}"))
        if (page+1)*8<len(users):nav.append(("→",f"staff:{page+1}"))
        self.send(tid,"<b>Працівники та ролі</b>\nОберіть профіль або введіть /user level ID.",ikb(rows+[nav,[("＋ Додати за ID","add"),("Головна","profile")]]))

    def person(self,tid,target,choice=None):
        if not self.admin(tid) or not 0<target<2**53:raise ValueError("Недоступно")
        if target==tid and temporary_admin(tid):raise ValueError("Тимчасовий доступ не дозволяє змінювати власну роль.")
        if target!=tid and (target in ADMIN_IDS or is_office_admin(target,self.primary_tester)):
            raise ValueError("Захищений профіль адміністратора.")
        u=self.db.get_user(target)
        if not u and target==tid:
            u=dict(full_name=OFFICE_ADMINS.get(str(tid)) or OFFICE_ADMINS["primary"],role="",engineer="")
        if not u:raise ValueError("Профіль не знайдено. Введіть /user add ID Прізвище Ім’я.")
        label=f"<b>{esc(u['full_name'])}</b> · <code>{target}</code>\n{ROLE_LABELS.get(u['role'],'')} {esc(u['engineer'])}"
        options={"manager":"Керуючий (ГІП)","engineerS":"ГІП · Саша","engineerO":"ГІП · Олег","pto":"ПТО","accountant":"Бухгалтер","foreman":"Прораб","blocked":"Видалити доступ"}
        if target==tid:
            options.pop("blocked")
            label+="\nВласна робоча роль · /admin res — повернутися до адміністратора"
        if not choice:
            buttons=[(name,f"role:{target}:{key}") for key,name in options.items()]
            buttons.append(("✏️ Змінити ПІБ",f"role:{target}:rename"))
            return self.send(tid,label+"\nОберіть нову роль.",ikb([buttons[i:i+2] for i in range(0,len(buttons),2)]+[[("До списку","staff:0")]]))
        if choice=="rename":
            self.db.set_state(tid,"staff","rename",dict(id=target,newRole="keep",oldRole=u["role"],
                oldEngineer=u["engineer"],oldName=u["full_name"],expires=time.time()+300))
            return self.send(tid,label+"\nНадішліть новий ПІБ. Роль залишиться без змін. /cancel — скасувати.")
        if choice=="foreman":
            return self.send(tid,label+"\nПрораб · Оберіть головного інженера.",ikb([
                [("Саша",f"role:{target}:teamS"),("Олег",f"role:{target}:teamO")],
                [("До ролей",f"person:{target}")]]))
        engineer={"teamS":"Саша","teamO":"Олег"}.get(choice,"")
        if engineer:
            choice="foreman"
            options[choice]+=" · Головний інженер: "+engineer
        if choice not in options:raise ValueError("Оберіть роль кнопкою.")
        nonce=secrets.token_hex(8)
        data=dict(id=target,newRole=choice,
                  engineer=engineer,oldRole=u["role"],oldEngineer=u["engineer"],
                  nonce=nonce,expires=time.time()+300)
        self.db.set_state(tid,"staff","confirm",data)
        note="Історія збережеться. Усі сеанси працівника завершаться." if choice=="blocked" else "Зміна стосується робочої системи."
        self.send(tid,label+"\n\n"+options[choice]+"?\n"+note,ikb([[("Підтвердити","confirm:"+nonce),("Скасувати","cancel")]]))

    def add_pending(self,target,name):
        if not 0<target<2**53 or not name.strip() or len(name)>100:raise ValueError("Перевірте ID та ПІБ.")
        if target in ADMIN_IDS or is_office_admin(target,self.primary_tester):raise ValueError("Захищений профіль.")
        with self.db.lock:
            return self.db.conn.execute("INSERT INTO users(tg_id,full_name,role,created_at) VALUES(?,?,'pending',?) ON CONFLICT(tg_id) DO NOTHING",(target,name.strip(),now_utc_iso())).rowcount

    def process_update(self,upd):
        if "callback_query" in upd:self.handle_callback(upd["callback_query"])
        elif "message" in upd:self.handle_message(upd["message"])

    def handle_message(self,msg):
        tg=msg.get("from",{})
        tid=tg.get("id")
        if not tid or msg.get("chat",{}).get("type")!="private" or msg["chat"]["id"]!=tid:return
        text=(msg.get("text") or "").strip()
        self.ensure_admin_if_listed(tg)
        if text in ("/admin res","🛡 Відновити адміна"):
            if not self.sync_office_user(tid,restore=True):
                return self.send(tid,"Недостатньо прав.",{"remove_keyboard":True})
            self.send(tid,"Кабінет адміністратора відновлено. Закрийте й відкрийте Mini App знову.")
            return self.menu(tid)
        if text.startswith("/start") or text in ("/app","/test","/cancel"):return self.menu(tid)
        if self.admin(tid):
            text={"👥 Працівники та ролі":"/user","＋ Додати працівника":"/user add","🔑 Код для браузера":"/site"}.get(text,text)
        if text=="/site":return self.issue_code(tid)
        if text=="/id":return self.send(tid,f"Telegram ID: <code>{tid}</code>")
        state=self.db.get_state(tid)
        if not self.admin(tid):return self.menu(tid)
        try:
            if state and state['flow']=='staff' and state['step']=='rename' and not text.startswith('/') and text!="👤 Моя роль":
                d=state["data"]
                if time.time()>d["expires"]:
                    self.db.clear_state(tid)
                    raise ValueError("Час вийшов. Відкрийте /user ще раз.")
                d.update(newName=staff_name(text),nonce=secrets.token_hex(8))
                self.db.set_state(tid,"staff","confirm",d)
                return self.send(tid,f"Змінити ПІБ: {esc(d['oldName'])} → {esc(d['newName'])}?",
                    ikb([[("Підтвердити","confirm:"+d["nonce"]),("Скасувати","cancel")]]))
            if state and state['flow']=='staff' and state['step']=='add'  and not text.startswith('/'):
                text="/user add "+text
            if text in ("/admin role","👤 Моя роль"):
                self.db.clear_state(tid)
                return self.person(tid,tid)
            if text in ("/user","/user level"):return self.staff(tid)
            if text=="/user add":
                self.db.set_state(tid,"staff","add",{})
                return self.send(tid,"Надішліть Telegram ID і ПІБ через пробіл.")
            m=re.fullmatch(r"/user (add|level|delete) ([1-9][0-9]{0,15})(?: (.+))?",text)
            if not m:
                if text.startswith("/user"):return self.send(tid,"/user add ID ПІБ\n/user level ID\n/user delete ID")
                return self.menu(tid)
            action,raw,name=m.groups()
            target=int(raw)
            if action=="add":
                self.add_pending(target,name or "")
                self.db.clear_state(tid)
            self.person(tid,target,"blocked" if action=="delete" else None)
        except ValueError as e:self.send(tid,esc(str(e)))

    def handle_callback(self,cb):
        tid=cb.get("from",{}).get("id")
        chat=cb.get("message",{}).get("chat",{})
        data=cb.get("data","")
        if not tid or chat.get("type")!="private" or chat.get("id")!=tid:return
        self.answer_cb(cb["id"])
        try:
            if data=="site":return self.issue_code(tid)
            if data=="profile":return self.home(tid)
            if data=="apply":
                if self.db.get_user(tid) or self.db.login_profile(tid):return self.send(tid,"Профіль уже існує. Зверніться до адміністратора.")
                sender=cb["from"]
                name=" ".join(filter(None,[sender.get("first_name"),sender.get("last_name")]))[:100] or str(tid)
                if self.add_pending(tid,name):
                    admins={int(x) for x in OFFICE_ADMINS if x.isdigit()}
                    if self.primary_tester and "primary" in OFFICE_ADMINS:admins.add(int(self.primary_tester))
                    for target in admins:
                        if self.admin(target):self.send(target,f"Запит на доступ · {esc(name)} · {tid}",ikb([[("Розглянути",f"person:{tid}")]]))
                return self.send(tid,"Запит передано адміністраторам.")
            if not self.admin(tid):return self.menu(tid)
            if data=="add":
                self.db.set_state(tid,"staff","add",{})
                return self.send(tid,"Надішліть Telegram ID і ПІБ через пробіл. Потім оберіть роль.\n/cancel — скасувати.")
            if data=="cancel":
                self.db.clear_state(tid)
                return self.staff(tid)
            if re.fullmatch(r"staff:\d{1,8}",data):return self.staff(tid,int(data.split(":")[1]))
            if re.fullmatch(r"person:\d{1,16}",data):return self.person(tid,int(data.split(":")[1]))
            if re.fullmatch(r"role:\d{1,16}:[a-zA-Z]+",data):
                _,target,role=data.split(":")
                return self.person(tid,int(target),role)
            if data.startswith("confirm:"):
                state=self.db.get_state(tid)
                if not state or state['flow']!='staff' or state['step']!='confirm' or state["data"]["nonce"]!=data[8:] or time.time()>state["data"]["expires"]:
                    raise ValueError("Підтвердження застаріло. Відкрийте /user ще раз.")
                d=state["data"]
                self.db.clear_state(tid)
                change_staff(self.db,dict(tg_id=tid,role="administrator",office_admin=True),d,self.primary_tester)
                if d["newRole"]=="keep":
                    return self.send(tid,"ПІБ оновлено: "+esc(d["newName"]),ikb([[("Працівники","staff:0")]]))
                if d["id"]==tid:
                    return self.send(tid,"Ваша робоча роль: "+ROLE_LABELS[d["newRole"]]+". Відкрийте Mini App заново. Повернутися до адміністратора — /admin res.",self.buttons(tid))
                return self.send(tid,f"Доступ оновлено · {ROLE_LABELS[d['newRole']]}",ikb([[("Працівники","staff:0")]]))
            self.home(tid)
        except ValueError as e:self.send(tid,esc(str(e)))

    def sync_contacts(self):
        while not self.stop_event.is_set():
            for key in OFFICE_ADMINS:
                uid=self.primary_tester if key=="primary" else key
                if not uid.isdigit():continue
                try:
                    profile=self.tg.call("getChat",{"chat_id":int(uid)},timeout=5)
                    if profile.get("id")!=int(uid) or profile.get("type")!="private":continue
                    name=profile.get("username") or ""
                    with self.db.lock:
                        v23.put(self.db,"contact:"+uid,dict(username=name,updated=time.time()))
                except Exception:
                    log.warning("Не вдалося оновити контакт адміністратора")
            self.stop_event.wait(3600)

    def notifications(self):
        while not self.stop_event.wait(3):
            try:
                with self.db.lock:
                    rows=self.db.conn.execute("SELECT key,value FROM meta WHERE key LIKE 'notice:%' ORDER BY key LIMIT 25").fetchall()
                for key,value in [(row[0],row[1]) for row in rows]:
                    n=json.loads(value)
                    tid=n["uid"]
                    u=self.db.get_user(tid)
                    if u and ((u["active"] and u["role"]==n["role"]) or n["role"]=="blocked" and not u["active"]):
                        req=self.db.get_request(n["id"]) if n.get("own") else None
                        if not n.get("own") or (req and req["person_tg_id"]==tid):
                            try:
                                self.tg.call("sendMessage",{"chat_id":tid,"text":n["text"],"disable_notification":silent_delivery(),"reply_markup":self.buttons(tid)},timeout=10)
                            except TelegramError as e:
                                if e.code not in (400,403):raise
                    with self.db.lock:self.db.conn.execute("DELETE FROM meta WHERE key=?",(key,))
            except Exception:
                log.warning("Повторна спроба доставки сповіщень")
                self.stop_event.wait(10)

    def configure(self):
        commands=[dict(command=k,description=v) for k,v in [("start","Головне меню"),("app","Відкрити БудКонтроль"),("site","Код для браузера"),("id","Мій Telegram ID")]]
        self.tg.call("setMyCommands",{"commands":commands},timeout=10)
        self.tg.call("setChatMenuButton",{"menu_button":{"type":"web_app","text":"БудКонтроль","web_app":{"url":APP_URL}}},timeout=10)
        log.info("Mini App menu configured")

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
        for uid in (self.primary_tester,"1885736974"):
            if uid.isdigit():self.sync_office_user(int(uid))
        try:self.configure()
        except Exception:log.warning("Telegram menu configuration failed")
        threading.Thread(target=self.sync_contacts,daemon=True).start()
        threading.Thread(target=self.notifications,daemon=True).start()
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
    pin = ""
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
