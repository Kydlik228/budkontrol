from __future__ import annotations

from sqlalchemy import Index
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import EMPTY, Base, request_fk


class Payment(Base):
    __tablename__ = "payments"
    __table_args__ = (Index("idx_pay_req", "request_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[int] = request_fk()
    amount_kop: Mapped[int]
    pay_date: Mapped[str]
    method: Mapped[str]
    note: Mapped[str] = mapped_column(server_default=EMPTY)
    created_by: Mapped[str] = mapped_column(server_default=EMPTY)
    created_at: Mapped[str]
