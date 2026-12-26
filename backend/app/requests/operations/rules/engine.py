"""Вибір правила за дією та спільні перевірки до і після нього."""
from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any, NamedTuple

from app.common.errors import AppError, ConflictError, ForbiddenError, NotFoundError
from app.requests.operations.rules import accounting, foreman, pto
from app.requests.operations.rules.balances import add_history, read_balances
from app.requests.operations.rules.context import (
    ACCOUNTING_ROLES,
    PTO_ROLES,
    Change,
    Operation,
    RulesContext,
    RulesResult,
)
from app.requests.operations.rules.transfer import transfer_report
from app.requests.operations.rules.validation import clean_text, is_int, now_iso, to_cents, total_cents

CREATE_ACTIONS = ("new", "newReceipt")
# Дії, доступні для історичної заявки з неповними даними.
LEGACY_FIX_ACTIONS = ("ptoEdit", "correct1c", "cancelRequest")
# Дії, що змінюють уже погоджені суми.
RECHECK_ACTIONS = ("transferReport", "editReport", "ptoEdit")
RECORD_SIZE_LIMIT = 600_000


class Rule(NamedTuple):
    run: Callable[[Operation], None]
    allowed: Callable[[Operation], bool]


def _by_pto(op: Operation) -> bool:
    return op.actor.role in PTO_ROLES


def _by_accounting(op: Operation) -> bool:
    return op.actor.role in ACCOUNTING_ROLES


def _in_stage(op: Operation, stage: str) -> bool:
    return bool(op.record["stage"] == stage)


def cancel_request(op: Operation) -> None:
    if op.payload.get("confirmed") is not True:
        raise AppError("Підтвердьте переміщення заявки до кошика.")
    by_foreman = op.is_editable_draft
    op.record.update(
        cancelledByRole=op.actor.role, stage="cancelled", cancelledAt=now_iso(), cancelledBy=op.actor.name
    )
    add_history(
        op.record, op.actor,
        "Виконроб відкликав заявку до погодження ВТВ" if by_foreman else "Заявку видалено з робочого реєстру",
    )


RULES = {
    "cancelRequest": Rule(cancel_request, lambda op: op.is_editable_draft or _by_pto(op)),
    # Виконроб
    "edit": Rule(foreman.edit_work_request, lambda op: op.is_editable_draft and not op.is_receipt),
    "editReceipt": Rule(foreman.edit_receipt_request, lambda op: op.is_editable_draft and op.is_receipt),
    "report": Rule(
        foreman.add_report, lambda op: op.is_owner and not op.is_receipt and _in_stage(op, "approved")
    ),
    # ВТВ
    "approve": Rule(pto.approve, lambda op: _by_pto(op) and _in_stage(op, "new")),
    "return": Rule(pto.return_request, lambda op: _by_pto(op) and _in_stage(op, "new")),
    "acceptReport": Rule(pto.accept_report, _by_pto),
    "rejectReport": Rule(pto.reject_report, _by_pto),
    "editReport": Rule(pto.edit_report, _by_pto),
    "ptoEdit": Rule(pto.edit_request, _by_pto),
    # Бухгалтерія
    "pay": Rule(accounting.add_payment, lambda op: _by_accounting(op) and _in_stage(op, "approved")),
    "refund": Rule(
        accounting.add_refund,
        lambda op: _by_accounting(op) and not op.is_receipt and _in_stage(op, "approved"),
    ),
    "post1c": Rule(accounting.post_to_1c, _by_accounting),
    "correct1c": Rule(accounting.confirm_correction, _by_accounting),
}


def run_rules(ctx: RulesContext) -> RulesResult:
    """Виконує дію або піднімає AppError. Записи в ctx.rows змінюються на місці."""
    action = ctx.payload.get("action")
    if action in CREATE_ACTIONS:
        result = foreman.create_request(ctx)
    else:
        op = _open_operation(ctx, action)
        if action == "transferReport":
            changes = transfer_report(op)
        else:
            rule = RULES.get(action) if isinstance(action, str) else None
            if rule is None or not rule.allowed(op):
                raise ForbiddenError("Дія недоступна для вашої ролі або поточного статусу.")
            rule.run(op)
            changes = [Change(op.row.id, op.row.owner, op.record)]
        result = RulesResult(op.row.id, changes)
    for change in result.changes:
        _check_result(change.record, action)
    return result


def _open_operation(ctx: RulesContext, action: Any) -> Operation:
    """Знаходить заявку та перевіряє доступ, версію і стан."""
    request_id, version = ctx.payload.get("id"), ctx.payload.get("version")
    if not is_int(request_id) or not is_int(version):
        raise AppError("Некоректний номер версії.")
    row = ctx.find_row(request_id)
    if row is None or (ctx.actor.role == "foreman" and row.owner != ctx.actor.tg_id):
        raise NotFoundError("Заявку не знайдено.")
    if row.version != version:
        raise ConflictError(
            "Заявку вже змінив інший працівник. Оновіть та перевірте її перед повторною операцією."
        )
    op = Operation(ctx, row, read_balances(row.record), clean_text(ctx.payload.get("note"), 2000))
    if row.record["stage"] == "cancelled":
        raise ConflictError("Заявку відкликано. Перевірте кошик.")
    incomplete = (row.record.get("legacy") or {}).get("missingRequired")
    if incomplete and action not in (*LEGACY_FIX_ACTIONS, "transferReport"):
        raise ConflictError("В історичній заявці бракує вихідних даних. Потрібна звірка з ВТВ.")
    return op


def _check_result(record: dict[str, Any], action: Any) -> None:
    if len(json.dumps(record, ensure_ascii=False, separators=(",", ":"))) > RECORD_SIZE_LIMIT:
        raise ConflictError("Заявка досягла ліміту розміру.")
    if action not in RECHECK_ACTIONS or record["stage"] != "approved":
        return
    approved = to_cents(record["approved"])
    active_reports = (x for x in record["reports"] if x["state"] in ("accepted", "pending"))
    used = total_cents(record["refunds"]) + total_cents(active_reports)
    if total_cents(record["payments"]) > approved or used > approved:
        raise AppError("Перевищено погоджену суму. Перевірте оплату та звіти.")
