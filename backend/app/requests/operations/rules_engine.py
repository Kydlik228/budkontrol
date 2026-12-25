"""Міст до фінансових правил на JavaScript (rules/*.mjs)."""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any

from app.common.errors import AppError

RULES_PATH = Path(__file__).parent / "rules" / "rules.mjs"
TIMEOUT_SECONDS = 8


def run_rules(context: dict[str, Any]) -> dict[str, Any]:
    """Повертає {"result": ..., "changes": [...]} або піднімає AppError."""
    process = subprocess.run(
        ["node", str(RULES_PATH)],
        input=json.dumps(context).encode(),
        capture_output=True,
        env={"PATH": os.environ["PATH"]},
        timeout=TIMEOUT_SECONDS,
    )
    if process.returncode:
        raise ValueError("Помилка перевірки операції")
    output = json.loads(process.stdout)
    if "error" in output:
        raise AppError(output["error"], output["status"])
    return output
