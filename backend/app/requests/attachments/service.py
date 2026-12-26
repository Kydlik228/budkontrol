from __future__ import annotations

import base64
import hashlib
import secrets
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.core.database import Database
from app.meta.repository import MetaRepository
from app.requests.requests.service import RequestService

MAX_FILES = 15
MAX_FILE_SIZE = 8_000_000
MAX_TOTAL_SIZE = 30_000_000
ACTIONS_WITH_FILES = ("new", "newReceipt", "edit", "editReceipt", "report")


@dataclass
class Upload:
    info: dict[str, Any]
    data: bytes


def detect_image_type(data: bytes) -> str:
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data[4:8] == b"ftyp" and data[8:12] in (b"heic", b"heix", b"mif1"):
        return "image/heic"
    if data[4:8] == b"ftyp" and data[8:12] == b"avif":
        return "image/avif"
    return ""


class AttachmentService:
    def __init__(self, db: Database, meta_repo: MetaRepository, request_service: RequestService) -> None:
        self.db = db
        self.meta_repo = meta_repo
        self.request_service = request_service

    @property
    def directory(self) -> Path:
        if self.db.path is None:
            raise RuntimeError("Ця база не має сховища файлів")
        return self.db.path.parent / ("training-documents" if self.db.is_training else "documents")

    def parse_uploads(self, raw_files: list[dict[str, Any]], action: Any) -> list[Upload]:
        if len(raw_files) > MAX_FILES or (raw_files and action not in ACTIONS_WITH_FILES):
            raise ValueError("Перевірте файли")
        uploads = [self._parse(raw) for raw in raw_files]
        if sum(len(upload.data) for upload in uploads) > MAX_TOTAL_SIZE:
            raise ValueError("До 30 МБ на заявку")
        return uploads

    def save(self, uploads: list[Upload]) -> None:
        if not uploads:
            return
        self.directory.mkdir(exist_ok=True, mode=0o700)
        for upload in uploads:
            with (self.directory / upload.info["key"]).open("xb") as stream:
                stream.write(upload.data)

    def read(self, user: dict[str, Any], request_id: int, key: str) -> tuple[bytes, str] | None:
        """Вміст і тип файлу, якщо користувач бачить заявку."""
        with self.db.lock:
            if not user.get("tester") and not self.request_service.get_visible(user, [request_id]):
                return None
            extra = self.meta_repo.get(f"v23:{request_id}", {})
        for group in (extra, *extra.get("reportInfo", {}).values()):
            for file in group.get("attachments", []):
                if file["key"] == key and len(key) == 48 and key.isalnum():
                    return (self.directory / key).read_bytes(), file["imageType"]
        return None

    @staticmethod
    def _parse(raw: dict[str, Any]) -> Upload:
        data = base64.b64decode(raw["data"], validate=True)
        if not 0 < len(data) <= MAX_FILE_SIZE:
            raise ValueError("До 8 МБ на файл")
        return Upload(
            info=dict(
                name=str(raw["name"])[:160],
                size=len(data),
                imageType=detect_image_type(data),
                key=secrets.token_hex(24),
                digest=hashlib.sha256(data).hexdigest(),
            ),
            data=data,
        )
