from __future__ import annotations

from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class WebAccess(Base):
    __tablename__ = "web_access"
    digest: Mapped[str] = mapped_column(primary_key=True)
    uid: Mapped[int | None]
    kind: Mapped[str | None]
    expires: Mapped[int | None]
