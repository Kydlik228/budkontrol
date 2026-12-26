from __future__ import annotations

from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, request_fk


class History(Base):
    __tablename__ = "history"
    id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[int] = request_fk()
    date: Mapped[str]
    actor: Mapped[str]
    role: Mapped[str]
    action: Mapped[str]
