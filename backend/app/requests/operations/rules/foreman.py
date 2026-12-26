"""Дії виконроба: подати, виправити, відзвітувати."""
from __future__ import annotations

import uuid
from typing import Any

from app.common.constants import ENGINEERS
from app.common.errors import AppError, ForbiddenError
from app.requests.operations.rules.balances import add_history, add_revision
from app.requests.operations.rules.context import Change, Operation, RulesContext, RulesResult
from app.requests.operations.rules.fields import receipt_request_fields, work_request_fields
from app.requests.operations.rules.validation import clean_amount, clean_text, format_money, now_iso

EDIT_REASON = "Редагування виконробом до погодження"
WORK_REVISION_FIELDS = ("project", "amount", "workItems", "executor", "description", "due", "note", "workFlags")
RECEIPT_REVISION_FIELDS = ("project", "amount", "description", "receipts", "receiptType", "note")


def pick(record: dict[str, Any], names: tuple[str, ...]) -> dict[str, Any]:
    return {name: record[name] for name in names if name in record}


def create_request(ctx: RulesContext) -> RulesResult:
    actor, payload = ctx.actor, ctx.payload
    if actor.role != "foreman" or actor.engineer not in ENGINEERS:
        raise ForbiddenError("Лише призначений виконроб подає заявки.")
    if ctx.next_id is None:
        raise RuntimeError("Для нової заявки потрібен next_id")
    clean_text(payload.get("clientId"), 80, required=True)
    is_receipt = payload["action"] == "newReceipt"
    fields = receipt_request_fields(ctx) if is_receipt else work_request_fields(ctx)
    record: dict[str, Any] = {
        "files": [upload["name"] for upload in ctx.uploads],
        "attachments": ctx.uploads,
        **fields,
        "person": actor.name,
        "created": now_iso(),
        "stage": "new",
        "approved": 0,
        "note": "",
        "review": None,
        "payments": [],
        "reports": [],
        "refunds": [],
        "history": [],
    }
    title = "Подано відшкодування чеків на " if is_receipt else "Подано заявку на "
    add_history(record, actor, title + format_money(record["amount"]))
    return RulesResult(ctx.next_id, [Change(ctx.next_id, actor.tg_id, record)])


def edit_receipt_request(op: Operation) -> None:
    r = op.record
    was_returned, old_amount = r["stage"] == "returned", r["amount"]
    fields = receipt_request_fields(op.ctx, r)
    kept = {file["key"] for file in fields["attachments"]}
    removed = [file for file in r.get("attachments") or [] if file["key"] not in kept]
    add_revision(r, op.actor, EDIT_REASON, pick(r, RECEIPT_REVISION_FIELDS))
    r.update(fields, stage="new", note="", archivedAttachments=[*(r.get("archivedAttachments") or []), *removed])
    title = (
        "Повторно подано відшкодування чеків на " if was_returned
        else f"Відшкодування відредаговано до погодження: {format_money(old_amount)} → "
    )
    add_history(r, op.actor, title + format_money(r["amount"]))


def _remove_photos(op: Operation) -> None:
    r = op.record
    keys = op.payload.get("removePhotos")
    if keys is None:
        return
    files = r.get("attachments") or []
    photo_keys = [file["key"] for file in files if file.get("imageType")]
    if not isinstance(keys, list) or any(key not in photo_keys for key in keys):
        raise AppError("Перевірте фото для видалення.")
    removed = [file for file in files if file["key"] in keys]
    if not removed:
        return
    r["archivedAttachments"] = [*(r.get("archivedAttachments") or []), *removed]
    r["attachments"] = [file for file in files if file["key"] not in keys]
    # Назву лишаємо, якщо так само називається інший збережений файл.
    gone = {file["name"] for file in removed} - {file["name"] for file in r["attachments"]}
    r["files"] = [name for name in r["files"] if name not in gone]
    add_history(r, op.actor, f"Вилучено фото із заявки: {len(removed)}")


def edit_work_request(op: Operation) -> None:
    r, uploads = op.record, op.ctx.uploads
    _remove_photos(op)
    was_returned, old_amount = r["stage"] == "returned", r["amount"]
    fields = work_request_fields(op.ctx, r)
    add_revision(r, op.actor, EDIT_REASON, pick(r, WORK_REVISION_FIELDS))
    r.update(
        fields, stage="new", note="", workFlags=[],
        files=[*r["files"], *(upload["name"] for upload in uploads)],
        attachments=[*(r.get("attachments") or []), *uploads],
    )
    add_history(
        r, op.actor,
        "Повторно подано заявку" if was_returned
        else f"Заявку відредаговано до погодження: {format_money(old_amount)} → {format_money(r['amount'])}",
    )


def add_report(op: Operation) -> None:
    uploads = op.ctx.uploads
    amount = clean_amount(op.payload.get("amount"), op.balances.report_available)
    op.record["reports"].append({
        "id": str(uuid.uuid4()), "amount": amount, "date": now_iso(), "note": op.note, "state": "pending",
        "files": [upload["name"] for upload in uploads], "attachments": uploads,
    })
    add_history(op.record, op.actor, "Подано звіт " + format_money(amount))
