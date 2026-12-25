"""Гроші зберігаються в цілих копійках."""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any


def to_kop(value: Any) -> int:
    try:
        amount = Decimal(str(value).replace(",", ".").replace(" ", "").strip())
    except (InvalidOperation, ValueError) as exc:
        raise ValueError("Некоректна сума.") from exc
    if not amount.is_finite() or amount > 10**12 or amount < 0:
        raise ValueError("Сума не може бути від’ємною.")
    return int((amount * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def kop_to_float(kop: int) -> float:
    return round(kop / 100.0, 2)


def line_amount_kop(quantity: float, price_kop: int | None) -> int | None:
    if price_kop is None:
        return None
    amount = Decimal(str(quantity)) * Decimal(price_kop)
    return int(amount.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def fmt_money(kop: int) -> str:
    sign = "-" if kop < 0 else ""
    uah, cents = divmod(abs(int(kop)), 100)
    text = f"{uah:,}".replace(",", "\u00a0")
    return f"{sign}{text},{cents:02d}\u00a0₴" if cents else f"{sign}{text}\u00a0₴"
