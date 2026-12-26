from __future__ import annotations

import hashlib
import hmac
import json
import threading
import time
import urllib.parse
from typing import Any

from argon2 import PasswordHasher
from argon2.exceptions import Argon2Error, InvalidHashError
from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings

_hasher = PasswordHasher()
# Один хеш займає 64 МБ пам'яті, тому одночасно рахуємо не більше чотирьох.
_hash_slots = threading.BoundedSemaphore(4)


def hash_password(password: str) -> str:
    with _hash_slots:
        return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        with _hash_slots:
            return _hasher.verify(password_hash, password)
    except (Argon2Error, InvalidHashError):
        return False


def _cipher() -> Fernet:
    try:
        return Fernet(settings.TWO_FACTOR_KEY)
    except ValueError as exc:
        raise RuntimeError("Задайте TWO_FACTOR_KEY у backend/.env, приклад у .env.example") from exc


def check_two_factor_key() -> None:
    """Зупиняє запуск, якщо ключа немає: інакше бухгалтерія та ВТВ не змогли б увійти."""
    if settings.TWO_FACTOR_REQUIRED or settings.TWO_FACTOR_KEY:
        _cipher()


def encrypt_secret(value: str) -> str:
    return _cipher().encrypt(value.encode()).decode()


def decrypt_secret(value: str) -> str:
    try:
        return _cipher().decrypt(value.encode()).decode()
    except InvalidToken as exc:
        raise RuntimeError("Секрети зашифровано іншим TWO_FACTOR_KEY") from exc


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
