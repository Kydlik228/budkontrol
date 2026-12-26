"""Відновлює повну копію в порожню базу: poetry run python -m app.scripts.restore_backup шлях/до/budkontrol-....zip

Спершу створіть базу і виконайте alembic upgrade head. Фото й документи в копію не входять:
вони лежать у DATA_DIR.
"""
import argparse
import sys
from pathlib import Path

from app.backups.archive import restore_archive
from app.core.database import Database


def main() -> None:
    parser = argparse.ArgumentParser(description="Відновлює повну копію в порожню базу")
    parser.add_argument("archive", type=Path)
    path = parser.parse_args().archive
    if not path.is_file():
        sys.exit(f"Файл не знайдено: {path}")
    db = Database()
    try:
        rows = restore_archive(db, path)
    except ValueError as exc:
        sys.exit(str(exc))
    finally:
        db.close()
    print(f"Відновлено заявок: {rows['requests']}, працівників: {rows['users']}.")


if __name__ == "__main__":
    main()
