from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any
import csv
import html
import io
import re


# ---------------------------------------------------------------------------
# Час (Europe/Kyiv без обов’язкового пакета tzdata на Windows)
# ---------------------------------------------------------------------------

def _last_sunday(year: int, month: int) -> datetime:
    if month == 12:
        last = datetime(year, 12, 31, tzinfo=timezone.utc)
    else:
        last = datetime(year, month + 1, 1, tzinfo=timezone.utc) - timedelta(days=1)
    offset = (last.weekday() - 6) % 7
    return last - timedelta(days=offset)


def _kyiv_tz(dt_utc: datetime) -> timezone:
    try:
        from zoneinfo import ZoneInfo  # type: ignore
        return ZoneInfo("Europe/Kyiv")  # type: ignore[return-value]
    except Exception:
        start = _last_sunday(dt_utc.year, 3).replace(hour=1, minute=0, second=0, microsecond=0)
        end = _last_sunday(dt_utc.year, 10).replace(hour=1, minute=0, second=0, microsecond=0)
        return timezone(timedelta(hours=3 if start <= dt_utc < end else 2))


def now_utc_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def to_kyiv(dt_iso: str | None) -> datetime | None:
    if not dt_iso:
        return None
    s = dt_iso.strip()
    if len(s) == 10 and re.match(r"^\d{4}-\d{2}-\d{2}$", s):
        s += "T12:00:00Z"
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    dt_utc = dt.astimezone(timezone.utc)
    return dt_utc.astimezone(_kyiv_tz(dt_utc))


def today_kyiv() -> str:
    now_u = datetime.now(timezone.utc)
    return now_u.astimezone(_kyiv_tz(now_u)).strftime("%Y-%m-%d")


def fmt_date(s: str | None) -> str:
    dt = to_kyiv(s)
    return dt.strftime("%d.%m.%Y") if dt else "—"


def fmt_time(s: str | None) -> str:
    dt = to_kyiv(s)
    return dt.strftime("%d.%m.%Y %H:%M") if dt else "—"


# ---------------------------------------------------------------------------
# Гроші (у цілих копійках, без IEEE-754 похибок) та форматування
# ---------------------------------------------------------------------------

MAX_MONEY_KOP = 1_000_000_000 * 100  # 1 млрд грн


def parse_decimal_input(raw: str) -> Decimal:
    s = (raw or "").strip()
    s = re.sub(r"(?i)(грн\.?|uah|₴)", "", s)
    s = s.replace("\u00a0", "").replace("\u202f", "").replace(" ", "")
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    else:
        s = s.replace(",", ".")
    if not s or not re.match(r"^[+-]?\d+(\.\d+)?$", s):
        raise ValueError("Введіть коректне число.")
    try:
        val = Decimal(s)
    except InvalidOperation:
        raise ValueError("Введіть коректне число.")
    if not val.is_finite():
        raise ValueError("Введіть скінченне число.")
    return val


