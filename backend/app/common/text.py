from __future__ import annotations

import html
import re
from decimal import Decimal
from typing import Any


def esc(val: Any) -> str:
    return html.escape("" if val is None else str(val), quote=True)


def norm_uk(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").strip()).casefold()


def fmt_qty(val: float | None) -> str:
    if val is None or val <= 0:
        return "—"
    d = Decimal(str(val)).normalize()
    s = format(d, "f")
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s.replace(".", ",")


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
