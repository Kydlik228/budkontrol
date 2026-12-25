"""Справжній uvicorn у фоновому потоці на вільному порту."""
import threading
import time

import uvicorn

from app.main import app


class LiveServer:
    def __init__(self):
        self.server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=0, log_level="warning"))
        self.thread = threading.Thread(target=self.server.run, daemon=True)
        self.thread.start()
        deadline = time.time() + 15
        while not self.server.started:
            if time.time() > deadline or not self.thread.is_alive():
                raise RuntimeError("Сервер не запустився")
            time.sleep(0.02)
        port = self.server.servers[0].sockets[0].getsockname()[1]
        self.url = f"http://127.0.0.1:{port}"

    def shutdown(self):
        self.server.should_exit = True
        self.thread.join(timeout=10)