def parse_money_kop(raw: str, *, allow_zero: bool = False) -> int:
    val = parse_decimal_input(raw)
    if allow_zero:
        if val < 0:
            raise ValueError("Сума не може бути від’ємною.")
    else:
        if val <= 0:
            raise ValueError("Сума має бути більшою за нуль.")
    kop = int((val * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    if kop > MAX_MONEY_KOP:
        raise ValueError("Сума занадто велика.")
    if not allow_zero and kop <= 0:
        raise ValueError("Сума має бути не меншою за 0,01 ₴.")
    return kop


def parse_qty(raw: str) -> float:
    val = parse_decimal_input(raw)
    if val <= 0:
        raise ValueError("Кількість має бути більшою за нуль.")
    if val > Decimal("100000000"):
        raise ValueError("Кількість занадто велика.")
    return float(val)


def line_amount_kop(qty: float, price_kop: int | None) -> int | None:
    if price_kop is None:
        return None
    d = Decimal(str(qty)) * Decimal(price_kop)
    return int(d.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def kop_to_float(kop: int) -> float:
    return round(kop / 100.0, 2)


def fmt_money(kop: int) -> str:
    sign = "-" if kop < 0 else ""
    abs_kop = abs(int(kop))
    uah, cents = divmod(abs_kop, 100)
    uah_str = f"{uah:,}".replace(",", "\u00a0")
    if cents:
        return f"{sign}{uah_str},{cents:02d}\u00a0₴"
    return f"{sign}{uah_str}\u00a0₴"


def fmt_qty(val: float | None) -> str:
    if val is None or val <= 0:
        return "—"
    d = Decimal(str(val)).normalize()
    s = format(d, "f")
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s.replace(".", ",")


def esc(val: Any) -> str:
    return html.escape("" if val is None else str(val), quote=True)


def sanitize_filename(name: str, fallback: str = "file") -> str:
    base = Path(name or fallback).name
    base = re.sub(r"[^\w.\-() а-яА-ЯіІїЇєЄґҐ]", "_", base, flags=re.UNICODE).strip(" ._")
    if not base:
        base = fallback
    return base[:120]


def csv_safe(val: Any) -> str:
    if val is None:
        return ""
    s = str(val)
    if s and s[0] in ("=", "+", "-", "@", "\t", "\r"):
        s = "'" + s
    return s


def make_csv_bytes(rows: list[list[Any]]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=";", quoting=csv.QUOTE_ALL, lineterminator="\r\n")
    for row in rows:
        writer.writerow([csv_safe(v) for v in row])
    return ("\ufeff" + buf.getvalue()).encode("utf-8")


def split_message(text: str, limit: int = 3900) -> list[str]:
    if len(text) <= limit:
        return [text]
    parts: list[str] = []
    cur = ""
    for line in text.split("\n"):
        while len(line) > limit:
            if cur:
                parts.append(cur)
                cur = ""
            parts.append(line[:limit])
            line = line[limit:]
        candidate = f"{cur}\n{line}" if cur else line
        if len(candidate) > limit:
            parts.append(cur)
            cur = line
        else:
            cur = candidate
    if cur:
        parts.append(cur)
    return parts


def parse_req_id(raw: str) -> int | None:
    s = (raw or "").strip().lstrip("№#").strip()
    if s.isdigit():
        return int(s)
    return None


def engineer_for_role(role: str) -> str | None:
    if role == "engineerS":
        return "Саша"
    if role == "engineerO":
        return "Олег"
    return None


def norm_uk(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").strip()).casefold()


def parse_work_lines(text: str) -> list[dict[str, Any]]:
    """
    Парсить один або кілька рядків формату:
      Назва роботи | од. | кількість | ціна за од.
    Дозволені роздільники: «|» або «;».
    """
    rows: list[dict[str, Any]] = []
    for idx, raw_line in enumerate(text.splitlines(), 1):
        line = raw_line.strip()
        if not line:
            continue
        sep = "|" if "|" in line else ";"
        parts = [p.strip() for p in line.split(sep)]
        if len(parts) != 4:
            raise ValueError(
                f"Рядок {idx}: вкажіть 4 поля через «|»:\n"
                "Назва роботи | од. | кількість | ціна"
            )
        title, unit, qty_raw, price_raw = parts
        if not title or len(title) > 160:
            raise ValueError(f"Рядок {idx}: назва роботи має бути від 1 до 160 символів.")
        if not unit or len(unit) > 30:
            raise ValueError(f"Рядок {idx}: одиниця виміру має бути від 1 до 30 символів.")
        qty = parse_qty(qty_raw)
        price_kop = parse_money_kop(price_raw, allow_zero=True)
        amt = line_amount_kop(qty, price_kop)
        if amt is None or amt > MAX_MONEY_KOP:
            raise ValueError(f"Рядок {idx}: завелика сума.")
        rows.append({"title": title, "unit": unit, "quantity": qty, "price_kop": price_kop})
    if not rows:
        raise ValueError("Не знайдено жодного рядка робіт.")
    return rows
