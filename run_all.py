import signal
import subprocess
import sys
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
BACKEND_DIR = BASE_DIR / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import settings  # noqa: E402


procs: list[subprocess.Popen] = []


def shutdown(*_) -> None:
    for p in procs:
        if p.poll() is None:
            p.terminate()
    deadline = time.time() + 5
    for p in procs:
        while p.poll() is None and time.time() < deadline:
            time.sleep(0.1)
        if p.poll() is None:
            p.kill()
    sys.exit(0)


signal.signal(signal.SIGTERM, shutdown)
signal.signal(signal.SIGINT, shutdown)

# Нові міграції застосовуються до запуску сервера й бота.
subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=str(BACKEND_DIR), check=True)

procs.append(subprocess.Popen([sys.executable, "-m", "app.main"], cwd=str(BACKEND_DIR)))

if settings.BOT_TOKEN and "ВСТАВТЕ_" not in settings.BOT_TOKEN:
    procs.append(subprocess.Popen([sys.executable, "-m", "telegram_bot.main"], cwd=str(BASE_DIR)))
else:
    print("[RUNNER] BOT_TOKEN не задано в backend/.env — запущено лише app.main (сайт + Mini App).", flush=True)

while True:
    for p in procs:
        code = p.poll()
        if code is not None:
            print(f"[RUNNER] Child process exited with code {code}; stopping.", flush=True)
            shutdown()
    time.sleep(0.5)
