"""Verify component boundaries and the files published by the server."""
import ast
import re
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

    def test_frontend_dependencies(self):
        directory = ROOT / "frontend"
        html = (directory / "index.html").read_text(encoding="utf-8")
        self.assertIn('type="module" src="app.js"', html)
        paths = re.findall(r'(?:src|href)="([^"]+)"', html)
        pending = [directory / path.lstrip("/") for path in paths if path != "/"]
        seen = set()
        while pending:
            path = pending.pop().resolve()
            self.assertTrue(path.is_relative_to(directory) and path.is_file(), path)
            if path in seen:
                continue
            seen.add(path)
            if path.suffix == ".js":
                imports = re.findall(r"from ['\"]([.][^'\"]+)['\"]", path.read_text(encoding="utf-8"))
                pending.extend(path.parent / name for name in imports)
        self.assertEqual(set(directory.glob("*.js")), {p for p in seen if p.suffix == ".js"})


if __name__ == "__main__":
    unittest.main()
