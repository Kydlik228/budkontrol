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
