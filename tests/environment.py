"""Окрема тимчасова база PostgreSQL для кожного набору тестів. Після завершення її видалено."""
import atexit
import os
import tempfile
import uuid

import psycopg
from alembic import command
from alembic.config import Config
from sqlalchemy.engine import make_url

# Будь-яка наявна база сервера, де роль має право CREATEDB. Самі дані цієї бази тести не чіпають.
ADMIN_URL = os.getenv("TEST_DATABASE_URL", "postgresql:///postgres")


def _admin(sql: str) -> None:
    with psycopg.connect(ADMIN_URL, autocommit=True, connect_timeout=12) as connection:
        connection.execute(sql)


def create_database() -> str:
    """Порожня база без таблиць. Повертає її адресу."""
    name = "budkontrol_test_" + uuid.uuid4().hex[:12]
    _admin(f'CREATE DATABASE "{name}"')
    atexit.register(_admin, f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
    return make_url(ADMIN_URL).set(database=name).render_as_string(hide_password=False)


def prepare(**env: str) -> str:
    """Задає налаштування та створює базу. Викликати до імпорту app: він читає налаштування одразу."""
    folder = tempfile.TemporaryDirectory()
    atexit.register(folder.cleanup)
    os.environ.update({
        "BK_ENV_FILE": os.devnull, "DATA_DIR": folder.name, "DATABASE_URL": create_database(),
        "BOT_TOKEN": "test", "TWO_FACTOR_REQUIRED": "false", **env,
    })
    migrate()
    return folder.name


def migrate(target: str = "head") -> None:
    from app.core.config import BACKEND_DIR

    command.upgrade(Config(BACKEND_DIR / "alembic.ini"), target)
