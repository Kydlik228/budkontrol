from __future__ import annotations

from sqlalchemy import CheckConstraint, Index
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import EMPTY, Base, request_fk


class Report(Base):
    __tablename__ = "reports"
    __table_args__ = (
        CheckConstraint("state IN ('pending', 'accepted', 'rejected')", name="state"),
        Index("idx_rep_req", "request_id", "state"),
    )
    id: Mapped[str] = mapped_column(primary_key=True)
    request_id: Mapped[int] = request_fk()
    amount_kop: Mapped[int]
    date: Mapped[str]
    note: Mapped[str] = mapped_column(server_default=EMPTY)
    state: Mapped[str]
    review_at: Mapped[str | None]
    comment: Mapped[str] = mapped_column(server_default=EMPTY)
    created_by: Mapped[str] = mapped_column(server_default=EMPTY)
