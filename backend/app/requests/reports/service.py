from __future__ import annotations

import uuid
from typing import Any

from app.common.dates import now_utc_iso
from app.common.money import fmt_money
from app.core.database import Database
from app.requests.history.repository import HistoryRepository
from app.requests.refunds.repository import RefundRepository
from app.requests.reports.repository import ReportRepository
from app.requests.requests.service import RequestService


class ReportService:
    def __init__(self, db: Database, repo: ReportRepository, refund_repo: RefundRepository,
                 history_repo: HistoryRepository, request_service: RequestService) -> None:
        self.db = db
        self.repo = repo
        self.refund_repo = refund_repo
        self.history_repo = history_repo
        self.request_service = request_service

    def create(self, request_id: int, actor: dict[str, Any], amount_kop: int, note: str,
               report_id: str | None = None) -> str:
        report_id = report_id or f"r_{uuid.uuid4().hex[:12]}"
        with self.db.transaction():
            request = self.request_service.get_active(request_id, works_only=True)
            if actor["role"] == "foreman" and request["person_tg_id"] != actor["tg_id"]:
                raise ValueError("Ви не є автором цієї заявки.")
            available_kop = (
                request["approved_kop"]
                - self.repo.total(request_id, "accepted")
                - self.repo.total(request_id, "pending")
                - self.refund_repo.total(request_id)
            )
            if available_kop <= 0:
                raise ValueError("За цією заявкою зараз немає доступної суми для звітування.")
            if not 0 < amount_kop <= available_kop:
                raise ValueError(f"Сума звіту має бути від 0,01 ₴ до {fmt_money(available_kop)}.")
            self.repo.add(report_id, request_id, amount_kop, now_utc_iso(), note.strip(), actor["full_name"])
            self.history_repo.add(
                request_id, actor["full_name"], actor["role"], f"Подано звіт {fmt_money(amount_kop)}"
            )
        return report_id

    def review(self, request_id: int, report_id: str, actor: dict[str, Any], accept: bool, comment: str = "") -> None:
        comment = (comment or "").strip()
        if not accept and not comment:
            raise ValueError("Вкажіть причину повернення звіту.")
        with self.db.transaction():
            report = self.repo.get(request_id, report_id)
            if not report:
                raise ValueError("Звіт не знайдено.")
            if report["state"] != "pending":
                raise ValueError("Цей звіт уже перевірено.")
            self.repo.set_review(report_id, "accepted" if accept else "rejected", now_utc_iso(), comment)
            action = f"{'Погоджено' if accept else 'Повернуто'} звіт {fmt_money(report['amount_kop'])}"
            self.history_repo.add(
                request_id, actor["full_name"], actor["role"], action + (f": {comment}" if comment else "")
            )
