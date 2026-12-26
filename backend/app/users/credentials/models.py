from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, external_id


class Credentials(Base):
    __tablename__ = "credentials"
    uid: Mapped[int] = external_id()
    login: Mapped[str] = mapped_column(unique=True)
    password_hash: Mapped[str]
    # Тимчасовий пароль від адміністратора треба змінити під час першого входу.
    must_change: Mapped[int] = mapped_column(server_default=text("1"))
    updated_at: Mapped[str]
