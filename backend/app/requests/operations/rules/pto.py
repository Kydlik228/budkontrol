"""Дії ВТВ: погодження, повернення, перевірка звітів, виправлення."""
from __future__ import annotations

from typing import Any

from app.common.constants import ENGINEERS
from app.common.errors import AppError, ConflictError, NotFoundError
from app.common.money import kop_to_float
from app.requests.operations.rules.balances import (
    add_correction,
    add_history,
    add_revision,
    adjust_legacy_report,
    request_number,
)
from app.requests.operations.rules.context import Operation
from app.requests.operations.rules.fields import apply_work_flags, check_works
from app.requests.operations.rules.validation import (
    MAX_AMOUNT_KOP,
    RECEIPT_TYPES,
    as_dict,
    clean_amount,
    clean_date,
    clean_text,
    format_money,
    now_iso,
    receipt_label,
    round_half_up,
    to_cents,
    total_cents,
)

NOT_SPECIFIED = "Не вказано"
REVISION_FIELDS = (
    "project", "person", "executor", "created", "due", "title", "amount", "approved",
    "description", "workItems", "receipts", "receiptType", "note",
)


def approve(op: Operation) -> None:
    r = op.record
    approved = clean_amount(op.payload.get("amount"), to_cents(r["amount"]))
    if op.is_receipt and approved != r["amount"]:
        raise AppError(
            "Відшкодування погоджується на повну суму чеків. Якщо суми не збігаються, поверніть заявку."
        )
    flags = apply_work_flags(r, op.payload, op.note)
    r.update(approved=approved, stage="approved", review=now_iso(), note=op.note)
    comment = f" · Коментар: {op.note}" if op.note else ""
    add_history(r, op.actor, f"Погоджено {format_money(approved)}{flags}{comment}")
    if op.is_receipt:
        add_history(
            r, op.actor,
            f"Автоматично відзвітовано {format_money(approved)} за чеками; "
            "передано в бухгалтерію для проведення в обліковій програмі.",
        )


def return_request(op: Operation) -> None:
    r = op.record
    note = clean_text(op.payload.get("note"), 2000, required=True)
    flags = apply_work_flags(r, op.payload, note)
    r.update(note=note, stage="returned")
    add_history(r, op.actor, f"Повернуто на доопрацювання: {note}{flags}")


def _find_report(op: Operation, *states: str) -> dict[str, Any] | None:
    report_id = op.payload.get("reportId")
    return next((x for x in op.record["reports"] if x["id"] == report_id and x["state"] in states), None)


def accept_report(op: Operation) -> None:
    _review_report(op, "accepted", op.note, "Погоджено звіт ")


def reject_report(op: Operation) -> None:
    _review_report(op, "rejected", None, "Повернуто звіт ")


def _review_report(op: Operation, state: str, comment: str | None, title: str) -> None:
    report = _find_report(op, "pending")
    if report is None:
        raise ConflictError("Звіт вже оброблено.")
    if comment is None:
        comment = clean_text(op.payload.get("note"), 2000, required=True)
    report.update(state=state, comment=comment, review=now_iso())
    add_history(op.record, op.actor, title + format_money(report["amount"]))


def edit_report(op: Operation) -> None:
    r, payload = op.record, op.payload
    report = _find_report(op, "pending", "accepted", "rejected")
    if report is None:
        raise NotFoundError("Розписку не знайдено.")
    reason = clean_text(payload.get("reason"), 2000, required=True)
    before = {
        "amount": report["amount"], "date": report["date"], "note": report["note"],
        "posting": report.get("posting") or None,
    }
    report["amount"] = clean_amount(payload.get("amount"), MAX_AMOUNT_KOP)
    report["date"] = _changed_date(payload.get("date"), report["date"])
    report["note"] = clean_text(payload.get("note"), 2000)
    accepted = report["state"] == "accepted"
    if accepted:
        adjust_legacy_report(r, report, report["amount"] - before["amount"])
    add_revision(report, op.actor, reason, before)
    change = f"{format_money(before['amount'])} → {format_money(report['amount'])}"
    add_history(r, op.actor, f"Виправлено розписку: {change} · {reason}")
    if accepted:
        advice = (
            "Виправити попереднє проведення в обліковій програмі." if report.get("posting")
            else "Звірити перед проведенням; не дублювати."
        )
        number = request_number(r, op.row.id)
        add_correction(r, op.actor, "Виправлення розписки", reason, f"№{number} · {change} · {advice}")


def _changed_date(value: Any, current: str | None) -> str | None:
    """Зберігає початковий час, якщо день не змінили."""
    if not value or value == (current or "")[:10]:
        return current
    return clean_date(value)


