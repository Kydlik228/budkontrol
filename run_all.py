import os
import signal
import subprocess
import sys
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


load_dotenv(BASE_DIR / ".env")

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

env = os.environ.copy()
if env.get("DATABASE_URL") or env.get("BK_STORAGE")=="postgres":
    from backend.storage import prepare
    from backend.settings import DB_PATH
    prepare(DB_PATH)

procs.append(subprocess.Popen([sys.executable, "-m", "backend.server"], cwd=str(BASE_DIR), env=env))

token = env.get("BOT_TOKEN", "").strip()
if token and "ВСТАВТЕ_" not in token:
    procs.append(subprocess.Popen([sys.executable, "-m", "telegram_bot.main"], cwd=str(BASE_DIR), env=env))
else:
    print("[RUNNER] BOT_TOKEN не задано в .env — запущено лише backend.server (сайт + Mini App).", flush=True)

while True:
    for p in procs:
        code = p.poll()
        if code is not None:
            print(f"[RUNNER] Child process exited with code {code}; stopping.", flush=True)
            shutdown()
    time.sleep(0.5)
