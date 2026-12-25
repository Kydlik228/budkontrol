from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from app.auth.permissions import ensure_can_change
from app.common.errors import ConflictError, ForbiddenError, NotFoundError
from app.core.database import Database
from app.meta.repository import MetaRepository
from app.notifications.service import NotificationService
from app.office.snapshot import SnapshotService, restore_deadline
from app.requests.attachments.service import AttachmentService, Upload
from app.requests.operations.rules_engine import run_rules
from app.requests.requests.repository import RequestRepository
from app.users.users.repository import UserRepository

OPERATION_ROLES = ("administrator", "foreman", "pto", "accountant")
CREATE_ACTIONS = ("new", "newReceipt")
MAX_TARGETS = 10
# Поля без окремих колонок, зберігаються в meta під ключем v23:<id>.
EXTRA_FIELDS = (
    "kind", "receiptType", "receipts", "attachments", "archivedAttachments", "workFlags",
    "revisions", "corrections", "posting", "cancelledAt", "cancelledBy", "cancelledByRole",
)
CANCEL_FIELDS = ("stage", "cancelledAt", "cancelledBy", "cancelledByRole")
REPORT_COLUMNS = ("id", "date", "state", "amount", "note", "review", "comment", "files")


def hryvnia_to_kop(value: float) -> int:
    return round(value * 100)


