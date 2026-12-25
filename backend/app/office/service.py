from __future__ import annotations

import time
from typing import Any

from app.auth.permissions import office_admin_ids
from app.core.database import Database
from app.meta.repository import MetaRepository
from app.office.schemas import ContactOut
from app.office.snapshot import SnapshotService
from app.users.users.repository import UserRepository
from app.users.users.service import UserService

CONTACT_LIFETIME = 7200


class OfficeService:
    """Дані головної сторінки кабінету."""

    def __init__(self, db: Database, meta_repo: MetaRepository, user_repo: UserRepository,
                 user_service: UserService, snapshots: SnapshotService) -> None:
        self.db = db
        self.meta_repo = meta_repo
        self.user_repo = user_repo
        self.user_service = user_service
        self.snapshots = snapshots

    def get_office(self, user: dict[str, Any]) -> dict[str, Any]:
        with self.db.read_snapshot():
            office = self.snapshots.build(user)
            if user["role"] in ("administrator", "pto"):
                office["members"] = [member.model_dump() for member in self.user_service.get_members()]
            if user["role"] == "administrator" and user.get("office_admin"):
                office["staff"] = [person.model_dump() for person in self.user_service.get_staff(user["tg_id"])]
        return office

    def get_admin_contacts(self) -> list[ContactOut]:
        contacts = []
        for uid, name in office_admin_ids():
            if not uid.isdigit():
                continue
            account = self.user_repo.get(int(uid))
            if account and (not account["active"] or account["role"] == "blocked"):
                continue
            info = self.meta_repo.get(f"contact:{uid}", {})
            fresh = info.get("updated", 0) > time.time() - CONTACT_LIFETIME
            contacts.append(ContactOut(id=uid, name=name, username=info.get("username", "") if fresh else ""))
        return contacts
