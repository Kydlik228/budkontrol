from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
ROOT_DIR = BACKEND_DIR.parent


def parse_ids(raw: Any) -> set[int]:
    if isinstance(raw, str):
        return {int(part) for part in re.split(r"[,\s;]+", raw.strip()) if part.isdigit()}
    return {int(value) for value in raw}


class Settings(BaseSettings):
    # --- База даних ---
    STORAGE: Literal["", "postgres", "sqlite"] = Field("", validation_alias="BK_STORAGE")
    DATABASE_URL: str = ""

    # --- Вебсервер ---
    WEB_HOST: str = "0.0.0.0"
    WEB_PORT: int = 8000
    SITE_DIR: Path = ROOT_DIR / "frontend" / "dist"
    INIT_DATA_MAX_AGE: int = 86400
    # Сторінка /docs з описом API, лише для розробки
    API_DOCS: bool = False

    # --- Файли та резервні копії ---
    DATA_DIR: Path = Path("data")
    DB_PATH: Path = Path("budkontrol.db")
    BACKUP_INTERVAL_HOURS: float = 3.0
    BACKUP_KEEP_COUNT: int = 20

    # --- Telegram ---
    BOT_TOKEN: str = ""
    APP_URL: str = Field("", validation_alias="BK_MINI_URL")

    # --- Вхід ---
    # Чи обов'язковий Google Authenticator для адміністраторів, бухгалтерії та ВТВ
    TWO_FACTOR_REQUIRED: bool = True
    # Ключ Fernet, яким зашифровано секрети в базі
    TWO_FACTOR_KEY: str = ""

    # --- Доступ ---
    ADMIN_IDS: Annotated[frozenset[int], NoDecode] = frozenset()
    OFFICE_ADMINS: dict[str, str] = Field(default_factory=dict, validation_alias="BK_OFFICE_ADMINS")
    # Захищені адміністратори: перші отримують роль ВТВ, другі очікують призначення.
    PROTECTED_PTO_ADMINS: Annotated[tuple[str, ...], NoDecode] = Field((), validation_alias="BK_PROTECTED_PTO_ADMINS")
    PROTECTED_PENDING_ADMINS: Annotated[tuple[str, ...], NoDecode] = Field(
        (), validation_alias="BK_PROTECTED_PENDING_ADMINS"
    )
    TEMP_ADMIN_ID: str = Field("", validation_alias="BK_TEMP_ADMIN_ID")
    TEMP_ADMIN_END: int = Field(0, validation_alias="BK_TEMP_ADMIN_END")

    # --- Навчальний режим ---
    # Після старту тут зберігається ID, знайдений за TEST_NAME.
    TEST_TG_ID: str = Field("", validation_alias="BK_TEST_TG_ID")
    TEST_NAME: str = Field("", validation_alias="BK_TEST_NAME")
    TRAINING_ACCOUNTS: dict[str, str] = Field(default_factory=dict, validation_alias="BK_TRAINING_ACCOUNTS")

    model_config = SettingsConfigDict(
        # Тести задають BK_ENV_FILE=/dev/null, щоб не читати робочі налаштування.
        env_file=os.getenv("BK_ENV_FILE") or BACKEND_DIR / ".env",
        env_file_encoding="utf-8-sig",
        env_ignore_empty=True,
        str_strip_whitespace=True,
        extra="ignore",
    )

    @field_validator("STORAGE", mode="before")
    @classmethod
    def normalize_storage(cls, value: Any) -> Any:
        return value.strip().lower() if isinstance(value, str) else value

    @field_validator("ADMIN_IDS", mode="before")
    @classmethod
    def split_admin_ids(cls, value: Any) -> frozenset[int]:
        return frozenset(parse_ids(value))

    @field_validator("PROTECTED_PTO_ADMINS", "PROTECTED_PENDING_ADMINS", mode="before")
    @classmethod
    def split_protected_ids(cls, value: Any) -> tuple[str, ...]:
        return tuple(str(uid) for uid in sorted(parse_ids(value)))

    @field_validator("BACKUP_INTERVAL_HOURS")
    @classmethod
    def limit_backup_interval(cls, value: float) -> float:
        return max(0.5, value)

    @field_validator("BACKUP_KEEP_COUNT")
    @classmethod
    def limit_backup_count(cls, value: int) -> int:
        return max(3, value)

    @model_validator(mode="after")
    def resolve_paths(self) -> Settings:
        """Відносні шляхи рахуються від кореня репозиторію."""
        db_path_given = "DB_PATH" in self.model_fields_set
        self.DATA_DIR = (ROOT_DIR / self.DATA_DIR).resolve()
        self.DB_PATH = ((ROOT_DIR if db_path_given else self.DATA_DIR) / self.DB_PATH).resolve()
        self.SITE_DIR = (ROOT_DIR / self.SITE_DIR).resolve()
        if not self.SITE_DIR.exists() and self.SITE_DIR.name == "site":
            self.SITE_DIR = ROOT_DIR / "frontend" / "dist"
        return self

    @property
    def use_postgres(self) -> bool:
        """BK_STORAGE має пріоритет; без нього PostgreSQL вмикає DATABASE_URL."""
        return self.STORAGE == "postgres" or (not self.STORAGE and bool(self.DATABASE_URL))

    @property
    def UPLOADS_DIR(self) -> Path:
        return self.DATA_DIR / "uploads"

    @property
    def BACKUPS_DIR(self) -> Path:
        return self.DATA_DIR / "backups"


settings = Settings()