class OperationService:
    """Виконує дії із заявками: правила перевіряє Node.js, результат зберігає база."""

    def __init__(
        self,
        db: Database,
        meta_repo: MetaRepository,
        user_repo: UserRepository,
        request_repo: RequestRepository,
        attachments: AttachmentService,
        snapshots: SnapshotService,
        notifications: NotificationService,
    ) -> None:
        self.db = db
        self.meta_repo = meta_repo
        self.user_repo = user_repo
        self.request_repo = request_repo
        self.attachments = attachments
        self.snapshots = snapshots
        self.notifications = notifications

    def execute(self, user: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
        ensure_can_change(user)
        uploads = self.attachments.parse_uploads(payload.pop("_uploads", []), payload.get("action"))
        with self.db.transaction():
            result = self._run(user, payload, uploads)
            if not result.get("duplicate"):
                self.notifications.notify_request(user, payload["action"], result["id"])
        return result

    def _run(self, user: dict[str, Any], payload: dict[str, Any], uploads: list[Upload]) -> dict[str, Any]:
        if user["role"] not in OPERATION_ROLES:
            raise ForbiddenError("Немає доступу")
        action = payload["action"]
        creating = action in CREATE_ACTIONS
        client_key = ""
        if creating:
            # clientId захищає від подвійного надсилання тієї самої форми.
            client_id = payload.get("clientId")
            if not isinstance(client_id, str) or not 1 <= len(client_id) <= 80:
                raise ValueError("Немає коду операції")
            client_key = f"client:{user['tg_id']}:{client_id}"
            existing = self.meta_repo.get(client_key)
            if existing:
                return {"id": existing, "duplicate": True}

        snapshot = self.snapshots.build(user, self._affected_ids(payload, creating))
        previous = {request["id"]: request for request in snapshot["requests"]}
        if action == "restoreRequest":
            return self._restore(user, payload, previous.get(payload["id"]))

        output = run_rules({
            "user": {
                "name": user["full_name"], "role": user["role"],
                "engineer": user.get("engineer", ""), "email": str(user["tg_id"]),
            },
            "payload": payload,
            "uploads": [upload.info for upload in uploads],
            "projects": snapshot["projects"],
            "members": [
                {"name": m["full_name"], "engineer": m["engineer"], "email": str(m["tg_id"])}
                for m in self.user_repo.get_all("foreman")
            ],
            "rows": [self._rules_row(request) for request in previous.values()],
            "next": self.request_repo.next_id() if creating else None,
        })
        for change in output["changes"]:
            self._save_change(user, change, previous.get(change["id"], {}))
        if creating:
            self.meta_repo.put(client_key, output["result"]["id"])
        self.attachments.save(uploads)
        return output["result"]

    @staticmethod
    def _affected_ids(payload: dict[str, Any], creating: bool) -> list[int]:
        targets = payload.get("targets", [])
        if not isinstance(targets, list) or len(targets) > MAX_TARGETS:
            raise ValueError("Перевірте розподіл")
        ids = [] if creating else [payload["id"], *(target["id"] for target in targets)]
        if any(type(value) is not int or not 0 < value < 2**53 for value in ids):
            raise ValueError("Перевірте номер заявки")
        return ids

    def _rules_row(self, request: dict[str, Any]) -> dict[str, Any]:
        found = self.request_repo.get_owner_and_stage(request["id"])
        owner = found[0] if found else None
        return {
            "id": request["id"],
            "version": request["version"],
            "creator_email": str(owner) if owner else "",
            "record": json.dumps(request, ensure_ascii=False),
        }

    # -- Кошик --------------------------------------------------------------

    def _restore(self, user: dict[str, Any], payload: dict[str, Any], request: dict[str, Any] | None) -> dict[str, Any]:
        if not request:
            raise NotFoundError("Заявку не знайдено")
        if request["stage"] != "cancelled" or request["version"] != payload.get("version"):
            raise ConflictError("Заявку вже змінено. Оновіть кошик.")
        own_cancel = user["role"] == "foreman" and request["own"] and request.get("cancelledByRole") == "foreman"
        if user["role"] not in ("administrator", "pto") and not own_cancel:
            raise ForbiddenError("Немає права відновлювати цю заявку.")
        if not restore_deadline(request):
            raise ConflictError("Строк відновлення заявки минув.")
        # Попередній етап і всі фінансові записи лишилися у своїх таблицях.
        request_id = request["id"]
        extra = self.meta_repo.get(f"v23:{request_id}", {})
        for name in CANCEL_FIELDS:
            extra.pop(name, None)
        self.meta_repo.put(f"v23:{request_id}", extra)
        self.meta_repo.delete(f"cancel:{request_id}")
        self._log(user, request_id, "Заявку відновлено з кошика")
        return {"id": request_id}

    # -- Збереження ---------------------------------------------------------

    def _save_change(self, user: dict[str, Any], change: dict[str, Any], old: dict[str, Any]) -> None:
        record, request_id = change["record"], change["id"]
        cancelled = record["stage"] == "cancelled"
        if cancelled:
            self.meta_repo.put(f"cancel:{request_id}", True)
        values = {
            "project": record["project"],
            "person_tg_id": int(change["creator"]) if change["creator"] else None,
            "person": record["person"],
            "engineer": record.get("engineer", ""),
            "executor": record["executor"],
            "title": record["title"],
            "category": record["category"],
            "unit": record.get("unit", ""),
            "quantity": record.get("quantity"),
            "amount_kop": hryvnia_to_kop(record["amount"]),
            "approved_kop": hryvnia_to_kop(record["approved"]),
            # Скасована заявка зберігає попередній етап, щоб її можна було відновити.
            "stage": old.get("stage", "new") if cancelled else record["stage"],
            "created_at": record["created"],
            "due_date": record["due"],
            "review_at": record.get("review"),
            "note": record.get("note", ""),
            "description": record.get("description", ""),
        }
        if old:
            self.request_repo.update(request_id, values)
        else:
            self.request_repo.insert(request_id, values)
        self._save_related(user, request_id, record, old)
        self._save_extra(request_id, record, cancelled)

    def _save_related(self, user: dict[str, Any], request_id: int, record: dict[str, Any], old: dict[str, Any]) -> None:
        name = user["full_name"]
        now = datetime.now(timezone.utc).isoformat()
        if record["workItems"] != old.get("workItems", []):
            self.request_repo.work_items.replace(request_id, [
                {
                    "title": item["title"], "unit": item["unit"], "quantity": item["quantity"],
                    "price_kop": hryvnia_to_kop(item["price"]) if item["price"] is not None else None,
                }
                for item in record["workItems"]
            ])
        # Оплати, повернення та історію правила лише доповнюють.
        for payment in record["payments"][len(old.get("payments", [])):]:
            self.request_repo.payments.add(
                request_id, hryvnia_to_kop(payment["amount"]), payment["date"], payment["method"],
                payment["note"], name, now,
            )
        for refund in record["refunds"][len(old.get("refunds", [])):]:
            self.request_repo.refunds.add(
                request_id, hryvnia_to_kop(refund["amount"]), refund["date"], refund["note"], name
            )
        for event in record["history"][len(old.get("history", [])):]:
            self._log(user, request_id, event["action"])
        for report in record["reports"]:
            # У таблиці немає стану moved: він зберігається в meta.
            state = "rejected" if report["state"] == "moved" else report["state"]
            self.request_repo.reports.save(
                report["id"], request_id, hryvnia_to_kop(report["amount"]), report["date"], report["note"],
                state, report.get("review"), report.get("comment", ""), name,
            )

    def _save_extra(self, request_id: int, record: dict[str, Any], cancelled: bool) -> None:
        extra = {name: record[name] for name in EXTRA_FIELDS if name in record}
        if cancelled:
            extra["stage"] = "cancelled"
        extra["reportInfo"] = {}
        for report in record["reports"]:
            info = {name: value for name, value in report.items() if name not in REPORT_COLUMNS}
            if report["state"] == "moved":
                info["state"] = "moved"
            extra["reportInfo"][report["id"]] = info
        self.meta_repo.put(f"v23:{request_id}", extra)

    def _log(self, user: dict[str, Any], request_id: int, action: str) -> None:
        self.request_repo.history.add(request_id, user["full_name"], user["role"], action)
