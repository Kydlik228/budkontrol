"""З'єднання з PostgreSQL."""
from __future__ import annotations

from typing import Any

import psycopg

from app.core.config import settings
from app.core.db import SCHEMA, TRAINING_SCHEMA

# Спільне блокування запису для вебсервера та бота, окреме для кожної схеми.
WRITE_LOCKS = {SCHEMA: 46127521, TRAINING_SCHEMA: 46127522}


class Record(dict):
    """Рядок результату: доступ за назвою колонки або за номером."""

    def __getitem__(self, key):
        return tuple(self.values())[key] if isinstance(key, int) else super().__getitem__(key)


def record_factory(cursor):
    names = [column.name for column in cursor.description or ()]
    return lambda values: Record(zip(names, values))


def connect(schema: str) -> psycopg.Connection[Any]:
    if not settings.DATABASE_URL:
        raise RuntimeError("Не задано DATABASE_URL у .env")
    return psycopg.connect(
        settings.DATABASE_URL,
        autocommit=True,
        connect_timeout=12,
        row_factory=record_factory,
        application_name="budkontrol",
        prepare_threshold=None,
        options=f"-c search_path={schema} -c statement_timeout=60000",
    )


class Connection:
    """Відновлює втрачене з'єднання, якщо воно обірвалося не посеред запису."""

    def __init__(self, schema: str) -> None:
        self.schema = schema
        self.raw = connect(schema)
        self.writing = False

    def execute(self, sql: str, args=()):
        if self.raw.closed:
            if self.writing:
                raise RuntimeError("Transaction interrupted")
            self.raw = connect(self.schema)
        return self.raw.execute(sql, tuple(args) or None)

    def begin_read(self) -> None:
        self.execute("BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY")

    def begin_write(self) -> None:
        self.execute("BEGIN READ WRITE")
        self.writing = True
        try:
            self.execute("SELECT pg_advisory_xact_lock(%s)", (WRITE_LOCKS[self.schema],))
        except Exception:
            self.rollback()
            raise

    def commit(self) -> None:
        self.execute("COMMIT")
        self.writing = False

    def rollback(self) -> None:
        self.writing = False
        if not self.raw.closed:
            self.raw.execute("ROLLBACK")

    def close(self) -> None:
        self.raw.close()
