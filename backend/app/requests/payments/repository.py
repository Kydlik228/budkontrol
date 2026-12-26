from __future__ import annotations

from typing import Any

from app.core.database import Database


class PaymentRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def get_by_request(self, request_id: int) -> list[dict[str, Any]]:
        rows = self.db.conn.execute("SELECT * FROM payments WHERE request_id=%s ORDER BY id", (request_id,)).fetchall()
        return [dict(row) for row in rows]

    def total(self, request_id: int) -> int:
        return int(self.db.conn.execute(
            "SELECT COALESCE(SUM(amount_kop), 0) FROM payments WHERE request_id=%s", (request_id,)
        ).fetchone()[0])

    def add(self, request_id: int, amount_kop: int, pay_date: str, method: str, note: str,
            created_by: str, created_at: str) -> None:
        self.db.conn.execute(
            """INSERT INTO payments(request_id, amount_kop, pay_date, method, note, created_by, created_at)
               VALUES(%s, %s, %s, %s, %s, %s, %s)""",
            (request_id, amount_kop, pay_date, method, note, created_by, created_at),
        )
