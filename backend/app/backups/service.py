from __future__ import annotations

import json
import os
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.core.config import settings
from app.core.database import Database
from app.office.snapshot import SnapshotService


class BackupService:
    def __init__(self, db: Database, snapshots: SnapshotService) -> None:
        self.db = db
        self.snapshots = snapshots

    def build_snapshot(self) -> dict[str, Any]:
        return self.snapshots.build()

    def save_to_disk(self) -> tuple[Path, Path]:
        """Створює копії JSON та SQLite і прибирає найстаріші."""
        directory = settings.BACKUPS_DIR
        directory.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        json_path = directory / f"budkontrol-backup-{stamp}.json"
        db_path = directory / f"budkontrol-{stamp}.db"

        # Спершу тимчасовий файл, щоб не лишити неповну копію.
        tmp_json = json_path.with_suffix(".json.tmp")
        tmp_json.write_text(json.dumps(self.build_snapshot(), ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp_json, json_path)

        tmp_db = db_path.with_suffix(".db.tmp")
        tmp_db.unlink(missing_ok=True)
        with self.db.lock, closing(sqlite3.connect(str(tmp_db))) as target:
            self.db.conn.backup(target)
        os.replace(tmp_db, db_path)

        self._remove_old(directory)
        return json_path, db_path

    @staticmethod
    def _remove_old(directory: Path) -> None:
        for pattern in ("budkontrol-backup-*.json", "budkontrol-*.db"):
            for old in sorted(directory.glob(pattern))[:-settings.BACKUP_KEEP_COUNT]:
                try:
                    old.unlink()
                except OSError:
                    pass
