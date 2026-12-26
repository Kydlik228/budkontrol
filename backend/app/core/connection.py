"""Підключення до PostgreSQL та SQLite зі спільним інтерфейсом execute()."""
from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

import psycopg

from app.core.config import settings

DDL = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")
PG_DDL = (
    DDL.replace("INTEGER PRIMARY KEY AUTOINCREMENT", "BIGSERIAL PRIMARY KEY")
    .replace(" INTEGER", " BIGINT")
    .replace(" REAL", " DOUBLE PRECISION")
)
TABLES = (
    "meta", "users", "projects", "requests", "work_items", "payments",
    "reports", "refunds", "attachments", "history", "user_states", "web_access",
    "credentials", "two_factor", "login_attempts",
)
# Спільне блокування запису для вебсервера та бота.
WRITE_LOCK_ID = 46127521


class Record(dict):
    """Рядок результату: доступ за назвою колонки або за номером."""

    def __getitem__(self, key):
        return tuple(self.values())[key] if isinstance(key, int) else super().__getitem__(key)


def record_factory(cursor):
    names = [column.name for column in cursor.description or ()]
    return lambda values: Record(zip(names, values))


def connect() -> psycopg.Connection[Any]:
    if not settings.DATABASE_URL:
        raise RuntimeError("Не задано DATABASE_URL у .env")
    return psycopg.connect(
        settings.DATABASE_URL,
        autocommit=True,
        connect_timeout=12,
        row_factory=record_factory,
        application_name="budkontrol",
        prepare_threshold=None,
        options="-c search_path=budkontrol -c statement_timeout=60000",
    )


def table_rows(raw, name: str) -> list[tuple]:
    return [tuple(row.values()) for row in raw.execute(f'SELECT * FROM "{name}" ORDER BY 1')]


class PostgresConnection:
    engine = "postgresql"

    def __init__(self, raw=None) -> None:
        self.raw = raw or connect()
        self.writing = False

    def execute(self, sql: str, args=()):
        if self.raw.closed:
            if self.writing:
                raise RuntimeError("Transaction interrupted")
            self.raw = connect()
        if sql == "BEGIN":
            sql = "BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY"
        result = self.raw.execute(sql.replace("?", "%s"), tuple(args) or None)
        if sql in ("ROLLBACK", "COMMIT"):
            self.writing = False
        return result

    def begin_write(self) -> None:
        self.execute("BEGIN READ WRITE")
        self.writing = True
        try:
            self.execute("SELECT pg_advisory_xact_lock(?)", (WRITE_LOCK_ID,))
        except Exception:
            self.rollback()
            raise

    def rollback(self) -> None:
        self.writing = False
        if not self.raw.closed:
            self.raw.execute("ROLLBACK")

    def close(self) -> None:
        self.raw.close()

    def backup(self, dest: sqlite3.Connection) -> None:
        """Переносна копія всіх таблиць у SQLite."""
        dest.executescript(DDL)
        with self.raw.transaction(), dest:
            self.raw.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            for name in TABLES:
                values = table_rows(self.raw, name)
                if values:
                    marks = ",".join(["?"] * len(values[0]))
                    dest.executemany(f'INSERT INTO "{name}" VALUES ({marks})', values)
                if dest.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0] != len(values):
                    raise RuntimeError("Incomplete backup")
            damaged = dest.execute("PRAGMA integrity_check").fetchone()[0] != "ok"
            if damaged or dest.execute("PRAGMA foreign_key_check").fetchone():
                raise RuntimeError("Backup validation failed")


def open_sqlite(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(path), check_same_thread=False, timeout=30, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.executescript("PRAGMA journal_mode=WAL; PRAGMA foreign_keys=ON; PRAGMA busy_timeout=5000;" + DDL)
    return conn


def open_connection(path: Path) -> PostgresConnection | sqlite3.Connection:
    if settings.use_postgres:
        conn = PostgresConnection()
        if not conn.execute("SELECT 1 FROM migration_state WHERE version=1").fetchone():
            raise RuntimeError("Базу не підготовлено. Виконайте alembic upgrade head.")
        return conn
    if path.with_suffix(".postgres-active").exists():
        raise RuntimeError("PostgreSQL required. Refusing stale SQLite fallback.")
    return open_sqlite(path)
