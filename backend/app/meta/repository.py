from __future__ import annotations

import json
from typing import Any

from app.core.database import Database


class MetaRepository:
    """Таблиця «ключ – JSON»: команди об'єктів, додаткові дані заявок, черга сповіщень."""

    def __init__(self, db: Database) -> None:
        self.db = db

    def get(self, key: str, default: Any = None) -> Any:
        with self.db.lock:
            row = self.db.conn.execute("SELECT value FROM meta WHERE key=%s", (key,)).fetchone()
        return json.loads(row[0]) if row else default

    def put(self, key: str, value: Any) -> None:
        self.put_text(key, json.dumps(value, ensure_ascii=False))

    def get_text(self, key: str) -> str | None:
        with self.db.lock:
            row = self.db.conn.execute("SELECT value FROM meta WHERE key=%s", (key,)).fetchone()
        return row[0] if row else None

    def put_text(self, key: str, value: str) -> None:
        with self.db.lock:
            self.db.conn.execute(
                "INSERT INTO meta(key,value) VALUES(%s,%s) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (key, value),
            )

    def add_text(self, key: str, value: str) -> None:
        """Записує значення, лише якщо ключа ще немає."""
        with self.db.lock:
            self.db.conn.execute("INSERT INTO meta(key,value) VALUES(%s,%s) ON CONFLICT DO NOTHING", (key, value))

    def get_by_prefix(self, prefix: str, limit: int) -> list[tuple[str, str]]:
        with self.db.lock:
            rows = self.db.conn.execute(
                "SELECT key,value FROM meta WHERE key LIKE %s ORDER BY key LIMIT %s", (prefix + "%", limit)
            ).fetchall()
        return [(row[0], row[1]) for row in rows]

    def delete(self, key: str) -> None:
        with self.db.lock:
            self.db.conn.execute("DELETE FROM meta WHERE key=%s", (key,))
