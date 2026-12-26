"""Залишки заявки, записи в історії та завдання бухгалтерії."""
from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from app.common.errors import AppError, ConflictError
from app.requests.operations.rules.validation import now_iso, round_half_up, to_cents, total_cents

if TYPE_CHECKING:
    from app.requests.operations.rules.context import Actor

HISTORY_LIMIT = 1500


@dataclass(frozen=True)
class Balances:
    """Скільки ще можна оплатити, відзвітувати й повернути, у копійках."""
    due: int
    report_available: int = 0
    refund_available: int = 0


def read_balances(record: dict[str, Any]) -> Balances:
    paid = total_cents(record["payments"])
    if record.get("legacy"):
        return _legacy_balances(record, paid)
    approved = to_cents(record["approved"])
    if record.get("kind") == "receipt":
        return Balances(due=approved - paid)
    reported = total_cents(x for x in record["reports"] if x["state"] == "accepted")
    pending = total_cents(x for x in record["reports"] if x["state"] == "pending")
    used = reported + pending + total_cents(record["refunds"])
    return Balances(
        due=approved - paid,
        report_available=max(0, approved - used) if record["stage"] == "approved" else 0,
        refund_available=max(0, paid - used),
    )


def _legacy_balances(record: dict[str, Any], paid: int) -> Balances:
    """Заявки, перенесені з Excel: частина сум відома лише підсумком (поля source*)."""
    legacy = record["legacy"]
    source_paid = to_cents(legacy["sourcePaid"])
    source_reported = to_cents(legacy["sourceReported"])
    source_outstanding = round_half_up(legacy["sourceOutstanding"] * 100)
    new_reports = (
        round_half_up((legacy.get("reportAdjustment") or 0) * 100)
        + total_cents(x for x in record["reports"] if x["state"] == "accepted" and not x.get("historical"))
    )
    pending = total_cents(x for x in record["reports"] if x["state"] == "pending")
    refunded = total_cents(record["refunds"])
    due = round_half_up((legacy["sourceDue"] + (legacy.get("approvalAdjustment") or 0)) * 100) + source_paid - paid
    if legacy.get("missingRequired"):
        return Balances(due=due)
    outstanding = source_outstanding + paid - source_paid - new_reports - refunded
    exempt = max(0, source_paid - source_reported - source_outstanding)
    limit = max(to_cents(record["approved"]), paid)
    return Balances(
        due=due,
        report_available=max(0, limit - source_reported - new_reports - pending - refunded - exempt),
        refund_available=max(0, outstanding - pending),
    )


def adjust_legacy_report(record: dict[str, Any], report: dict[str, Any], delta: float) -> None:
    legacy = record.get("legacy")
    if not legacy or not report.get("historical"):
        return
    legacy["reportAdjustment"] = round_half_up(((legacy.get("reportAdjustment") or 0) + delta) * 100) / 100
    if legacy["sourceReported"] + legacy["reportAdjustment"] < 0:
        raise AppError("Сума перевищує зведений історичний звіт. Спочатку звірте дані.")


def add_history(record: dict[str, Any], actor: Actor, action: str) -> None:
    if len(record["history"]) > HISTORY_LIMIT:
        raise ConflictError("Ліміт операцій заявки. Зверніться до адміністратора.")
    record["history"].append({"date": now_iso(), "actor": actor.name, "role": actor.role, "action": action})


def add_revision(record: dict[str, Any], actor: Actor, reason: str, before: dict[str, Any]) -> None:
    """Зберігає попередні значення заявки або розписки."""
    record.setdefault("revisions", []).append(
        {"date": now_iso(), "actor": actor.name, "reason": reason, "before": before}
    )


def add_correction(record: dict[str, Any], actor: Actor, kind: str, reason: str, detail: str) -> dict[str, Any]:
    """Завдання бухгалтерії: виправити вже враховану операцію в обліковій програмі."""
    correction: dict[str, Any] = {
        "id": str(uuid.uuid4()), "date": now_iso(), "actor": actor.name,
        "kind": kind, "reason": reason, "detail": detail, "posting": None,
    }
    record.setdefault("corrections", []).append(correction)
    add_history(record, actor, f"Завдання бухгалтерії · {kind}: {detail} · Причина: {reason}")
    return correction


def request_number(record: dict[str, Any], request_id: int) -> str:
    source_number = (record.get("legacy") or {}).get("sourceNumber")
    return f"{source_number} · Excel" if source_number else str(request_id)
