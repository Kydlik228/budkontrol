"""Alembic: адреса бази береться з DATABASE_URL у backend/.env."""
from alembic import context
from sqlalchemy import create_engine, pool, text
from sqlalchemy.engine import make_url

from app import models_registry  # noqa: F401
from app.core.config import settings
from app.core.db import SCHEMA, TRAINING_SCHEMA, Base


def include_name(name, type_, _parent_names):
    return name == SCHEMA if type_ == "schema" else True


def configure(schema, **options):
    context.configure(
        target_metadata=Base.metadata, version_table_schema=schema, include_schemas=True, include_name=include_name,
        **options,
    )


def database_url():
    if not settings.DATABASE_URL:
        raise RuntimeError("Не задано DATABASE_URL у .env")
    return make_url(settings.DATABASE_URL).set(drivername="postgresql+psycopg")


def run_online(connection, schema):
    # Схема потрібна до створення таблиці alembic_version.
    if not connection.scalar(text("SELECT to_regnamespace(:name)"), {"name": schema}):
        connection.execute(text(f"CREATE SCHEMA {schema}"))
    # Моделі описують робочу схему, а op.create_table(schema=SCHEMA) має створити таблицю в потрібній.
    connection.execution_options(schema_translate_map={SCHEMA: schema})
    configure(schema, connection=connection)
    # Порівнюючи моделі з базою, Alembic не впізнав би таблиць зі схеми, яка є в search_path.
    connection.execute(text(f"SET LOCAL search_path TO {'public' if is_autogenerate() else schema}"))
    with context.begin_transaction():
        context.run_migrations()


def is_autogenerate():
    """Команди revision та check лише порівнюють моделі з базою."""
    return "revision_context" in context.get_context().opts


if context.is_offline_mode():
    raise RuntimeError("Режим --sql не підтримується: міграції виконуються у двох схемах.")

engine = create_engine(database_url(), poolclass=pool.NullPool)
with engine.begin() as connection:
    run_online(connection, SCHEMA)
    # Навчальна схема має ті самі таблиці, тож для порівняння вистачає робочої.
    if not is_autogenerate():
        run_online(connection, TRAINING_SCHEMA)
