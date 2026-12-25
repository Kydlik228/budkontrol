from __future__ import annotations

from typing import Any

from pydantic import BaseModel

from app.common.constants import ROLE_LABELS


class UserOut(BaseModel):
    tg_id: int
    name: str
    role: str
    role_label: str
    engineer: str
    work_role: str | None
    office_admin: bool
    can_test: bool
    tester: bool
    training_only: bool

    @classmethod
    def from_user(cls, user: dict[str, Any]) -> UserOut:
        role = user.get("role") or ""
        return cls(
            tg_id=user["tg_id"],
            name=user.get("full_name") or "",
            role=role,
            role_label=user.get("role_label") or ROLE_LABELS.get(role, ""),
            engineer=user.get("engineer") or "",
            work_role=user.get("work_role"),
            office_admin=bool(user.get("office_admin")),
            can_test=bool(user.get("can_test")),
            tester=bool(user.get("tester")),
            training_only=bool(user.get("training_only")),
        )


class StaffOut(BaseModel):
    id: int
    name: str
    role: str
    engineer: str
    requested: str
    admin: bool
    locked: bool


class MemberOut(BaseModel):
    name: str
    engineer: str
    role: str = "foreman"
    active: bool = True


class MeOut(BaseModel):
    user: UserOut
