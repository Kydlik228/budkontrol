"""Міграції, розділення робочих і навчальних даних, повна копія та її відновлення."""
import json
import os
import subprocess
import sys
import unittest
import zipfile
from pathlib import Path

import psycopg

from tests.environment import create_database, prepare

FOLDER = Path(prepare())

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402

from app.backups.archive import restore_archive, write_archive  # noqa: E402
from app.common.dates import today_kyiv  # noqa: E402
from app.core.config import BACKEND_DIR, settings  # noqa: E402
from app.core.database import Database  # noqa: E402
from app.core.db import SCHEMA, TRAINING_SCHEMA  # noqa: E402
from app.core.factories import build_services  # noqa: E402

COLUMNS = """SELECT table_name, column_name, data_type, is_nullable, replace(column_default, table_schema || '.', '')
             FROM information_schema.columns WHERE table_schema=%s ORDER BY 1, 2"""
CONSTRAINTS = """SELECT conrelid::regclass::text, conname, replace(pg_get_constraintdef(oid), %s || '.', '')
                 FROM pg_constraint WHERE connamespace=%s::regnamespace ORDER BY 2"""
INDEXES = "SELECT indexname, replace(indexdef, schemaname || '.', '') FROM pg_indexes WHERE schemaname=%s ORDER BY 1"


def fill(db):
    """Заявка, яка пройшла шлях від подання до звіту."""
    services = build_services(db)
    foreman = services.user_repo.upsert(1, "", "Іван Виконроб", "foreman", "Саша")
    pto, accountant = dict(foreman, role="pto"), dict(foreman, role="accountant")
    services.projects.add("ЖК", "ВТВ")
    services.credentials.create(1, "foreman", "synthetic-Passw0rd")
    request = services.operations.execute(foreman, dict(
        action="new", clientId="a", project="ЖК", executor="Бригада\t1\\", due=today_kyiv(),
        workItems=[dict(title="Стіни\nта «стеля»", unit="м²", quantity=2.5, price=100)],
    ))["id"]
    services.requests.approve(request, pto, 25000)
    services.payments.add(request, accountant, 10000, "Готівка")
    services.reports.create(request, foreman, 5000, "")
    return services, request


def dump(db):
    names = [row[0] for row in db.conn.execute(
        "SELECT tablename FROM pg_tables WHERE schemaname=%s ORDER BY 1", (db.conn.schema,))]
    return {name: sorted(map(repr, (tuple(row.values()) for row in db.conn.execute(f'SELECT * FROM "{name}"'))))
            for name in names}


class DatabaseTests(unittest.TestCase):
    def test_models_match_migrations(self):
        command.check(Config(BACKEND_DIR / "alembic.ini"))

    def test_schemas_are_identical(self):
        with psycopg.connect(settings.DATABASE_URL) as connection:
            for query, params in ((COLUMNS, 1), (CONSTRAINTS, 2), (INDEXES, 1)):
                live, training = (
                    [tuple(str(value).replace(schema + ".", "") for value in row)
                     for row in connection.execute(query, (schema,) * params)]
                    for schema in (SCHEMA, TRAINING_SCHEMA)
                )
                self.assertTrue(live)
                self.assertEqual(live, training)

    def test_training_backup_and_restore(self):
        live, training = Database(), Database(TRAINING_SCHEMA)
        self.addCleanup(live.close)
        self.addCleanup(training.close)

        before = dump(live)
        _, training_request = fill(training)
        self.assertEqual(dump(live), before, "навчальна заявка потрапила до робочих даних")
        _, request = fill(live)
        self.assertEqual(request, training_request, "номери заявок мають бути незалежними")

        archive = FOLDER / "copy.zip"
        write_archive(live, archive)
        expected = dump(live)
        with self.assertRaisesRegex(ValueError, "не порожня"):
            restore_archive(live, archive)
        self.assertEqual(dump(live), expected)

        # Відновлення так, як його виконуватиме людина: в іншу, порожню базу.
        url = create_database()
        env = {**os.environ, "DATABASE_URL": url}
        for args in (["alembic", "upgrade", "head"], ["app.scripts.restore_backup", str(archive)]):
            result = subprocess.run([sys.executable, "-m", *args], cwd=BACKEND_DIR, env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
        original, settings.DATABASE_URL = settings.DATABASE_URL, url
        try:
            restored = Database()
        finally:
            settings.DATABASE_URL = original
        self.addCleanup(restored.close)
        self.assertEqual(dump(restored), expected)

        # Нові записи після відновлення не конфліктують зі старими.
        services = build_services(restored)
        services.projects.add("Новий", "ВТВ")
        services.payments.add(request, dict(services.user_repo.get(1), role="accountant"), 100, "Готівка")
        self.assertEqual(services.requests.get(request)["paid_kop"], 10100)

    def test_damaged_archive_changes_nothing(self):
        url = create_database()
        original, settings.DATABASE_URL = settings.DATABASE_URL, url
        try:
            command.upgrade(Config(BACKEND_DIR / "alembic.ini"), "head")
            db = Database()
        finally:
            settings.DATABASE_URL = original
        self.addCleanup(db.close)
        good, bad = FOLDER / "good.zip", FOLDER / "bad.zip"
        write_archive(db, good)
        before = dump(db)
        for change in ({"schema_version": "0001"}, {"rows": "wrong"}):
            with zipfile.ZipFile(good) as source, zipfile.ZipFile(bad, "w") as target:
                for name in source.namelist():
                    data = source.read(name)
                    if name == "manifest.json":
                        manifest = json.loads(data)
                        if "rows" in change:
                            manifest["rows"]["users"] = 7
                        else:
                            manifest.update(change)
                        data = json.dumps(manifest)
                    target.writestr(name, data)
            with self.assertRaises(ValueError):
                restore_archive(db, bad)
            self.assertEqual(dump(db), before)

    def test_unprepared_database_is_explained(self):
        original, settings.DATABASE_URL = settings.DATABASE_URL, create_database()
        try:
            with self.assertRaisesRegex(RuntimeError, "alembic upgrade head"):
                Database()
        finally:
            settings.DATABASE_URL = original


if __name__ == "__main__":
    unittest.main()