def edit_request(op: Operation) -> None:
    """ВТВ виправляє будь-яку заявку, також погоджену."""
    r = op.record
    reason = clean_text(op.payload.get("reason"), 2000, required=True)
    before = {name: r[name] for name in REVISION_FIELDS if name in r}
    _edit_common_fields(op)
    _edit_amounts(op)
    if r["stage"] == "approved":
        _edit_approved(op, before["approved"])
    if r["person"] != NOT_SPECIFIED:
        _complete_legacy(r)
    add_revision(r, op.actor, reason, before)

    project = f"{before['project']} → {r['project']}"
    amount = f"{format_money(before['amount'])} → {format_money(r['amount'])}"
    add_history(r, op.actor, f"Редагування заявки: {reason} · Сума {amount} · Об’єкт {project}")
    if r["stage"] == "approved":
        number = (r.get("legacy") or {}).get("sourceNumber") or ""
        approved = f"{format_money(before['approved'])} → {format_money(r['approved'])}"
        add_correction(
            r, op.actor, "Редагування заявки", reason,
            f"№{number} · {project}; сума {amount}; погоджено {approved}. "
            "Звірити облік, не дублювати оплату або звіт.",
        )
    _change_person(op)


def _edit_common_fields(op: Operation) -> None:
    r, payload = op.record, op.payload
    project = clean_text(payload.get("project"), 160, required=True)
    if project != r["project"] and all(x["name"] != project for x in op.ctx.projects):
        raise AppError("Оберіть наявний об’єкт.")
    r["project"] = project
    r["executor"] = clean_text(payload.get("executor"), 100)
    r["created"] = _changed_date(payload.get("created"), r.get("created"))
    r["due"] = clean_date(payload["due"]) if payload.get("due") else ""
    r["description"] = clean_text(payload.get("description"), 2000)
    r["note"] = clean_text(payload.get("note"), 2000)


def _edit_amounts(op: Operation) -> None:
    r, payload = op.record, op.payload
    if op.is_receipt:
        receipts = payload.get("receipts")
        if not isinstance(receipts, list) or len(receipts) != len(r["receipts"]):
            raise AppError("Кількість фото не можна змінювати цією операцією.")
        r["receipts"] = [
            {
                **old,
                "amount": clean_amount(new.get("amount"), MAX_AMOUNT_KOP),
                "note": clean_text(new.get("note"), 160),
            }
            for old, new in zip(r["receipts"], map(as_dict, receipts), strict=True)
        ]
        r["amount"] = kop_to_float(total_cents(r["receipts"]))
        receipt_type = payload.get("receiptType")
        if not isinstance(receipt_type, str) or receipt_type not in RECEIPT_TYPES:
            raise AppError("Оберіть категорію чеків.")
        r["receiptType"] = receipt_type
        r["title"] = r["category"] = receipt_label(receipt_type)
    elif isinstance(payload.get("workItems"), list) and payload["workItems"]:
        r.update(check_works(payload["workItems"]), workFlags=[])
    elif r.get("legacy"):
        r["title"] = clean_text(payload.get("title"), 2000, required=True)
        r["amount"] = clean_amount(payload.get("amount"), MAX_AMOUNT_KOP)
    else:
        raise AppError("Вкажіть роботи.")


def _edit_approved(op: Operation, old_approved: float) -> None:
    r = op.record
    r["approved"] = (
        r["amount"] if op.is_receipt else clean_amount(op.payload.get("approved"), to_cents(r["amount"]))
    )
    if legacy := r.get("legacy"):
        adjustment = (legacy.get("approvalAdjustment") or 0) + r["approved"] - old_approved
        legacy["approvalAdjustment"] = round_half_up(adjustment * 100) / 100


def _change_person(op: Operation) -> None:
    r, person = op.record, op.payload.get("person")
    previous = r["person"]
    if not person or person == previous:
        return
    name = clean_text(person, 100, required=True)
    member = next((x for x in op.ctx.members if x.name == name), None)
    if member is None or member.engineer not in ENGINEERS:
        raise AppError("Оберіть активного виконроба з призначеною командою.")
    r["person"], r["engineer"], op.row.owner = member.name, member.engineer, member.tg_id
    add_history(r, op.actor, f"Змінено виконроба: {previous} → {member.name}")
    if r["stage"] == "approved":
        r["corrections"][-1]["detail"] += f" · Виконроб: {previous} → {member.name}"
    _complete_legacy(r)


def _complete_legacy(record: dict[str, Any]) -> None:
    """Знімає блокування з історичної заявки, коли всі вихідні дані заповнено."""
    legacy = record.get("legacy")
    if legacy and legacy.get("missingRequired") and record["project"] != NOT_SPECIFIED and record["amount"] > 0:
        legacy["missingRequired"] = False
