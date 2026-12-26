from __future__ import annotations

from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, request_fk


class WorkItem(Base):
    __tablename__ = "work_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[int] = request_fk()
    pos: Mapped[int]
    title: Mapped[str]
    unit: Mapped[str]
    quantity: Mapped[float]
    price_kop: Mapped[int | None]
