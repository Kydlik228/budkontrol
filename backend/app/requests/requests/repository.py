from __future__ import annotations

from typing import Any

from app.core.database import Database
from app.requests.attachments.repository import AttachmentRepository
from app.requests.history.repository import HistoryRepository
from app.requests.payments.repository import PaymentRepository
from app.requests.refunds.repository import RefundRepository
from app.requests.reports.repository import ReportRepository
from app.requests.requests.utils import apply_balances
from app.requests.work_items.repository import WorkItemRepository

NOT_CANCELLED = "NOT EXISTS (SELECT 1 FROM meta WHERE key='cancel:' || CAST(requests.id AS TEXT))"
FIRST_REQUEST_ID = 1047


class RequestRepository:
    def __init__(
        self,
        db: Database,
        work_items: WorkItemRepository,
        payments: PaymentRepository,
        reports: ReportRepository,
        refunds: RefundRepository,
        attachments: AttachmentRepository,
        history: HistoryRepository,
    ) -> None:
        self.db = db
        self.work_items = work_items
        self.payments = payments
        self.reports = reports
        self.refunds = refunds
        self.attachments = attachments
        self.history = history

    def next_id(self) -> int:
        """Викликати лише всередині транзакції."""
        last = self.db.conn.execute(
            "SELECT COALESCE(MAX(id), %s) FROM requests", (FIRST_REQUEST_ID - 1,)
        ).fetchone()[0]
        row = self.db.conn.execute("SELECT value FROM meta WHERE key='next_request_id'").fetchone()
        request_id = max(int(row[0]) if row else FIRST_REQUEST_ID, int(last) + 1)
        self.db.conn.execute(
            "INSERT INTO meta(key, value) VALUES('next_request_id', %s)"
            " ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (str(request_id + 1),),
        )
        return request_id

    def get_row(self, request_id: int) -> dict[str, Any] | None:
        """Рядок заявки без пов'язаних записів. Заявки з кошика не повертає."""
        with self.db.lock:
            row = self.db.conn.execute(
                f"SELECT * FROM requests WHERE id=%s AND {NOT_CANCELLED}", (request_id,)
            ).fetchone()
        return dict(row) if row else None

    def get(self, request_id: int) -> dict[str, Any] | None:
        with self.db.lock:
            row = self.get_row(request_id)
            return self._load_related(row) if row else None

    def get_owner_and_stage(self, request_id: int) -> tuple[int | None, str] | None:
        """Працює також для заявок у кошику."""
        with self.db.lock:
            row = self.db.conn.execute(
                "SELECT person_tg_id, stage FROM requests WHERE id=%s", (request_id,)
            ).fetchone()
        return (row[0], row[1]) if row else None

    def get_all(self, ids: list[int] | None = None, with_cancelled: bool = False) -> list[dict[str, Any]]:
        if ids is not None and not ids:
            return []
        sql = "SELECT * FROM requests WHERE " + ("1=1" if with_cancelled else NOT_CANCELLED)
        if ids is not None:
            sql += " AND id IN (" + ",".join("%s" for _ in ids) + ")"
        with self.db.lock:
            rows = self.db.conn.execute(sql + " ORDER BY id DESC", tuple(ids or ())).fetchall()
            return [self._load_related(dict(row)) for row in rows]

    def insert(self, request_id: int, values: dict[str, Any]) -> None:
        columns = ",".join(("id", *values))
        marks = ",".join("%s" for _ in range(len(values) + 1))
        self.db.conn.execute(f"INSERT INTO requests({columns}) VALUES({marks})", (request_id, *values.values()))

    def update(self, request_id: int, values: dict[str, Any]) -> None:
        assignments = ",".join(f"{name}=%s" for name in values)
        self.db.conn.execute(f"UPDATE requests SET {assignments} WHERE id=%s", (*values.values(), request_id))

    def _load_related(self, request: dict[str, Any]) -> dict[str, Any]:
        request_id = request["id"]
        request["work_items"] = self.work_items.get_by_request(request_id)
        request["payments"] = self.payments.get_by_request(request_id)
        request["reports"] = self.reports.get_by_request(request_id)
        request["refunds"] = self.refunds.get_by_request(request_id)
        request["attachments"] = self.attachments.get_by_request(request_id)
        request["history"] = self.history.get_by_request(request_id)
        for report in request["reports"]:
            report["files"] = [f for f in request["attachments"] if f["report_id"] == report["id"]]
        return apply_balances(request)
