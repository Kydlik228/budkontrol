from __future__ import annotations

from backend import operations
from backend import settings
from backend.settings import log
from telegram_bot.client import (
    TelegramError,
    silent_delivery,
)
import json
import time


class NotificationDelivery:
    def sync_contacts(self):
        while not self.stop_event.is_set():
            for key in settings.OFFICE_ADMINS:
                uid = self.primary_tester if key == "primary" else key
                if not uid.isdigit():
                    continue
                try:
                    profile = self.tg.call("getChat", {"chat_id":int(uid)}, timeout=5)
                    if profile.get('id') != int(uid) or profile.get('type') != 'private':
                        continue
                    name = profile.get("username") or ""
                    with self.db.lock:
                        operations.put(self.db, "contact:"+uid, dict(username=name, updated=time.time()))
                except Exception:
                    log.warning("Не вдалося оновити контакт адміністратора")
            self.stop_event.wait(3600)

    def notifications(self):
        while not self.stop_event.wait(3):
            try:
                with self.db.lock:
                    rows = self.db.conn.execute("SELECT key,value FROM meta WHERE key LIKE 'notice:%' ORDER BY key LIMIT 25").fetchall()
                for key, value in [(row[0], row[1]) for row in rows]:
                    n = json.loads(value)
                    tid = n["uid"]
                    u = self.db.get_user(tid)
                    if u and ((u["active"] and u["role"] == n["role"]) or n["role"] == "blocked" and not u["active"]):
                        req = self.db.get_request(n["id"]) if n.get("own") else None
                        if not n.get("own") or (req and req["person_tg_id"] == tid):
                            try:
                                self.tg.call("sendMessage", {"chat_id":tid, "text":n["text"], "disable_notification":silent_delivery(), "reply_markup":self.buttons(tid)}, timeout=10)
                            except TelegramError as e:
                                if e.code not in (400, 403):
                                    raise
                    with self.db.lock:
                        self.db.conn.execute('DELETE FROM meta WHERE key=?', (key,))
            except Exception:
                log.warning("Повторна спроба доставки сповіщень")
                self.stop_event.wait(10)
