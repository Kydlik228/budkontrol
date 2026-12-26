from __future__ import annotations

from typing import Any

from app.common.constants import ROLE_LABELS
from app.common.dates import now_utc_iso
from app.core.database import Database


class HistoryRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def get_by_request(self, request_id: int) -> list[dict[str, Any]]:
        rows = self.db.conn.execute("SELECT * FROM history WHERE request_id=%s ORDER BY id", (request_id,)).fetchall()
        return [dict(row) for row in rows]

    def add(self, request_id: int, actor: str, role: str, action: str) -> None:
        label = "Адміністратор" if role == "administrator" else ROLE_LABELS.get(role, role)
        self.db.conn.execute(
            "INSERT INTO history(request_id, date, actor, role, action) VALUES(%s, %s, %s, %s, %s)",
            (request_id, now_utc_iso(), actor, label, action),
        )

    def first_actor(self, request_id: int) -> str | None:
        row = self.db.conn.execute(
            "SELECT actor FROM history WHERE request_id=%s ORDER BY id LIMIT 1", (request_id,)
        ).fetchone()
        return row[0] if row else None
