"""Дані, з якими працюють правила."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.requests.operations.rules.balances import Balances

PTO_ROLES = ("administrator", "pto")
ACCOUNTING_ROLES = ("administrator", "accountant")


@dataclass(frozen=True)
class Actor:
    """Хто виконує дію."""
    tg_id: int
    name: str
    role: str
    engineer: str = ""


@dataclass(frozen=True)
class Member:
    """Виконроб, якому можна передати заявку."""
    tg_id: int
    name: str
    engineer: str


@dataclass
class Row:
    """Заявка з бази. Правила змінюють record, тому передавайте копію."""
    id: int
    version: int
    owner: int | None
    record: dict[str, Any]


@dataclass
class RulesContext:
    actor: Actor
    payload: dict[str, Any]
    uploads: list[dict[str, Any]] = field(default_factory=list)
    projects: list[dict[str, Any]] = field(default_factory=list)
    members: list[Member] = field(default_factory=list)
    rows: list[Row] = field(default_factory=list)
    next_id: int | None = None

    def find_row(self, request_id: Any) -> Row | None:
        return next((row for row in self.rows if row.id == request_id), None)


@dataclass
class Change:
    """Заявка, яку треба зберегти."""
    id: int
    owner: int | None
    record: dict[str, Any]


@dataclass
class RulesResult:
    id: int
    changes: list[Change]


@dataclass
class Operation:
    """Одна дія з наявною заявкою."""
    ctx: RulesContext
    row: Row
    balances: Balances
    note: str

    @property
    def actor(self) -> Actor:
        return self.ctx.actor

    @property
    def payload(self) -> dict[str, Any]:
        return self.ctx.payload

    @property
    def record(self) -> dict[str, Any]:
        return self.row.record

    @property
    def is_receipt(self) -> bool:
        return self.record.get("kind") == "receipt"

    @property
    def is_owner(self) -> bool:
        return self.actor.role == "foreman" and self.row.owner == self.actor.tg_id

    @property
    def is_editable_draft(self) -> bool:
        """Виконроб може змінювати заявку, доки з нею нічого не зробили."""
        r = self.record
        return (
            self.is_owner and r["stage"] in ("new", "returned") and r["approved"] == 0
            and not (r["payments"] or r["reports"] or r["refunds"] or r.get("posting"))
        )
