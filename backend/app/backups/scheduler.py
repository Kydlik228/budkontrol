"""Автоматичні резервні копії. Працюють разом із сервером."""
from __future__ import annotations

import threading
import time

from app.core.config import settings
from app.core.database import Database
from app.core.factories import build_services
from app.core.logging import log

RETRY_SECONDS = 600


def seconds_until_next() -> float:
    """Рахує від останньої копії на диску, тому перезапуск сервера не зсуває розклад."""
    copies = [path.stat().st_mtime for path in settings.BACKUPS_DIR.glob("budkontrol-backup-*.json")]
    if not copies:
        return 0
    return max(0.0, max(copies) + settings.BACKUP_INTERVAL_HOURS * 3600 - time.time())


def save_backup() -> None:
    # Окреме з'єднання: поки пишеться копія, сайт працює без затримок.
    db = Database(settings.DB_PATH)
    try:
        path, _ = build_services(db).backups.save_to_disk()
    finally:
        db.close()
    log.info("Резервну копію збережено: %s", path.name)


class BackupScheduler:
    def __init__(self) -> None:
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="backups", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=10)

    def _run(self) -> None:
        delay = seconds_until_next()
        while not self._stop.wait(delay):
            try:
                save_backup()
                delay = seconds_until_next()
            except Exception:
                log.exception("Не вдалося зберегти резервну копію")
                delay = RETRY_SECONDS
