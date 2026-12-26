from __future__ import annotations

import time

from app.auth.repository import LoginAttemptRepository
from app.common.errors import TooManyRequestsError

WINDOW = 900
PASSWORD_LIMIT = 10
CODE_LIMIT = 5


class AttemptLimiter:
    """Обмежує кількість невдалих спроб за 15 хвилин."""

    def __init__(self, repo: LoginAttemptRepository) -> None:
        self.repo = repo

    def register(self, key: str, limit: int) -> None:
        """Рахує спробу ще до перевірки, щоб паралельні запити не обійшли обмеження."""
        now = time.time()
        if self.repo.add(key, now, now + WINDOW) > limit:
            raise TooManyRequestsError("Забагато спроб. Спробуйте через 15 хвилин.")

    def clear(self, key: str) -> None:
        self.repo.delete(key)
