from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone
from typing import Any

from app.common.constants import ENGINEERS
from app.common.dates import now_utc_iso, today_kyiv
from app.common.money import kop_to_float
from app.meta.repository import MetaRepository
from app.projects.service import ProjectService
from app.requests.requests.service import RequestService
from app.users.users.repository import UserRepository

RESTORE_PERIOD = timedelta(days=7)


def restore_deadline(request: dict[str, Any]) -> str | None:
    """До якого часу заявку можна повернути з кошика."""
    try:
        cancelled = datetime.fromisoformat(request["cancelledAt"].replace("Z", "+00:00"))
        deadline = cancelled + RESTORE_PERIOD
        if cancelled.tzinfo and cancelled <= datetime.now(timezone.utc) < deadline:
            return deadline.isoformat()
    except (KeyError, AttributeError, ValueError, OverflowError):
        pass
    return None


def _full_date(value: str) -> str:
    return value if len(value) > 10 else value + "T12:00:00Z"


def _unique(names: list[str]) -> list[str]:
    return list(dict.fromkeys(names))


class SnapshotService:
    """Збирає всі дані кабінету у форматі, який читають інтерфейс, правила та резервні копії."""

    def __init__(self, meta_repo: MetaRepository, user_repo: UserRepository,
                 project_service: ProjectService, request_service: RequestService) -> None:
        self.meta_repo = meta_repo
        self.user_repo = user_repo
        self.project_service = project_service
        self.request_service = request_service

    def build(self, viewer: dict[str, Any] | None = None, ids: list[int] | None = None) -> dict[str, Any]:
        requests = self.request_service.get_visible(viewer, ids, with_cancelled=True)
        return {
            "format": "budkontrol-demo-backup",
            "version": 1,
            "createdAt": now_utc_iso(),
            "requests": [self._serialize(request, viewer) for request in requests],
            "directory": self._build_directory(viewer, requests),
            "projects": [project.model_dump() for project in self.project_service.get_visible(viewer or {})],
        }

    def _build_directory(self, viewer: dict[str, Any] | None, requests: list[dict[str, Any]]) -> list[dict[str, str]]:
        """Який виконроб до якої команди належить."""
        users = [viewer] if viewer else self.user_repo.get_all(only_active=False)
        directory: dict[str, str] = {}
        for user in users:
            if user["engineer"] in ENGINEERS and user["full_name"].strip():
                directory[user["full_name"].strip()] = user["engineer"]
        for request in requests:
            if request["engineer"] in ENGINEERS and request["person"].strip():
                directory.setdefault(request["person"].strip(), request["engineer"])
        return [{"name": name, "engineer": engineer} for name, engineer in directory.items()]

    def _serialize(self, r: dict[str, Any], viewer: dict[str, Any] | None) -> dict[str, Any]:
        result: dict[str, Any] = {
            "id": r["id"],
            "project": r["project"],
            "person": r["person"],
            "own": bool(viewer and viewer.get("tg_id") == r["person_tg_id"]),
            "title": r["title"],
            "category": r["category"],
            "amount": kop_to_float(r["amount_kop"]),
            "approved": kop_to_float(r["approved_kop"]),
            "stage": r["stage"],
            "created": r["created_at"],
            "due": r["due_date"] or today_kyiv(),
            "note": r["note"] or "",
            "description": r["description"] or "",
            "executor": r["executor"] or "",
            "files": [file["orig_name"] for file in r["attachments"] if not file["report_id"]],
            "review": r["review_at"],
            "workItems": [
                {
                    "title": item["title"],
                    "unit": item["unit"],
                    "quantity": float(item["quantity"]),
                    "price": kop_to_float(item["price_kop"]) if item["price_kop"] is not None else None,
                }
                for item in r["work_items"]
            ],
            "payments": [
                {
                    "amount": kop_to_float(payment["amount_kop"]),
                    "date": _full_date(payment["pay_date"]),
                    "method": payment["method"] or "Не вказано",
                    "note": payment["note"] or "",
                }
                for payment in r["payments"]
            ],
            "reports": [
                {
                    "id": report["id"],
                    "amount": kop_to_float(report["amount_kop"]),
                    "date": report["date"],
                    "note": report["note"] or "",
                    "state": report["state"],
                    "review": report["review_at"],
                    "comment": report["comment"] or "",
                    "files": [file["orig_name"] for file in report["files"]],
                }
                for report in r["reports"]
            ],
            "refunds": [
                {
                    "amount": kop_to_float(refund["amount_kop"]),
                    "date": _full_date(refund["date"]),
                    "note": refund["note"] or "",
                }
                for refund in r["refunds"]
            ],
            "history": [
                {"date": event["date"], "actor": event["actor"], "role": event["role"], "action": event["action"]}
                for event in r["history"]
            ],
        }
        if r["engineer"] in ENGINEERS:
            result["engineer"] = r["engineer"]
        if r["unit"]:
            result["unit"] = r["unit"]
        if r["quantity"] is not None:
            result["quantity"] = float(r["quantity"])
        self._add_extra(result)
        return result

    def _add_extra(self, result: dict[str, Any]) -> None:
        """Додає дані з meta та версію, за якою виявляють одночасне редагування."""
        extra = self.meta_repo.get(f"v23:{result['id']}", {})
        report_info = extra.pop("reportInfo", {})
        result.update(extra)
        result["files"] = _unique(result["files"] + [file["name"] for file in result.get("attachments", [])])
        for report in result["reports"]:
            report.update(report_info.get(report["id"], {}))
            report["files"] = _unique(report["files"] + [file["name"] for file in report.get("attachments", [])])
        content = json.dumps({name: value for name, value in result.items() if name != "own"}, sort_keys=True)
        result["version"] = int(hashlib.sha256(content.encode()).hexdigest()[:13], 16)
        if result["stage"] == "cancelled":
            result["restoreUntil"] = restore_deadline(result)
