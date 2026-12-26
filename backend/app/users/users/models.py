from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import EMPTY, Base, external_id


class User(Base):
    __tablename__ = "users"
    tg_id: Mapped[int] = external_id()
    username: Mapped[str] = mapped_column(server_default=EMPTY)
    full_name: Mapped[str]
    role: Mapped[str]
    engineer: Mapped[str] = mapped_column(server_default=EMPTY)
    requested_role: Mapped[str] = mapped_column(server_default=EMPTY)
    created_at: Mapped[str]
    active: Mapped[int] = mapped_column(server_default=text("1"))
