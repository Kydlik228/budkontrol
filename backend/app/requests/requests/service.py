from __future__ import annotations

from typing import Any

from app.common.constants import ENGINEER_BY_ROLE
from app.common.dates import now_utc_iso, today_kyiv
from app.common.money import fmt_money
from app.core.database import Database
from app.projects.service import ProjectService
from app.requests.history.repository import HistoryRepository
from app.requests.requests.repository import RequestRepository
from app.requests.requests.utils import is_reimbursement, summarize_work_items
from app.requests.work_items.repository import WorkItemRepository


class RequestService:
    def __init__(self, db: Database, repo: RequestRepository, work_item_repo: WorkItemRepository,
                 history_repo: HistoryRepository, project_service: ProjectService) -> None:
        self.db = db
        self.repo = repo
        self.work_item_repo = work_item_repo
        self.history_repo = history_repo
        self.project_service = project_service

    # -- Читання ------------------------------------------------------------

    def get(self, request_id: int) -> dict[str, Any] | None:
        return self.repo.get(request_id)

    def get_visible(self, user: dict[str, Any] | None = None, ids: list[int] | None = None,
                    with_cancelled: bool = False) -> list[dict[str, Any]]:
        """Заявки, які бачить користувач. Без користувача або в навчальному режимі – усі."""
        requests = self.repo.get_all(ids, with_cancelled)
        if not user or user.get("tester"):
            return requests
        if user["role"] == "foreman":
            return [r for r in requests if r["person_tg_id"] == user["tg_id"]]
        team = ENGINEER_BY_ROLE.get(user["role"])
        return [r for r in requests if r["engineer"] == team] if team else requests

    def is_owned(self, request_id: int, user: dict[str, Any]) -> bool:
        row = self.repo.get_row(request_id)
        return bool(row and row["person_tg_id"] == user["tg_id"])

    def get_active(self, request_id: int, *, works_only: bool = False) -> dict[str, Any]:
        row = self.repo.get_row(request_id)
        if not row:
            raise ValueError("Заявку не знайдено.")
        if works_only and is_reimbursement(row):
            raise ValueError("Для операцій із чеками відкрийте сайт через /site.")
        return row

    # -- Зміни --------------------------------------------------------------

    def create(self, user: dict[str, Any], project: str, executor: str, work_items: list[dict[str, Any]],
               description: str = "", due_date: str | None = None) -> dict[str, Any]:
        summary = summarize_work_items(work_items)
        with self.db.transaction():
            if not self.project_service.is_allowed(project, user):
                raise ValueError("Об’єкт іншої команди.")
            request_id = self.repo.next_id()
            self.repo.insert(request_id, {
                "project": project,
                "person_tg_id": user["tg_id"],
                "person": user["full_name"],
                "engineer": user.get("engineer", ""),
                "executor": executor.strip(),
                "category": "Роботи",
                "stage": "new",
                "created_at": now_utc_iso(),
                "due_date": due_date or today_kyiv(),
                "description": description.strip(),
                **summary,
            })
            self.work_item_repo.replace(request_id, work_items)
            self._log(request_id, user, f"Подано заявку на {self._total(summary, work_items)}")
        return self._reload(request_id)

    def resubmit(self, request_id: int, user: dict[str, Any], executor: str, work_items: list[dict[str, Any]],
                 description: str) -> dict[str, Any]:
        summary = summarize_work_items(work_items)
        with self.db.transaction():
            row = self.get_active(request_id, works_only=True)
            if row["person_tg_id"] != user["tg_id"]:
                raise ValueError("Ви не є автором цієї заявки.")
            if row["stage"] != "returned":
                raise ValueError("Виправляти можна лише заявку на доопрацюванні.")
            self.repo.update(request_id, {
                "executor": executor.strip(), "description": description.strip(), "stage": "new", "note": "", **summary,
            })
            self.work_item_repo.replace(request_id, work_items)
            self._log(request_id, user, f"Повторно подано заявку на {self._total(summary, work_items)}")
        return self._reload(request_id)

    def approve(self, request_id: int, actor: dict[str, Any], approved_kop: int, note: str = "") -> dict[str, Any]:
        note = note.strip()
        with self.db.transaction():
            row = self.get_active(request_id, works_only=True)
            if row["stage"] != "new":
                raise ValueError("Заявка вже оброблена.")
            if not 0 < approved_kop <= row["amount_kop"]:
                raise ValueError(f"Погоджена сума має бути від 0,01 ₴ до {fmt_money(row['amount_kop'])}.")
            self.repo.update(request_id, {
                "approved_kop": approved_kop, "stage": "approved", "review_at": now_utc_iso(), "note": note,
            })
            self._log(request_id, actor, f"Погоджено {fmt_money(approved_kop)}" + (f": {note}" if note else ""))
        return self._reload(request_id)

    def return_for_changes(self, request_id: int, actor: dict[str, Any], note: str) -> dict[str, Any]:
        reason = (note or "").strip()
        if not reason:
            raise ValueError("Вкажіть причину повернення.")
        with self.db.transaction():
            if self.get_active(request_id)["stage"] != "new":
                raise ValueError("Заявка вже не перебуває на погодженні.")
            self.repo.update(request_id, {"stage": "returned", "note": reason, "review_at": now_utc_iso()})
            self._log(request_id, actor, f"Повернуто на доопрацювання: {reason}")
        return self._reload(request_id)

    # -- Допоміжне ----------------------------------------------------------

    @staticmethod
    def _total(summary: dict[str, Any], work_items: list[dict[str, Any]]) -> str:
        return f"{fmt_money(summary['amount_kop'])} · {len(work_items)} поз."

    def _log(self, request_id: int, actor: dict[str, Any], action: str) -> None:
        self.history_repo.add(request_id, actor["full_name"], actor["role"], action)

    def _reload(self, request_id: int) -> dict[str, Any]:
        request = self.repo.get(request_id)
        if not request:
            raise ValueError("Заявку не знайдено.")
        return request
