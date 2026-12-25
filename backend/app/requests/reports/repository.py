from __future__ import annotations

from typing import Any

from app.core.database import Database


class ReportRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def get(self, request_id: int, report_id: str) -> dict[str, Any] | None:
        row = self.db.conn.execute(
            "SELECT * FROM reports WHERE id=? AND request_id=?", (report_id, request_id)
        ).fetchone()
        return dict(row) if row else None

    def get_by_request(self, request_id: int) -> list[dict[str, Any]]:
        rows = self.db.conn.execute(
            "SELECT * FROM reports WHERE request_id=? ORDER BY date, id", (request_id,)
        ).fetchall()
        return [dict(row) for row in rows]

    def total(self, request_id: int, state: str) -> int:
        return int(self.db.conn.execute(
            "SELECT COALESCE(SUM(amount_kop), 0) FROM reports WHERE request_id=? AND state=?", (request_id, state)
        ).fetchone()[0])

    def set_review(self, report_id: str, state: str, review_at: str, comment: str) -> None:
        self.db.conn.execute(
            "UPDATE reports SET state=?, review_at=?, comment=? WHERE id=?", (state, review_at, comment, report_id)
        )

    def add(self, report_id: str, request_id: int, amount_kop: int, date: str, note: str, created_by: str) -> None:
        self.db.conn.execute(
            """INSERT INTO reports(id, request_id, amount_kop, date, note, state, review_at, comment, created_by)
               VALUES(?, ?, ?, ?, ?, 'pending', NULL, '', ?)""",
            (report_id, request_id, amount_kop, date, note, created_by),
        )

    def save(self, report_id: str, request_id: int, amount_kop: int, date: str, note: str, state: str,
             review_at: str | None, comment: str, created_by: str) -> None:
        self.db.conn.execute(
            """INSERT INTO reports(id, request_id, amount_kop, date, note, state, review_at, comment, created_by)
               VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(id) DO UPDATE SET
                 amount_kop=excluded.amount_kop, date=excluded.date, note=excluded.note, state=excluded.state,
                 review_at=excluded.review_at, comment=excluded.comment
               WHERE reports.request_id=excluded.request_id""",
            (report_id, request_id, amount_kop, date, note, state, review_at, comment, created_by),
        )
