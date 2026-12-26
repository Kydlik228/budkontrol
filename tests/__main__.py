"""Усі набори тестів одночасно: poetry -P backend run python -m tests

Кожен набір працює в окремому процесі, бо налаштування читаються один раз під час імпорту.
"""
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
TIMEOUT = 300


def run_suite(name: str) -> tuple[str, bool, float, str]:
    started = time.monotonic()
    try:
        result = subprocess.run(
            [sys.executable, "-m", f"tests.{name}"], cwd=TESTS_DIR.parent, timeout=TIMEOUT,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace",
        )
        passed, output = result.returncode == 0, result.stdout
    except subprocess.TimeoutExpired:
        passed, output = False, f"Не завершився за {TIMEOUT} с"
    return name, passed, time.monotonic() - started, output


def main() -> int:
    suites = sorted(path.stem for path in TESTS_DIR.glob("test_*.py"))
    failed = []
    with ThreadPoolExecutor(max_workers=max(2, min(len(suites), os.cpu_count() or 2))) as pool:
        for future in as_completed([pool.submit(run_suite, name) for name in suites]):
            name, passed, seconds, output = future.result()
            print(f"{'✓' if passed else '✗'} {name} ({seconds:.1f} с)", flush=True)
            if not passed:
                failed.append(name)
                print(output, flush=True)
    print(f"\nПройшло {len(suites) - len(failed)} із {len(suites)}.")
    if failed:
        print("Не пройшли: " + ", ".join(sorted(failed)))
    return bool(failed)


if __name__ == "__main__":
    sys.exit(main())
