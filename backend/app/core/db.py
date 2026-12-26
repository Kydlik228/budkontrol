"""Базовий клас моделей SQLAlchemy. Моделі описують схему для Alembic."""
from __future__ import annotations

from sqlalchemy import BigInteger, Double, ForeignKey, MetaData, Text, text
from sqlalchemy.orm import DeclarativeBase, mapped_column

SCHEMA = "budkontrol"
# Навчальний режим: ті самі таблиці, але окремі дані.
TRAINING_SCHEMA = "budkontrol_training"
EMPTY = text("''")

# Назви збігаються з тими, що PostgreSQL уже дав обмеженням робочої бази.
NAMING_CONVENTION = {
    "pk": "%(table_name)s_pkey",
    "fk": "%(table_name)s_%(column_0_name)s_fkey",
    "uq": "%(table_name)s_%(column_0_name)s_key",
    "ck": "%(table_name)s_%(constraint_name)s_check",
}


class Base(DeclarativeBase):
    metadata = MetaData(schema=SCHEMA, naming_convention=NAMING_CONVENTION)
    type_annotation_map = {int: BigInteger, str: Text, float: Double}


def request_fk():
    return mapped_column(ForeignKey(f"{SCHEMA}.requests.id", ondelete="CASCADE"))


def external_id():
    """Первинний ключ, який задає застосунок, а не база."""
    return mapped_column(primary_key=True, autoincrement=False)
