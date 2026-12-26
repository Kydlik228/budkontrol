"""Приклади відповідей входу для /docs."""
from typing import Any

from app.core.openapi import json_examples

_SETUP = {"secret": "JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP", "qr": "<svg>…</svg>"}
_CODES = ["1a2b-3c4d-5e6f", "… усього 8 кодів"]

_DONE: tuple[str, dict[str, Any]] = (
    "Вхід завершено → вставте token в Authorize", {"token": "9f2c…"}
)
_CODE: tuple[str, dict[str, Any]] = (
    "Потрібен код → POST /api/login/code", {"step": "code", "ticket": "41ab…"}
)
_PASSWORD: tuple[str, dict[str, Any]] = (
    "Пароль тимчасовий → POST /api/login/password", {"step": "password", "ticket": "7c0e…"}
)
_CONNECT: tuple[str, dict[str, Any]] = (
    "Треба підключити Google Authenticator → POST /api/login/setup",
    {"step": "setup", "ticket": "b85d…", "setup": _SETUP},
)

LOGIN = json_examples({"token": _DONE, "code": _CODE, "password": _PASSWORD, "setup": _CONNECT})
MINI_APP = json_examples({"token": _DONE, "code": _CODE, "setup": _CONNECT})
CODE = json_examples({
    "token": _DONE,
    "remember": ("Вхід завершено, пристрій запам’ятовано", {"token": "9f2c…", "device": "e310…"}),
    "password": _PASSWORD,
    "setup": _CONNECT,
})
PASSWORD = json_examples({"token": _DONE, "setup": _CONNECT})
SETUP = json_examples({
    "token": ("Вхід завершено, збережіть резервні коди", {"token": "9f2c…", "recovery_codes": _CODES}),
})
CHANGED = json_examples({"token": ("Новий token → замініть старий в Authorize", {"token": "9f2c…"})})
START_SETUP = json_examples({
    "setup": ("Додайте secret у застосунок → POST /api/account/two-factor/enable", {"step": "setup", "setup": _SETUP}),
})
ENABLED = json_examples({
    "token": (
        "Увімкнено. Збережіть резервні коди й замініть token в Authorize",
        {"token": "9f2c…", "recovery_codes": _CODES},
    ),
})
