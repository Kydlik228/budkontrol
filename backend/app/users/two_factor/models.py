from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import EMPTY, Base, external_id


class TwoFactor(Base):
    """Секрети Google Authenticator, зашифровані ключем TWO_FACTOR_KEY."""
    __tablename__ = "two_factor"
    uid: Mapped[int] = external_id()
    secret: Mapped[str] = mapped_column(server_default=EMPTY)
    # Новий секрет, який ще не підтвердили кодом.
    pending_secret: Mapped[str] = mapped_column(server_default=EMPTY)
    # Інтервал останнього використаного коду: той самий код не діє двічі.
    last_step: Mapped[int] = mapped_column(server_default=text("0"))
    # JSON-список хешів невикористаних резервних кодів.
    recovery: Mapped[str] = mapped_column(server_default=text("'[]'"))
