"""Повна копія робочої бази: ZIP, у якому кожна таблиця окремим файлом у форматі COPY."""
from __future__ import annotations

import json
import zipfile
from pathlib import Path

from sqlalchemy import Table

from app import models_registry  # noqa: F401
from app.core.database import Database
from app.core.db import Base

MANIFEST = "manifest.json"
# Таблиці, на які є посилання, йдуть першими.
TABLES: list[Table] = Base.metadata.sorted_tables


def _target(table: Table) -> str:
    return f'"{table.name}"({", ".join(f'"{name}"' for name in table.columns.keys())})'


def _count(db: Database, table: Table) -> int:
    return db.conn.execute(f'SELECT count(*) FROM "{table.name}"').fetchone()[0]


def _schema_version(db: Database) -> str:
    return db.conn.execute("SELECT version_num FROM alembic_version").fetchone()[0]


def write_archive(db: Database, path: Path) -> None:
    with db.read_snapshot(), zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        counts = {}
        for table in TABLES:
            counts[table.name] = _count(db, table)
            with archive.open(table.name + ".copy", "w") as file, db.conn.raw.cursor() as cursor:
                with cursor.copy(f"COPY {_target(table)} TO STDOUT") as copy:
                    for chunk in copy:
                        file.write(chunk)
        archive.writestr(MANIFEST, json.dumps({"schema_version": _schema_version(db), "rows": counts}, indent=2))


def restore_archive(db: Database, path: Path) -> dict[str, int]:
    """Заповнює порожню базу. Якщо щось не збігається, база лишається порожньою."""
    with zipfile.ZipFile(path) as archive, db.transaction():
        manifest = json.loads(archive.read(MANIFEST))
        version = _schema_version(db)
        if manifest["schema_version"] != version:
            raise ValueError(f"Копію зроблено для версії бази {manifest['schema_version']}, а зараз {version}.")
        # У meta порожньої бази вже є лічильник номерів заявок.
        db.conn.execute("DELETE FROM meta WHERE key='next_request_id'")
        filled = [table.name for table in TABLES if _count(db, table)]
        if filled:
            raise ValueError("База не порожня: " + ", ".join(filled))
        for table in TABLES:
            with archive.open(table.name + ".copy") as file, db.conn.raw.cursor() as cursor:
                with cursor.copy(f"COPY {_target(table)} FROM STDIN") as copy:
                    while chunk := file.read(65536):
                        copy.write(chunk)
            if _count(db, table) != manifest["rows"][table.name]:
                raise ValueError(f"Копія пошкоджена: таблиця {table.name}")
            _restore_sequence(db, table)
    return manifest["rows"]


def _restore_sequence(db: Database, table: Table) -> None:
    """Нові записи мають отримувати номери після відновлених."""
    for column in table.primary_key:
        sequence = db.conn.execute(
            "SELECT pg_get_serial_sequence(%s, %s)", (table.name, column.name)
        ).fetchone()[0]
        if sequence:
            db.conn.execute(
                f'SELECT setval(%s, COALESCE(MAX("{column.name}"), 0) + 1, false) FROM "{table.name}"', (sequence,)
            )
