from __future__ import annotations

import hashlib
import hmac
import json
import time
import urllib.parse
from pathlib import Path
from typing import Any


def token_digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def verify_telegram_init_data(init_data: str, bot_token: str, max_age: int = 86400) -> dict[str, Any] | None:
    """Перевірка підпису Telegram.WebApp.initData (HMAC-SHA256)."""
    if not init_data or not bot_token:
        return None
    try:
        pairs = dict(urllib.parse.parse_qsl(init_data, keep_blank_values=True, strict_parsing=True))
    except ValueError:
        return None
    received_hash = pairs.pop("hash", None)
    if not received_hash:
        return None
    data_check_string = "\n".join(f"{key}={pairs[key]}" for key in sorted(pairs))
    secret_key = hmac.new(b"WebAppData", bot_token.encode("utf-8"), hashlib.sha256).digest()
    expected_hash = hmac.new(secret_key, data_check_string.encode("utf-8"), hashlib.sha256).hexdigest()
    if not received_hash.isascii() or not hmac.compare_digest(expected_hash, received_hash):
        return None
    try:
        auth_date = int(pairs.get("auth_date", "0") or "0")
    except ValueError:
        return None
    if auth_date > time.time() + 30:
        return None
    if max_age > 0 and (time.time() - auth_date) > max_age:
        return None
    try:
        return json.loads(pairs.get("user") or "null")
    except json.JSONDecodeError:
        return None


def safe_static_path(root: Path, rel_path: str) -> Path | None:
    candidate = (root / (rel_path.lstrip("/") or "index.html")).resolve()
    try:
        candidate.relative_to(root)
    except ValueError:
        return None
    if candidate.is_dir():
        candidate = candidate / "index.html"
    return candidate if candidate.is_file() else None
