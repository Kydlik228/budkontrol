from __future__ import annotations

from sqlalchemy import Index
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import EMPTY, Base, request_fk


class Refund(Base):
    __tablename__ = "refunds"
    __table_args__ = (Index("idx_ref_req", "request_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[int] = request_fk()
    amount_kop: Mapped[int]
    date: Mapped[str]
    note: Mapped[str] = mapped_column(server_default=EMPTY)
    created_by: Mapped[str] = mapped_column(server_default=EMPTY)
