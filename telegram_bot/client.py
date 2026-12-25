from __future__ import annotations

from backend.domain import _kyiv_tz
from datetime import datetime, timedelta, timezone
from typing import Any
import json
import urllib.error
import urllib.parse
import urllib.request


class TelegramError(RuntimeError):
    def __init__(self, code: int, description: str, retry_after: int | None = None) -> None:
        super().__init__(f"Telegram API {code}: {description}")
        self.code = code
        self.description = description
        self.retry_after = retry_after


class TelegramClient:
    def __init__(self, token: str) -> None:
        self.token = token
        self.api_base = f"https://api.telegram.org/bot{token}"
        self.file_base = f"https://api.telegram.org/file/bot{token}"

    def call(self, method: str, payload: dict[str, Any] | None = None, timeout: int = 40) -> Any:
        url = f"{self.api_base}/{method}"
        data = json.dumps(payload or {}, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json; charset=utf-8"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
        except urllib.error.HTTPError as e:
            raw = e.read()
            try:
                body = json.loads(raw.decode("utf-8", errors="replace"))
            except Exception:
                raise TelegramError(e.code, raw.decode("utf-8", errors="replace")[:300])
            retry = body.get("parameters", {}).get("retry_after")
            raise TelegramError(e.code, body.get("description", str(e)), retry)
        body = json.loads(raw.decode("utf-8"))
        if not body.get("ok"):
            retry = body.get("parameters", {}).get("retry_after")
            raise TelegramError(int(body.get("error_code", 0)), body.get("description", "unknown"), retry)
        return body.get("result")


def ikb(rows: list[list[tuple[str, str]]]) -> dict[str, Any]:
    return {
        "inline_keyboard": [
            [{"text": label, "callback_data": cb} for label, cb in row]
            for row in rows
            if row
        ]
    }


def rkb(rows: list[list[str]]) -> dict[str, Any]:
    return {
        "keyboard": [[{"text": label} for label in row] for row in rows],
        "resize_keyboard": True,
        "is_persistent": True,
    }


def silent_delivery(now=None):
    now = now or datetime.now(timezone.utc)
    return not 9 <= now.astimezone(_kyiv_tz(now)).hour < 18
