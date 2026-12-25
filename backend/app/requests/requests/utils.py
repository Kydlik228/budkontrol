from __future__ import annotations

from typing import Any

from app.common.constants import REIMBURSEMENT_PREFIX, WORK_LIMIT
from app.common.money import line_amount_kop
from app.common.text import fmt_qty


def is_reimbursement(request: dict[str, Any]) -> bool:
    return request["category"].startswith(REIMBURSEMENT_PREFIX)


def _sum_kop(rows: list[dict[str, Any]], state: str | None = None) -> int:
    return sum(int(row["amount_kop"]) for row in rows if state is None or row["state"] == state)


def apply_balances(request: dict[str, Any]) -> dict[str, Any]:
    """Додає до заявки підсумки в копійках і статус."""
    approved = int(request["approved_kop"])
    paid = _sum_kop(request["payments"])
    pending = _sum_kop(request["reports"], "pending")
    refunded = _sum_kop(request["refunds"])
    # Погоджене відшкодування чеків саме є звітом.
    reported = approved if is_reimbursement(request) else _sum_kop(request["reports"], "accepted")
    due = approved - paid
    outstanding = max(0, paid - reported - refunded)
    request.update(
        paid_kop=paid,
        reported_kop=reported,
        pending_kop=pending,
        refunded_kop=refunded,
        due_kop=due,
        outstanding_kop=outstanding,
        available_kop=max(0, approved - reported - refunded - pending),
        refundable_kop=max(0, outstanding - pending),
    )
    request["status"] = get_status(request)
    return request


def get_status(request: dict[str, Any]) -> str:
    if request["stage"] in ("new", "returned"):
        return request["stage"]
    if request["pending_kop"] > 0:
        return "report"
    if request["due_kop"] == 0 and request["outstanding_kop"] == 0 and request["paid_kop"] > 0:
        return "closed"
    if request["paid_kop"] == 0:
        return "approved"
    if request["due_kop"] > 0:
        return "partial"
    if request["reported_kop"] > 0 or request["refunded_kop"] > 0:
        return "balance"
    return "paid"


def summarize_work_items(items: list[dict[str, Any]]) -> dict[str, Any]:
    """Назва, одиниця, кількість і сума заявки за позиціями робіт."""
    if not items or len(items) > WORK_LIMIT:
        raise ValueError(f"У заявці має бути від 1 до {WORK_LIMIT} позицій.")
    total = 0
    for item in items:
        amount = line_amount_kop(item["quantity"], item.get("price_kop"))
        if amount is None or amount < 0:
            raise ValueError("Некоректна ціна в позиції робіт.")
        total += amount
    if total <= 0:
        raise ValueError("Загальна сума заявки має бути більшою за нуль.")
    first, single = items[0], len(items) == 1
    return {
        "title": first["title"] if single else f"{first['title']} (+ ще {len(items) - 1})",
        "unit": first["unit"] if single else "",
        "quantity": first["quantity"] if single else None,
        "amount_kop": total,
    }


def format_work_items(items: list[dict[str, Any]], fallback_title: str) -> str:
    if not items:
        return fallback_title or ""
    parts = []
    for item in items:
        title, unit = (item.get("title") or "").strip(), (item.get("unit") or "").strip()
        parts.append(f"{title} — {fmt_qty(item.get('quantity'))} {unit}".strip(" —"))
    return "; ".join(parts)
