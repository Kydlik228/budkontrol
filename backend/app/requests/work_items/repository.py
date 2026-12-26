from __future__ import annotations

from typing import Any

from app.core.database import Database


class WorkItemRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def get_by_request(self, request_id: int) -> list[dict[str, Any]]:
        rows = self.db.conn.execute(
            "SELECT * FROM work_items WHERE request_id=%s ORDER BY pos, id", (request_id,)
        ).fetchall()
        return [dict(row) for row in rows]

    def replace(self, request_id: int, items: list[dict[str, Any]]) -> None:
        self.db.conn.execute("DELETE FROM work_items WHERE request_id=%s", (request_id,))
        for pos, item in enumerate(items, 1):
            self.db.conn.execute(
                "INSERT INTO work_items(request_id, pos, title, unit, quantity, price_kop) VALUES(%s, %s, %s, %s, %s, %s)",
                (request_id, pos, item["title"], item["unit"], item["quantity"], item.get("price_kop")),
            )
