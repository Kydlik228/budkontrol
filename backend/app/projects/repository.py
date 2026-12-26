from __future__ import annotations

from typing import Any

from app.core.database import Database


class ProjectRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def get_all(self) -> list[dict[str, Any]]:
        with self.db.lock:
            return [dict(row) for row in self.db.conn.execute("SELECT * FROM projects ORDER BY id").fetchall()]

    def exists(self, name: str) -> bool:
        with self.db.lock:
            return bool(self.db.conn.execute("SELECT 1 FROM projects WHERE name=%s", (name,)).fetchone())

    def add(self, name: str, added_by: str, created_at: str) -> dict[str, Any]:
        with self.db.lock:
            return dict(self.db.conn.execute(
                "INSERT INTO projects(name, added_by, created_at) VALUES(%s, %s, %s) RETURNING *",
                (name, added_by, created_at),
            ).fetchone())
