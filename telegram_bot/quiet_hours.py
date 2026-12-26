from __future__ import annotations

from datetime import datetime, timezone

from backend.app.common.dates import kyiv_tz


def is_quiet_time(now: datetime | None = None) -> bool:
    """Поза робочим часом (9–18 за Києвом) повідомлення надходять без звуку."""
    now = now or datetime.now(timezone.utc)
    return not 9 <= now.astimezone(kyiv_tz(now)).hour < 18
