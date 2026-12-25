from __future__ import annotations

import sqlite3
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from app.core.config import settings
from app.core.connection import open_connection, open_sqlite


class Database:
    """З'єднання та транзакції. Запити до таблиць лежать у репозиторіях."""

    def __init__(self, path: Path, *, training: bool = False) -> None:
        for directory in (settings.DATA_DIR, settings.UPLOADS_DIR, settings.BACKUPS_DIR, path.parent):
            directory.mkdir(parents=True, exist_ok=True)
        self._setup(open_sqlite(path) if training else open_connection(path), path, training)

    @classmethod
    def from_connection(cls, conn: Any) -> Database:
        """База без файлів на диску, для перевірок у тимчасових таблицях."""
        db = cls.__new__(cls)
        db._setup(conn, None, False)
        return db

    def _setup(self, conn: Any, path: Path | None, training: bool) -> None:
        self.path = path
        self.is_training = training
        self.lock = threading.RLock()
        self.conn = conn
        self.conn.execute("INSERT INTO meta(key, value) VALUES('next_request_id', '1047') ON CONFLICT DO NOTHING")

    @property
    def engine(self) -> str:
        return getattr(self.conn, "engine", "sqlite")

    @contextmanager
    def transaction(self) -> Iterator[None]:
        with self.lock:
            if hasattr(self.conn, "begin_write"):
                self.conn.begin_write()
            else:
                self.conn.execute("BEGIN IMMEDIATE")
            try:
                yield
                self.conn.execute("COMMIT")
            except BaseException:
                try:
                    self.conn.rollback()
                except sqlite3.Error:
                    pass
                raise

    @contextmanager
    def read_snapshot(self) -> Iterator[None]:
        """Узгоджене читання кількох таблиць."""
        with self.lock:
            self.conn.execute("BEGIN")
            try:
                yield
            finally:
                self.conn.rollback()

    def close(self) -> None:
        with self.lock:
            self.conn.close()
