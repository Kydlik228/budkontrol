"""Перенесення розписки на інші заявки."""
from __future__ import annotations

import copy
import uuid
from typing import Any

from app.common.errors import AppError, ConflictError, ForbiddenError
from app.requests.operations.rules.balances import (
    add_correction,
    add_history,
    adjust_legacy_report,
    request_number,
)
from app.requests.operations.rules.context import PTO_ROLES, Change, Operation, Row
from app.requests.operations.rules.validation import (
    as_dict,
    clean_amount,
    clean_text,
    format_money,
    is_int,
    now_iso,
    to_cents,
    total_cents,
)

MAX_TARGETS = 10


def transfer_report(op: Operation) -> list[Change]:
    """Ділить розписку між заявками. Змінює вихідну заявку й усі цільові."""
    r, actor, payload = op.record, op.actor, op.payload
    if actor.role not in PTO_ROLES:
        raise ForbiddenError("Лише ВТВ переносить розписки.")
    source = next(
        (x for x in r["reports"] if x["id"] == payload.get("reportId") and x["state"] in ("accepted", "pending")),
        None,
    )
    if source is None or op.is_receipt:
        raise AppError("Оберіть активну розписку за роботи.")
    reason = clean_text(payload.get("reason"), 2000, required=True)
    parts = _check_parts(op, source)
    targets = [(_find_target(op, part), part["amount"]) for part in parts]

    original = copy.deepcopy(source)
    number = request_number(r, op.row.id)
    moved_to = [{"id": row.id, "amount": amount} for row, amount in targets]
    correction = add_correction(
        r, actor, "Перенесення розписки", reason, _describe(source, number, targets)
    )
    correction["original"] = {
        "reportId": source["id"], "amount": source["amount"], "date": source["date"],
        "posting": source.get("posting") or None, "sourceNo": number, "targets": copy.deepcopy(moved_to),
    }
    if source["state"] == "accepted":
        adjust_legacy_report(r, source, -source["amount"])
    source.update(state="moved", movedTo=moved_to, correctionId=correction["id"], movedAt=now_iso())

    for row, amount in targets:
        report = copy.deepcopy(original)
        for name in ("movedTo", "movedAt", "correctionId"):
            report.pop(name, None)
        report.update(
            id=str(uuid.uuid4()), amount=amount, historical=False, summaryOnly=False,
            transferredFrom={
                "id": op.row.id, "number": number, "reportId": original["id"], "correctionId": correction["id"],
            },
            note=original.get("note") or "",
            files=original.get("files") or [],
            attachments=original.get("attachments") or [],
        )
        row.record["reports"].append(report)
        add_history(
            row.record, actor,
            f"Перенесено розписку з №{number} на {format_money(amount)} · {reason} · Коригування {correction['id']}",
        )
    return [Change(row.id, row.owner, row.record) for row in (op.row, *(row for row, _ in targets))]


def _check_parts(op: Operation, source: dict[str, Any]) -> list[dict[str, Any]]:
    targets = op.payload.get("targets")
    if not isinstance(targets, list) or not 1 <= len(targets) <= MAX_TARGETS:
        raise AppError("Виберіть від 1 до 10 заявок.")
    source_kop = to_cents(source["amount"])
    seen = {op.row.id}
    parts = []
    for target in map(as_dict, targets):
        request_id, version = target.get("id"), target.get("version")
        if not is_int(request_id) or not is_int(version) or request_id in seen:
            raise AppError("Оберіть різні інші заявки.")
        seen.add(request_id)
        parts.append({"id": request_id, "version": version, "amount": clean_amount(target.get("amount"), source_kop)})
    if total_cents(parts) != source_kop:
        raise AppError("Сума всіх частин має точно дорівнювати сумі розписки.")
    return parts


def _find_target(op: Operation, part: dict[str, Any]) -> Row:
    row = op.ctx.find_row(part["id"])
    if row is None or row.version != part["version"]:
        raise ConflictError("Одна із заявок змінилась. Оновіть та повторіть.")
    r = row.record
    if r.get("kind") == "receipt" or r["stage"] != "approved" or (r.get("legacy") or {}).get("missingRequired"):
        raise AppError("Переносити можна лише на погоджені заявки за роботи, включно із закритими.")
    if row.owner != op.row.owner and not op.payload.get("crossForeman"):
        raise AppError("Підтвердіть перенесення документів до заявки іншого виконроба.")
    return row


def _describe(source: dict[str, Any], number: str, targets: list[tuple[Row, float]]) -> str:
    parts = "; ".join(
        f"№{request_number(row.record, row.id)} ({row.record['project']}): {format_money(amount)}"
        for row, amount in targets
    )
    advice = (
        "Виправити попереднє проведення в обліковій програмі." if source.get("posting")
        else "В обліковій програмі провести за новими заявками; не дублювати проведення."
    )
    return f"Розписка {format_money(source['amount'])} із №{number} → {parts} · {advice}"
