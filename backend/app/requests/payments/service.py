from __future__ import annotations

from typing import Any

from app.common.constants import PAY_METHODS
from app.common.dates import now_utc_iso, today_kyiv
from app.common.money import fmt_money
from app.core.database import Database
from app.requests.history.repository import HistoryRepository
from app.requests.payments.repository import PaymentRepository
from app.requests.requests.service import RequestService


class PaymentService:
    def __init__(self, db: Database, repo: PaymentRepository, history_repo: HistoryRepository,
                 request_service: RequestService) -> None:
        self.db = db
        self.repo = repo
        self.history_repo = history_repo
        self.request_service = request_service

    def add(self, request_id: int, actor: dict[str, Any], amount_kop: int, method: str, note: str = "",
            pay_date: str | None = None) -> None:
        note = note.strip()
        method = method if method in PAY_METHODS else PAY_METHODS[0]
        with self.db.transaction():
            request = self.request_service.get_active(request_id)
            if request["stage"] != "approved":
                raise ValueError("Оплачувати можна лише погоджену заявку.")
            due_kop = request["approved_kop"] - self.repo.total(request_id)
            if due_kop <= 0:
                raise ValueError("Цю заявку вже повністю оплачено.")
            if not 0 < amount_kop <= due_kop:
                raise ValueError(f"Сума має бути від 0,01 ₴ до {fmt_money(due_kop)}.")
            self.repo.add(
                request_id, amount_kop, pay_date or today_kyiv(), method, note, actor["full_name"], now_utc_iso()
            )
            self.history_repo.add(
                request_id, actor["full_name"], actor["role"],
                f"Зафіксовано видачу {fmt_money(amount_kop)} ({method})" + (f": {note}" if note else ""),
            )
