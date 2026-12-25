from __future__ import annotations

from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import EMPTY, Base


class Project(Base):
    __tablename__ = "projects"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(unique=True)
    added_by: Mapped[str] = mapped_column(server_default=EMPTY)
    created_at: Mapped[str | None]
