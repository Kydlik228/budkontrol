from __future__ import annotations

from sqlalchemy import CheckConstraint, Index, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import EMPTY, Base, external_id


class Request(Base):
    __tablename__ = "requests"
    __table_args__ = (
        CheckConstraint("stage IN ('new', 'returned', 'approved')", name="stage"),
        Index("idx_req_stage", "stage"),
        Index("idx_req_person", "person_tg_id"),
    )
    id: Mapped[int] = external_id()
    project: Mapped[str]
    person_tg_id: Mapped[int | None]
    person: Mapped[str]
    engineer: Mapped[str] = mapped_column(server_default=EMPTY)
    executor: Mapped[str] = mapped_column(server_default=EMPTY)
    title: Mapped[str]
    category: Mapped[str] = mapped_column(server_default=text("'Роботи'"))
    unit: Mapped[str] = mapped_column(server_default=EMPTY)
    quantity: Mapped[float | None]
    amount_kop: Mapped[int]
    approved_kop: Mapped[int] = mapped_column(server_default=text("0"))
    stage: Mapped[str]
    created_at: Mapped[str]
    due_date: Mapped[str]
    review_at: Mapped[str | None]
    note: Mapped[str] = mapped_column(server_default=EMPTY)
    description: Mapped[str] = mapped_column(server_default=EMPTY)
