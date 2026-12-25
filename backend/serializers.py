from __future__ import annotations

from backend.domain import (
    fmt_qty,
    kop_to_float,
)
from backend.settings import (
    ROLE_LABELS,
    STATUS_PLAIN,
)
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any


def format_work_items_text(work_items: list[dict[str, Any]], fallback_title: str) -> str:
    if not work_items:
        return fallback_title or ""
    parts = []
    for w in work_items:
        qty = fmt_qty(w.get("quantity"))
        unit = (w.get("unit") or "").strip()
        title = (w.get("title") or "").strip()
        parts.append(f"{title} — {qty} {unit}".strip(" —"))
    return "; ".join(parts)


def serialize_request(r: dict[str, Any]) -> dict[str, Any]:
    """Перетворює запис із bot.Database._hydrate_request() у формат для WebApp та сайту."""
    due_kop = max(0, int(r.get("due_kop", 0)))
    outstanding_kop = max(0, int(r.get("outstanding_kop", 0)))
    return {
        "id": int(r["id"]),
        "number": f"№{r['id']}",
        "engineer": r.get("engineer") or "",
        "foreman": r.get("person") or "",
        "foreman_tg_id": r.get("person_tg_id"),
        "executor": r.get("executor") or "",
        "object_name": r.get("project") or "",
        "req_date": (r.get("created_at") or "")[:10],
        "due_date": r.get("due_date") or "",
        "items": format_work_items_text(r.get("work_items") or [], r.get("title") or ""),
        "title": r.get("title") or "",
        "category": r.get("category") or "Роботи",
        "description": r.get("description") or "",
        "amount": kop_to_float(int(r.get("amount_kop", 0))),
        "approved_amount": kop_to_float(int(r.get("approved_kop", 0))),
        "paid_amount": kop_to_float(int(r.get("paid_kop", 0))),
        "remaining_amount": kop_to_float(due_kop),
        "outstanding_amount": kop_to_float(outstanding_kop),
        "reported_amount": kop_to_float(int(r.get("reported_kop", 0))),
        "pending_report_amount": kop_to_float(int(r.get("pending_kop", 0))),
        "return_amount": kop_to_float(int(r.get("refunded_kop", 0))),
        "stage": r.get("stage") or "new",
        "status": r.get("status") or "new",
        "status_label": STATUS_PLAIN.get(r.get("status") or "new", r.get("status") or ""),
        "pto_comment": r.get("note") or "",
        "work_items": [
            {
                "pos": int(w.get("pos", 1)),
                "title": w.get("title") or "",
                "unit": w.get("unit") or "",
                "quantity": float(w.get("quantity") or 0),
                "price": kop_to_float(int(w["price_kop"])) if w.get("price_kop") is not None else None,
            }
            for w in (r.get("work_items") or [])
        ],
    }


def to_kop(value: Any) -> int:
    try:
        dec = Decimal(str(value).replace(",", ".").replace(" ", "").strip())
    except (InvalidOperation, ValueError) as exc:
        raise ValueError("Некоректна сума.") from exc
    if not dec.is_finite() or dec > 10**12 or dec < 0:
        raise ValueError("Сума не може бути від’ємною.")
    return int((dec * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))



def _public_user(user: dict[str, Any]) -> dict[str, Any]:
    return {
        "training_only": bool(user.get("training_only")),
        "office_admin": bool(user.get("office_admin")),
        "work_role": user.get("work_role"),
        "can_test": bool(user.get("can_test")),
        "tester": bool(user.get("tester")),
        "tg_id": user.get("tg_id"),
        "name": user.get("full_name") or "",
        "role": user.get("role") or "",
        "role_label": user.get("role_label") or ROLE_LABELS.get(user.get("role", ""), ""),
        "engineer": user.get("engineer") or "",
    }
