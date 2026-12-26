"""Перевірка полів, гроші й дати. Суми рахуємо в цілих копійках."""
from __future__ import annotations

import math
import re
from collections.abc import Iterable
from datetime import date, datetime, timezone
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from app.common.errors import AppError
from app.common.money import kop_to_float

MAX_AMOUNT = 1_000_000_000
MAX_AMOUNT_KOP = MAX_AMOUNT * 100

RECEIPT_TYPES = {
    "materials": "Відшкодування матеріалів",
    "car": "Відшкодування заправлення авто",
    "generator": "Відшкодування витрат на генератор",
}


def is_int(value: Any) -> bool:
    return type(value) is int


def is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def as_dict(value: Any) -> dict[str, Any]:
    """Елемент списку з запиту: замість сміття порожній словник, далі спрацює перевірка полів."""
    return value if isinstance(value, dict) else {}


def clean_text(value: Any, max_length: int = 1000, *, required: bool = False) -> str:
    text = value.strip() if isinstance(value, str) else ""
    if len(text) > max_length or (required and not text):
        raise AppError("Перевірте заповнення полів.")
    return text


def round_half_up(value: float) -> int:
    """Звичайне округлення: round() у Python округлює 0,5 до парного."""
    return math.floor(value + 0.5)


def to_cents(value: Any) -> int:
    # Подвійне порівняння відсіює також NaN та нескінченність.
    if not is_number(value) or not 0 <= value <= MAX_AMOUNT:
        raise AppError("Некоректна грошова сума.")
    kop = round_half_up(value * 100)
    if abs(value * 100 - kop) > 0.00001:
        raise AppError("Некоректна грошова сума.")
    return kop


def total_cents(items: Iterable[dict[str, Any]]) -> int:
    return sum(to_cents(item["amount"]) for item in items)


def clean_amount(value: Any, max_kop: int) -> float:
    kop = to_cents(value)
    if not 0 < kop <= max_kop:
        raise AppError("Сума перевищує допустимий залишок або дорівнює нулю.")
    return kop_to_float(kop)


def clean_date(value: Any) -> str:
    try:
        if isinstance(value, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
            date.fromisoformat(value)
            return value
    except ValueError:
        pass
    raise AppError("Некоректна дата.")


def format_money(value: float) -> str:
    """12345.5 → «12 345,5 ₴»: у такому вигляді суми записані в історії заявок."""
    text = f"{Decimal(str(value)).quantize(Decimal('0.01'), ROUND_HALF_UP):,f}".rstrip("0").rstrip(".")
    return text.replace(",", "\u00a0").replace(".", ",") + " ₴"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def receipt_label(receipt_type: Any) -> str:
    return RECEIPT_TYPES.get(receipt_type) or "Відшкодування чеків"
