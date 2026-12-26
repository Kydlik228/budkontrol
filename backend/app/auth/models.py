from __future__ import annotations

from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class WebAccess(Base):
    """Сесії, кроки входу та запам'ятовані пристрої."""
    __tablename__ = "web_access"
    digest: Mapped[str] = mapped_column(primary_key=True)
    uid: Mapped[int | None]
    kind: Mapped[str | None]
    expires: Mapped[int | None]


class LoginAttempt(Base):
    __tablename__ = "login_attempts"
    key: Mapped[str] = mapped_column(primary_key=True)
    attempts: Mapped[int]
    expires: Mapped[int]
