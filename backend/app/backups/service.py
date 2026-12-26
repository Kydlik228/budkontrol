from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.backups.archive import write_archive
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
        """Створює JSON для перегляду й ZIP для відновлення і прибирає найстаріші."""
        directory = settings.BACKUPS_DIR
        directory.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        json_path = directory / f"budkontrol-backup-{stamp}.json"
        archive_path = directory / f"budkontrol-{stamp}.zip"

        # Спершу тимчасовий файл, щоб не лишити неповну копію.
        tmp_json = json_path.with_suffix(".json.tmp")
        tmp_json.write_text(json.dumps(self.build_snapshot(), ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp_json, json_path)

        tmp_archive = archive_path.with_suffix(".zip.tmp")
        write_archive(self.db, tmp_archive)
        os.replace(tmp_archive, archive_path)

        self._remove_old(directory)
        return json_path, archive_path

    @staticmethod
    def _remove_old(directory: Path) -> None:
        for pattern in ("budkontrol-backup-*.json", "budkontrol-*.zip"):
            for old in sorted(directory.glob(pattern))[:-settings.BACKUP_KEEP_COUNT]:
                try:
                    old.unlink()
                except OSError:
                    pass
