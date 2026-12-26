"""Межі між частинами проєкту."""
import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class LayoutTests(unittest.TestCase):
    def test_backend_does_not_import_telegram_bot(self):
        for path in (ROOT / "backend" / "app").rglob("*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.Import):
                    names = [name.name for name in node.names]
                elif isinstance(node, ast.ImportFrom):
                    names = [node.module or ""]
                else:
                    continue
                for name in names:
                    self.assertNotIn(name.split(".")[0], {"bot", "telegram_bot"}, path)

    def test_backend_is_imported_as_app(self):
        """from backend.app... створило б другу копію налаштувань."""
        for folder in ("backend/app", "telegram_bot", "tests"):
            for path in (ROOT / folder).rglob("*.py"):
                for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                    if isinstance(node, ast.ImportFrom):
                        self.assertNotEqual((node.module or "").split(".")[0], "backend", path)


if __name__ == "__main__":
    unittest.main()
