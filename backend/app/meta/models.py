from __future__ import annotations

from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class Meta(Base):
    __tablename__ = "meta"
    key: Mapped[str] = mapped_column(primary_key=True)
    value: Mapped[str]
