from __future__ import annotations

from typing import Any


def clean_staff_name(value: Any) -> str:
    name = " ".join(value.split()) if isinstance(value, str) else ""
    if not name or len(name) > 100 or not any(char.isalpha() for char in name) or "\x00" in name:
        raise ValueError("Введіть ПІБ до 100 символів.")
    return name
