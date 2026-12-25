"""Локальний сервер з автоперезапуском: poetry run python -m app.scripts.dev_server"""
import shlex
import sys
from pathlib import Path

from watchfiles import run_process

from app.core.config import BACKEND_DIR


def relevant(_change, path: str) -> bool:
    # Фронтенд перезапуску не потребує: достатньо оновити сторінку.
    return Path(path).suffix in {".py", ".mjs", ".sql"} or Path(path).name == ".env"


if __name__ == "__main__":
    # .env читає дочірній процес, тому його зміни теж підхоплюються.
    paths = [p for p in (BACKEND_DIR / "app", BACKEND_DIR / ".env") if p.exists()]
    run_process(*paths, target=shlex.join([sys.executable, "-m", "app.main"]),
                target_type="command", watch_filter=relevant)
