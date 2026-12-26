from __future__ import annotations

import threading
from collections.abc import Iterator
from contextlib import contextmanager

import psycopg

from app.core.config import settings
from app.core.connection import Connection
from app.core.db import SCHEMA, TRAINING_SCHEMA


class Database:
    """З'єднання та транзакції однієї схеми: робочої або навчальної. Запити лежать у репозиторіях."""

    def __init__(self, schema: str = SCHEMA) -> None:
        for directory in (settings.DATA_DIR, settings.UPLOADS_DIR, settings.BACKUPS_DIR):
            directory.mkdir(parents=True, exist_ok=True)
        self.is_training = schema == TRAINING_SCHEMA
        self.lock = threading.RLock()
        self.conn = Connection(schema)
        if self.conn.execute("SELECT to_regclass('alembic_version')").fetchone()[0] is None:
            self.conn.close()
            raise RuntimeError("Базу не підготовлено. Виконайте в папці backend: alembic upgrade head")
        self.conn.execute("INSERT INTO meta(key, value) VALUES('next_request_id', '1047') ON CONFLICT DO NOTHING")

    @contextmanager
    def transaction(self) -> Iterator[None]:
        with self.lock:
            self.conn.begin_write()
            try:
                yield
                self.conn.commit()
            except BaseException:
                try:
                    self.conn.rollback()
                except psycopg.Error:
                    pass
                raise

    @contextmanager
    def read_snapshot(self) -> Iterator[None]:
        """Узгоджене читання кількох таблиць."""
        with self.lock:
            self.conn.begin_read()
            try:
                yield
            finally:
                self.conn.rollback()

    def close(self) -> None:
        with self.lock:
            self.conn.close()
