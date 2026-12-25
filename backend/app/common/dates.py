from __future__ import annotations

from datetime import datetime, timedelta, timezone, tzinfo


def _last_sunday(year: int, month: int) -> datetime:
    if month == 12:
        last = datetime(year, 12, 31, tzinfo=timezone.utc)
    else:
        last = datetime(year, month + 1, 1, tzinfo=timezone.utc) - timedelta(days=1)
    return last - timedelta(days=(last.weekday() - 6) % 7)


def kyiv_tz(dt_utc: datetime) -> tzinfo:
    """Europe/Kyiv, також на Windows без пакета tzdata."""
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo("Europe/Kyiv")
    except Exception:
        start = _last_sunday(dt_utc.year, 3).replace(hour=1)
        end = _last_sunday(dt_utc.year, 10).replace(hour=1)
        return timezone(timedelta(hours=3 if start <= dt_utc < end else 2))


def now_utc_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def today_kyiv() -> str:
    now = datetime.now(timezone.utc)
    return now.astimezone(kyiv_tz(now)).strftime("%Y-%m-%d")
