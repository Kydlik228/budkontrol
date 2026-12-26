from __future__ import annotations

from sqlalchemy import CheckConstraint, Index, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import EMPTY, Base, request_fk


class Attachment(Base):
    __tablename__ = "attachments"
    __table_args__ = (
        CheckConstraint("kind IN ('photo', 'document')", name="kind"),
        Index("idx_att_rep", "report_id"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[int] = request_fk()
    report_id: Mapped[str | None]
    tg_file_id: Mapped[str] = mapped_column(server_default=EMPTY)
    kind: Mapped[str]
    orig_name: Mapped[str]
    local_path: Mapped[str] = mapped_column(server_default=EMPTY)
    mime_type: Mapped[str] = mapped_column(server_default=EMPTY)
    size_bytes: Mapped[int] = mapped_column(server_default=text("0"))
    created_at: Mapped[str]
