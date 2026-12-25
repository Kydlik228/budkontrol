from __future__ import annotations

from app.core.config import settings
from app.core.logging import log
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
                    with self.services.db.lock:
                        self.services.meta.put("contact:"+uid, dict(username=name, updated=time.time()))
                except Exception:
                    log.warning("Не вдалося оновити контакт адміністратора")
            self.stop_event.wait(3600)

    def owns_request(self, tid, rid):
        # Deleted requests are hidden by get_request, but still have an owner.
        with self.services.db.lock:
            row = self.services.db.conn.execute(
                "SELECT person_tg_id FROM requests WHERE id=?", (rid,)
            ).fetchone()
            return bool(row and row[0] == tid)

    def notifications(self):
        while not self.stop_event.wait(3):
            try:
                with self.services.db.lock:
                    rows = self.services.db.conn.execute("SELECT key,value FROM meta WHERE key LIKE 'notice:%' ORDER BY key LIMIT 25").fetchall()
                for key, value in [(row[0], row[1]) for row in rows]:
                    n = json.loads(value)
                    tid = n["uid"]
                    u = self.services.user_repo.get(tid)
                    if u and ((u["active"] and u["role"] == n["role"]) or n["role"] == "blocked" and not u["active"]):
                        if not n.get("own") or self.owns_request(tid, n["id"]):
                            try:
                                self.tg.call("sendMessage", {"chat_id":tid, "text":n["text"], "disable_notification":silent_delivery(), "reply_markup":self.buttons(tid)}, timeout=10)
                            except TelegramError as e:
                                if e.code not in (400, 403):
                                    raise
                    with self.services.db.lock:
                        self.services.db.conn.execute('DELETE FROM meta WHERE key=?', (key,))
            except Exception:
                log.warning("Повторна спроба доставки сповіщень")
                self.stop_event.wait(10)
