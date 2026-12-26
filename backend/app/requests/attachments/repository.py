from __future__ import annotations

from typing import Any

from app.core.database import Database


class AttachmentRepository:
    """Файли старих заявок. Нові вкладення зберігаються в meta разом із заявкою."""

    def __init__(self, db: Database) -> None:
        self.db = db

    def get_by_request(self, request_id: int) -> list[dict[str, Any]]:
        rows = self.db.conn.execute(
            "SELECT * FROM attachments WHERE request_id=%s ORDER BY id", (request_id,)
        ).fetchall()
        return [dict(row) for row in rows]
