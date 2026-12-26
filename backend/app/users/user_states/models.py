from __future__ import annotations

from sqlalchemy.orm import Mapped

from app.core.db import Base, external_id


class UserState(Base):
    __tablename__ = "user_states"
    tg_id: Mapped[int] = external_id()
    flow: Mapped[str]
    step: Mapped[str]
    data_json: Mapped[str]
    updated_at: Mapped[str]
