"""Дії бухгалтерії: оплата, повернення залишку, проведення в обліковій програмі."""
from __future__ import annotations

from typing import Any

from app.common.constants import PAY_METHODS
from app.common.dates import today_kyiv
from app.common.errors import AppError, ConflictError
from app.requests.operations.rules.balances import add_history
from app.requests.operations.rules.context import Operation
from app.requests.operations.rules.validation import clean_amount, clean_date, clean_text, format_money, now_iso


def add_payment(op: Operation) -> None:
    amount = clean_amount(op.payload.get("amount"), op.balances.due)
    day = clean_date(op.payload.get("date"))
    if day > today_kyiv():
        raise AppError("Дата оплати не може бути в майбутньому.")
    method = op.payload.get("method")
    if method not in (*PAY_METHODS, "Не вказано"):
        raise AppError("Оберіть спосіб оплати.")
    op.record["payments"].append(
        {"amount": amount, "date": day, "method": method, "note": op.note, "actor": op.actor.name}
    )
    add_history(op.record, op.actor, "Зафіксовано оплату " + format_money(amount))


def add_refund(op: Operation) -> None:
    amount = clean_amount(op.payload.get("amount"), op.balances.refund_available)
    day = clean_date(op.payload.get("date"))
    if day > today_kyiv():
        raise AppError("Дата не може бути в майбутньому.")
    note = clean_text(op.payload.get("note"), 2000, required=True)
    op.record["refunds"].append({"amount": amount, "date": day, "note": note, "actor": op.actor.name})
    add_history(op.record, op.actor, "Повернення залишку " + format_money(amount))


def _posting(op: Operation, reference: str) -> dict[str, Any]:
    return {"date": now_iso(), "actor": op.actor.name, "reference": reference}


def _posting_target(op: Operation) -> dict[str, Any] | None:
    """Чеки проводять цілою заявкою, роботи окремо за кожним погодженим звітом."""
    r, report_id = op.record, op.payload.get("reportId")
    if op.is_receipt:
        return r if r["stage"] == "approved" and report_id == "receipt" else None
    return next((x for x in r["reports"] if x["id"] == report_id and x["state"] == "accepted"), None)


def post_to_1c(op: Operation) -> None:
    target = _posting_target(op)
    if target is None:
        raise ConflictError("Спочатку ВТВ має погодити звіт або відшкодування.")
    if target.get("posting"):
        raise ConflictError("Операцію вже проведено в обліковій програмі.")
    reference = op.payload.get("reference")
    if not isinstance(reference, str) or not reference.strip():
        raise AppError("Введіть номер документа в обліковій програмі або «нема».")
    reference = clean_text(reference, 120)
    target["posting"] = _posting(op, reference)
    amount = target["approved"] if op.is_receipt else target["amount"]
    add_history(op.record, op.actor, f"Підтверджено проведення в обліковій програмі: {format_money(amount)} · {reference}")


def confirm_correction(op: Operation) -> None:
    correction_id = op.payload.get("correctionId")
    correction = next(
        (x for x in op.record.get("corrections") or [] if x["id"] == correction_id and not x.get("posting")), None
    )
    if correction is None:
        raise ConflictError("Коригування вже проведено або не знайдено.")
    correction["posting"] = _posting(op, clean_text(op.payload.get("reference"), 120))
    add_history(op.record, op.actor, "Коригування в обліковій програмі підтверджено: " + correction["detail"])
