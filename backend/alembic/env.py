"""Alembic: адреса бази береться з DATABASE_URL у backend/.env."""
from alembic import context
from sqlalchemy import create_engine, pool, text
from sqlalchemy.engine import make_url

from app import models_registry  # noqa: F401
from app.core.config import settings
from app.core.db import SCHEMA, Base

target_metadata = Base.metadata
# Службова таблиця старого імпорту із SQLite, моделлю не описана.
UNMANAGED = {"migration_state"}


def include_name(name, type_, parent_names):
    if type_ == "schema":
        return name == SCHEMA
    return not (type_ == "table" and name in UNMANAGED)


OPTIONS = dict(
    target_metadata=target_metadata,
    version_table_schema=SCHEMA,
    include_schemas=True,
    include_name=include_name,
)


def database_url():
    if not settings.DATABASE_URL:
        raise RuntimeError("Не задано DATABASE_URL у .env")
    return make_url(settings.DATABASE_URL).set(drivername="postgresql+psycopg")


if context.is_offline_mode():
    context.configure(url=database_url(), literal_binds=True, **OPTIONS)
    with context.begin_transaction():
        context.execute(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}")
        context.run_migrations()
else:
    # Роль budkontrol має однойменну схему типовою, і Alembic не впізнав би таблиці.
    engine = create_engine(database_url(), poolclass=pool.NullPool,
                           connect_args={"options": "-c search_path=public"})
    with engine.begin() as connection:
        # Схема потрібна до створення таблиці alembic_version.
        if not connection.scalar(text("SELECT to_regnamespace(:name)"), {"name": SCHEMA}):
            connection.execute(text(f"CREATE SCHEMA {SCHEMA}"))
        context.configure(connection=connection, **OPTIONS)
        with context.begin_transaction():
            context.run_migrations()
