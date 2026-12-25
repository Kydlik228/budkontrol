from __future__ import annotations

from backend import settings
from backend.domain import (
    esc,
    now_utc_iso,
)
from backend.settings import (
    ADMIN_IDS,
    ROLE_LABELS,
    is_office_admin,
    temporary_admin,
)
from backend.staff import (
    change_staff,
    staff_name,
)
from telegram_bot.client import ikb
import re
import secrets
import time


class CommandHandlers:
    def staff(self, tid, page=0):
        users = self.db.list_users(only_active=False)
        seen = {x["tg_id"] for x in users}
        for key, name in settings.OFFICE_ADMINS.items():
            raw = self.primary_tester if key == "primary" else key
            if raw.isdigit() and int(raw) not in seen:
                users.append(dict(tg_id=int(raw), full_name=name, role="administrator"))
        page = min(page, max(0, (len(users)-1)//8))
        rows = []
        for x in users[page*8:page*8+8]:
            name = x["full_name"][:28]
            role = "Адміністратор" if is_office_admin(x["tg_id"], self.primary_tester) else ROLE_LABELS.get(x["role"], x["role"])
            rows.append([(f"{name} · {role}", f"person:{x['tg_id']}")])
        nav = []
        if page:
            nav.append(('←', f'staff:{page - 1}'))
        if (page + 1) * 8 < len(users):
            nav.append(('→', f'staff:{page + 1}'))
        self.send(tid, "<b>Працівники та ролі</b>\nОберіть профіль або введіть /user level ID.", ikb(rows+[nav, [("＋ Додати за ID", "add"), ("Головна", "profile")]]))

    def person(self, tid, target, choice=None):
        if not self.admin(tid) or not 0 < target < 2 ** 53:
            raise ValueError('Недоступно')
        if target == tid and temporary_admin(tid):
            raise ValueError('Тимчасовий доступ не дозволяє змінювати власну роль.')
        if target != tid and (target in ADMIN_IDS or is_office_admin(target, self.primary_tester)):
            raise ValueError("Захищений профіль адміністратора.")
        u = self.db.get_user(target)
        if not u and target == tid:
            u = dict(full_name=settings.OFFICE_ADMINS.get(str(tid)) or settings.OFFICE_ADMINS["primary"], role="", engineer="")
        if not u:
            raise ValueError('Профіль не знайдено. Введіть /user add ID Прізвище Ім’я.')
        label = f"<b>{esc(u['full_name'])}</b> · <code>{target}</code>\n{ROLE_LABELS.get(u['role'], '')} {esc(u['engineer'])}"
        options = {"manager":"Керуючий (ГІП)", "engineerS":"ГІП · Саша", "engineerO":"ГІП · Олег", "pto":"ПТО", "accountant":"Бухгалтер", "foreman":"Прораб", "blocked":"Видалити доступ"}
        if target == tid:
            options.pop("blocked")
            label += "\nВласна робоча роль · /admin res — повернутися до адміністратора"
        if not choice:
            buttons = [(name, f"role:{target}:{key}") for key, name in options.items()]
            buttons.append(("✏️ Змінити ПІБ", f"role:{target}:rename"))
            return self.send(tid, label+"\nОберіть нову роль.", ikb([buttons[i:i+2] for i in range(0, len(buttons), 2)]+[[("До списку", "staff:0")]]))
        if choice == "rename":
            self.db.set_state(tid, "staff", "rename", dict(id=target, newRole="keep", oldRole=u["role"],
                oldEngineer=u["engineer"], oldName=u["full_name"], expires=time.time()+300))
            return self.send(tid, label+"\nНадішліть новий ПІБ. Роль залишиться без змін. /cancel — скасувати.")
        if choice == "foreman":
            return self.send(tid, label+"\nПрораб · Оберіть головного інженера.", ikb([
                [("Саша", f"role:{target}:teamS"), ("Олег", f"role:{target}:teamO")],
                [("До ролей", f"person:{target}")]]))
        engineer = {"teamS":"Саша", "teamO":"Олег"}.get(choice, "")
        if engineer:
            choice = "foreman"
            options[choice] += " · Головний інженер: "+engineer
        if choice not in options:
            raise ValueError('Оберіть роль кнопкою.')
        nonce = secrets.token_hex(8)
        data = dict(id=target, newRole=choice,
                  engineer=engineer, oldRole=u["role"], oldEngineer=u["engineer"],
                  nonce=nonce, expires=time.time()+300)
        self.db.set_state(tid, "staff", "confirm", data)
        note = "Історія збережеться. Усі сеанси працівника завершаться." if choice == "blocked" else "Зміна стосується робочої системи."
        self.send(tid, label+"\n\n"+options[choice]+"?\n"+note, ikb([[("Підтвердити", "confirm:"+nonce), ("Скасувати", "cancel")]]))

    def add_pending(self, target, name):
        if not 0 < target < 2 ** 53 or not name.strip() or len(name) > 100:
            raise ValueError('Перевірте ID та ПІБ.')
        if target in ADMIN_IDS or is_office_admin(target, self.primary_tester):
            raise ValueError('Захищений профіль.')
        with self.db.lock:
            return self.db.conn.execute("INSERT INTO users(tg_id,full_name,role,created_at) VALUES(?,?,'pending',?) ON CONFLICT(tg_id) DO NOTHING", (target, name.strip(), now_utc_iso())).rowcount

    def process_update(self, upd):
        if "callback_query" in upd:self.handle_callback(upd["callback_query"])
        elif "message" in upd:self.handle_message(upd["message"])

    def handle_message(self, msg):
        tg = msg.get("from", {})
        tid = tg.get("id")
        if not tid or msg.get('chat', {}).get('type') != 'private' or msg['chat']['id'] != tid:
            return
        text = (msg.get("text") or "").strip()
        self.ensure_admin_if_listed(tg)
        if text in ("/admin res", "🛡 Відновити адміна"):
            if not self.sync_office_user(tid, restore=True):
                return self.send(tid, "Недостатньо прав.", {"remove_keyboard":True})
            self.send(tid, "Кабінет адміністратора відновлено. Закрийте й відкрийте Mini App знову.")
            return self.menu(tid)
        if text.startswith('/start') or text in ('/app', '/test', '/cancel'):
            return self.menu(tid)
        if self.admin(tid):
            text = {"👥 Працівники та ролі":"/user", "＋ Додати працівника":"/user add", "🔑 Код для браузера":"/site"}.get(text, text)
        if text == '/site':
            return self.issue_code(tid)
        if text == '/id':
            return self.send(tid, f'Telegram ID: <code>{tid}</code>')
        state = self.db.get_state(tid)
        if not self.admin(tid):
            return self.menu(tid)
        try:
            if state and state['flow'] == 'staff' and state['step'] == 'rename' and not text.startswith('/') and text != "👤 Моя роль":
                d = state["data"]
                if time.time()>d["expires"]:
                    self.db.clear_state(tid)
                    raise ValueError("Час вийшов. Відкрийте /user ще раз.")
                d.update(newName=staff_name(text), nonce=secrets.token_hex(8))
                self.db.set_state(tid, "staff", "confirm", d)
                return self.send(tid, f"Змінити ПІБ: {esc(d['oldName'])} → {esc(d['newName'])}?",
                    ikb([[("Підтвердити", "confirm:"+d["nonce"]), ("Скасувати", "cancel")]]))
            if state and state['flow'] == 'staff' and state['step'] == 'add'  and not text.startswith('/'):
                text = "/user add "+text
            if text in ("/admin role", "👤 Моя роль"):
                self.db.clear_state(tid)
                return self.person(tid, tid)
            if text in ('/user', '/user level'):
                return self.staff(tid)
            if text == "/user add":
                self.db.set_state(tid, "staff", "add", {})
                return self.send(tid, "Надішліть Telegram ID і ПІБ через пробіл.")
            m = re.fullmatch(r"/user (add|level|delete) ([1-9][0-9]{0,15})(?: (.+))?", text)
            if not m:
                if text.startswith('/user'):
                    return self.send(tid, '/user add ID ПІБ\n/user level ID\n/user delete ID')
                return self.menu(tid)
            action, raw, name = m.groups()
            target = int(raw)
            if action == "add":
                self.add_pending(target, name or "")
                self.db.clear_state(tid)
            self.person(tid, target, "blocked" if action == "delete" else None)
        except ValueError as e: self.send(tid, esc(str(e)))

    def handle_callback(self, cb):
        tid = cb.get("from", {}).get("id")
        chat = cb.get("message", {}).get("chat", {})
        data = cb.get("data", "")
        if not tid or chat.get('type') != 'private' or chat.get('id') != tid:
            return
        self.answer_cb(cb["id"])
        try:
            if data == 'site':
                return self.issue_code(tid)
            if data == 'profile':
                return self.home(tid)
            if data == "apply":
                if self.db.get_user(tid) or self.db.login_profile(tid):
                    return self.send(tid, 'Профіль уже існує. Зверніться до адміністратора.')
                sender = cb["from"]
                name = " ".join(filter(None, [sender.get("first_name"), sender.get("last_name")]))[:100] or str(tid)
                if self.add_pending(tid, name):
                    admins = {int(x) for x in settings.OFFICE_ADMINS if x.isdigit()}
                    if self.primary_tester and 'primary' in settings.OFFICE_ADMINS:
                        admins.add(int(self.primary_tester))
                    for target in admins:
                        if self.admin(target):
                            self.send(target, f'Запит на доступ · {esc(name)} · {tid}', ikb([[('Розглянути', f'person:{tid}')]]))
                return self.send(tid, "Запит передано адміністраторам.")
            if not self.admin(tid):
                return self.menu(tid)
            if data == "add":
                self.db.set_state(tid, "staff", "add", {})
                return self.send(tid, "Надішліть Telegram ID і ПІБ через пробіл. Потім оберіть роль.\n/cancel — скасувати.")
            if data == "cancel":
                self.db.clear_state(tid)
                return self.staff(tid)
            if re.fullmatch('staff:\\d{1,8}', data):
                return self.staff(tid, int(data.split(':')[1]))
            if re.fullmatch('person:\\d{1,16}', data):
                return self.person(tid, int(data.split(':')[1]))
            if re.fullmatch(r"role:\d{1,16}:[a-zA-Z]+", data):
                _, target, role = data.split(":")
                return self.person(tid, int(target), role)
            if data.startswith("confirm:"):
                state = self.db.get_state(tid)
                if not state or state['flow'] != 'staff' or state['step'] != 'confirm' or state["data"]["nonce"] != data[8:] or time.time()>state["data"]["expires"]:
                    raise ValueError("Підтвердження застаріло. Відкрийте /user ще раз.")
                d = state["data"]
                self.db.clear_state(tid)
                change_staff(self.db, dict(tg_id=tid, role="administrator", office_admin=True), d, self.primary_tester)
                if d["newRole"] == "keep":
                    return self.send(tid, "ПІБ оновлено: "+esc(d["newName"]), ikb([[("Працівники", "staff:0")]]))
                if d["id"] == tid:
                    return self.send(tid, "Ваша робоча роль: "+ROLE_LABELS[d["newRole"]]+". Відкрийте Mini App заново. Повернутися до адміністратора — /admin res.", self.buttons(tid))
                return self.send(tid, f"Доступ оновлено · {ROLE_LABELS[d['newRole']]}", ikb([[("Працівники", "staff:0")]]))
            self.home(tid)
        except ValueError as e: self.send(tid, esc(str(e)))
