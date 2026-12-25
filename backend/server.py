from __future__ import annotations

from backend import operations
from backend import settings
from backend.database import Database
from backend.domain import engineer_for_role
from backend.presence import edit_presence
from backend.security import (
    safe_static_path,
    verify_telegram_init_data,
)
from backend.serializers import (
    _public_user,
    serialize_request,
    to_kop,
)
from backend.settings import (
    ADMIN_IDS,
    BASE_DIR,
    DB_PATH,
    ROLE_LABELS,
    is_office_admin,
    resolve_tester,
    temporary_admin,
    web_digest,
)
from backend.staff import change_staff
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
import json
import mimetypes
import os
import time
import urllib.error
import urllib.parse
import urllib.request


BOT_TOKEN = os.getenv("BOT_TOKEN", settings.BOT_TOKEN).strip()

HOST = os.getenv("WEB_HOST", "0.0.0.0")
PORT = int(os.getenv("WEB_PORT", "8080"))
SITE_DIR = Path(os.getenv("SITE_DIR", str(BASE_DIR / "frontend")))
if not SITE_DIR.exists() and SITE_DIR.name == "site":
    SITE_DIR = BASE_DIR / "frontend"
if not SITE_DIR.is_absolute():
    SITE_DIR = (BASE_DIR / SITE_DIR).resolve()
SITE_API_KEY = os.getenv("SITE_API_KEY", "").strip()
DEV_MODE = False
SEED_DEMO_IF_EMPTY = os.getenv("SEED_DEMO_IF_EMPTY", "0").strip() == "1"
INIT_DATA_MAX_AGE = int(os.getenv("INIT_DATA_MAX_AGE", "86400"))

ADMIN_ROLES = {"administrator", "manager", "pto", "accountant"}
BLOCKED_ROLES = {"pending", "blocked"}

DB: Database | None = None


TEST_ID = os.getenv("BK_TEST_TG_ID", "").strip()
TEST_ROLES = {"foreman", "manager", "pto", "accountant", "engineerS", "engineerO"}



def staff_list(db, viewer=None):
    result = []
    for row in db.list_users(only_active=False):
        tid = row["tg_id"]
        admin = is_office_admin(tid, TEST_ID)
        result.append(dict(id=tid, name=row["full_name"], role=row["role"], engineer=row["engineer"],
                           requested=row["requested_role"], admin=admin, locked=temporary_admin(tid) or (tid != viewer and (admin or tid in ADMIN_IDS))))
    seen = {str(person["id"]) for person in result}
    for key, name in settings.OFFICE_ADMINS.items():
        uid = TEST_ID if key == "primary" else key
        if uid.isdigit() and uid not in seen:
            result.append(dict(id=int(uid), name=name, role="", engineer="", requested="", admin=True, locked=int(uid) != viewer))
    return result


def office_db(user):
    if user.get("tester"):
        return get_database().training_db()
    return get_database()


def test_identity(user, requested):
    role = requested if requested in TEST_ROLES else "foreman"
    get_database().training_db()
    return dict(user, tester=True, role=role, engineer=engineer_for_role(role) or "Саша")


def get_database() -> Database:
    global DB
    if DB is None:
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        DB = Database(DB_PATH)
        if DEV_MODE:
            _ensure_dev_users(DB)
    return DB


def _ensure_dev_users(database: Database) -> None:
    """Створює тестових користувачів лише при DEV_MODE=1, якщо їх ще немає."""
    if database.get_user(1001) is None:
        database.upsert_user(
            tg_id=1001, username="dev_foreman", full_name="Іваненко О. (DEV Прораб)",
            role="foreman", engineer="Саша",
        )
    if database.get_user(1002) is None:
        database.upsert_user(
            tg_id=1002, username="dev_pto", full_name="Петренко М. (DEV ПТО)",
            role="pto", engineer="",
        )
    if database.get_user(1003) is None:
        database.upsert_user(
            tg_id=1003, username="dev_manager", full_name="Керівник (DEV)",
            role="manager", engineer="",
        )


class BudKontrolHandler(BaseHTTPRequestHandler):
    server_version = "BudKontrolAPI/2.0"

    def log_message(self, fmt: str, *args: Any) -> None:
        print(f"[WEB] {self.address_string()} - {fmt % args}", flush=True)

    def send_json(self, code: int, payload: dict[str, Any]) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def send_file(self, path: Path) -> None:
        mime, _ = mimetypes.guess_type(str(path))
        content = path.read_bytes()
        ctype = mime or "application/octet-stream"
        if ctype.startswith(("text/", "application/javascript", "application/json")):
            ctype += "; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        if SITE_DIR in path.parents:
            self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' blob:; media-src 'self' blob:; script-src 'self' https://telegram.org/js/telegram-web-app.js; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'self'; object-src 'none'")
        self.end_headers()
        self.wfile.write(content)

    def is_loopback(self) -> bool:
        return self.client_address[0] in ("127.0.0.1", "::1")

    def authenticate(self) -> tuple[dict[str, Any] | None, int]:
        database = get_database()

        token = self.headers.get("X-Web-Session")
        if token:
            u = database.web_user(token)
            admin = bool(u and is_office_admin(u["tg_id"], TEST_ID))
            if u and (admin or str(u["tg_id"]) == TEST_ID or str(u["tg_id"]) in settings.TRAINING_ACCOUNTS):
                requested = self.headers.get("X-Test-Role")
                u = dict(u, can_test=True, office_admin=admin, work_role=u.get("role"))
                if admin and not requested and temporary_admin(u["tg_id"]):
                    requested = "administrator"
                if admin and not requested:
                    with database.lock:
                        if operations.get(database, 'admin_home:' + str(u['tg_id']), False):
                            requested = 'administrator'
                if not requested and u.get("training_only"):
                    requested = "foreman"
                if requested == "administrator" and admin:
                    u = dict(u, role="administrator", role_label="Адміністратор", engineer="")
                elif requested == "officePto" and admin:
                    u = dict(u, role="pto", role_label="ПТО", engineer="")
                elif requested in TEST_ROLES:
                    u = test_identity(u, requested)
                elif requested:
                    return None, 403
            elif self.headers.get("X-Test-Role"):
                return None, 403
            return (dict(u, source="browser"), 200) if u else (None, 401)
        init_data = self.headers.get("X-Telegram-Init-Data", "")
        if init_data:
            tg_user = verify_telegram_init_data(init_data, BOT_TOKEN, INIT_DATA_MAX_AGE)
            if not tg_user:
                return None, 401
            tg_id = int(tg_user["id"])
            row = database.get_user(tg_id)
            if not row or not row.get("active", 1) or row["role"] in BLOCKED_ROLES:
                return None, 403
            return {
                "tg_id": tg_id,
                "full_name": row["full_name"],
                "role": row["role"],
                "role_label": ROLE_LABELS.get(row["role"], row["role"]),
                "engineer": row.get("engineer", ""),
                "source": "telegram",
            }, 200

        if DEV_MODE and self.is_loopback():
            dev_id = self.headers.get("X-Dev-User-Id", "")
            if dev_id.isdigit():
                tg_id = int(dev_id)
                row = database.get_user(tg_id)
                if not row or not row.get("active", 1) or row["role"] in BLOCKED_ROLES:
                    return None, 403
                return {
                    "tg_id": tg_id,
                    "full_name": row["full_name"],
                    "role": row["role"],
                    "role_label": ROLE_LABELS.get(row["role"], row["role"]),
                    "engineer": row.get("engineer", ""),
                    "source": "dev",
                }, 200

        return None, 401

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

        if path == "/api/health":
            db = get_database()
            try:
                with db.lock:
                    db.conn.execute("SELECT 1 FROM requests LIMIT 1").fetchone()
                self.send_json(200, {"ok":True, "database":getattr(db.conn, "engine", "sqlite")})
            except Exception:
                self.send_json(503, {"ok":False})
            return

        if path == "/api/file":
            u, status = self.authenticate()
            if not u or u['source'] != 'browser':
                return self.send_json(403, {'error': 'Немає доступу'})
            try: found = operations.document(office_db(u), u, int(qs["id"][0]), qs["key"][0])
            except (OSError, ValueError, KeyError): found = None
            if not found:
                return self.send_json(404, {'error': 'Файл недоступний'})
            data, mime = found
            self.send_response(200)
            self.send_header("Content-Type", mime or "application/octet-stream")
            self.send_header("Content-Disposition", "inline" if mime else "attachment")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "private, no-store")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        if path == "/api/office":
            u, status = self.authenticate()
            if not u or u["source"] != "browser":
                self.send_json(403 if status == 403 else 401, {"error":"Введіть новий код із бота."})
                return
            db = office_db(u)
            with db.lock:
                db.conn.execute("BEGIN")
                try:
                    result = db.build_snapshot(u)
                    if u["role"] in ("administrator", "pto"):
                        result["members"] = [dict(name=x["full_name"], engineer=x["engineer"], role="foreman", active=True) for x in db.list_users("foreman")]
                    if u["role"] == "administrator" and u.get("office_admin"):
                        result["staff"] = staff_list(db, u["tg_id"])
                finally: db.conn.rollback()
            contacts = []
            live_db = get_database()
            with live_db.lock:
                for key, name in settings.OFFICE_ADMINS.items():
                    uid = TEST_ID if key == "primary" else key
                    if not uid.isdigit():
                        continue
                    account = live_db.get_user(int(uid))
                    if account and (not account['active'] or account['role'] == 'blocked'):
                        continue
                    info = operations.get(live_db, "contact:"+uid, {})
                    handle = info.get("username", "") if info.get("updated", 0)>time.time()-7200 else ""
                    contacts.append(dict(id=uid, name=name, username=handle))
            self.send_json(200, dict(result, user=_public_user(u), contacts=contacts))
            return
        if path == "/api/me":
            user, status = self.authenticate()
            if not user:
                self.send_json(status, {"error": "Немає доступу" if status == 403 else "Unauthorized"})
                return
            self.send_json(200, {"user": _public_user(user)})
            return

        if path == "/api/projects":
            user, status = self.authenticate()
            if not user:
                self.send_json(status, {"error": "Немає доступу" if status == 403 else "Unauthorized"})
                return
            self.send_json(200, {"items": [x for x in office_db(user).list_projects() if operations.allowed(office_db(user), x["name"], user)]})
            return

        if path == "/api/requests":
            user, status = self.authenticate()
            if not user:
                self.send_json(status, {"error": "Немає доступу" if status == 403 else "Unauthorized"})
                return
            status_filter = (qs.get("status", [""])[0] or "").strip().lower()
            search = (qs.get("q", [""])[0] or "").strip().lower()

            db_user = None if user["source"] == "site" else user
            raw_items = office_db(user).list_requests(user=None if user.get("tester") else db_user)
            items = [serialize_request(r) for r in raw_items]

            if status_filter and status_filter != "all":
                items = [r for r in items if r["status"].lower() == status_filter]
            if search:
                items = [
                    r for r in items
                    if search in " ".join(
                        str(r.get(k, "") or "")
                        for k in ("number", "object_name", "executor", "items", "foreman", "engineer", "pto_comment")
                    ).lower()
                ]
            self.send_json(200, {"user": _public_user(user), "items": items})
            return

        if path == "/api/backup/snapshot":
            user, status = self.authenticate()
            if not user:
                self.send_json(status, {"error": "Немає доступу" if status == 403 else "Unauthorized"})
                return
            if user["role"] not in ADMIN_ROLES:
                self.send_json(403, {"error": "Потрібна роль Керівник / ПТО / Бухгалтерія"})
                return
            snap = office_db(user).build_snapshot()
            raw = json.dumps(snap, ensure_ascii=False, indent=2).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Disposition", 'attachment; filename="budkontrol-backup.json"')
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)
            return

        if path == "/webapp" or path.startswith("/webapp/"):
            path = path[len("/webapp"):] or "/"
        target = safe_static_path(SITE_DIR, path)
        if target:
            self.send_file(target)
            return
        self.send_json(404, {"error": "Not found"})

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/api/editors":
            u, _ = self.authenticate()
            if not u or u['source'] != 'browser':
                return self.send_json(403, {'error': 'Немає доступу'})
            try:
                size = int(self.headers.get("Content-Length", 0))
                if not 0 < size <= 2048:
                    raise ValueError()
                data = json.loads(self.rfile.read(size))
                if not isinstance(data, dict):
                    raise ValueError()
                names = edit_presence(office_db(u), u, data)
            except (TypeError, ValueError):return self.send_json(403, {"error":"Запис недоступний"})
            return self.send_json(200, {"names":names})
        if parsed.path in ("/api/operation", "/api/project"):
            u, status = self.authenticate()
            if not u or u['source'] != 'browser':
                return self.send_json(403, {'error': 'Немає доступу'})
            try:
                n = int(self.headers.get("Content-Length", 0))
                if not 0 < n <= 41000000:
                    raise ValueError('Завеликий запит')
                p = json.loads(self.rfile.read(n))
                if not isinstance(p, dict):
                    raise ValueError('Перевірте дані')
                return self.send_json(200, operations.transact(office_db(u), u, p, parsed.path == "/api/project"))
            except operations.Rejected as e:return self.send_json(e.status, {"error":str(e)})
            except (ValueError, KeyError, AttributeError, TypeError, OverflowError) as e:
                return self.send_json(400, {"error":str(e)[:180]})
        if parsed.path in ("/api/login", "/api/action", "/api/logout", "/api/mini"):
            try:
                n = int(self.headers.get("Content-Length", 0))
                if not 0 < n < 65536:
                    raise ValueError('Невірний розмір')
                b = json.loads(self.rfile.read(n))
                if not isinstance(b, dict):
                    raise ValueError('Невірні дані')
                db = get_database()
                if parsed.path == "/api/mini":
                    data = b.get("initData")
                    profile = verify_telegram_init_data(data, BOT_TOKEN, 300) if isinstance(data, str) else None
                    if not isinstance(profile, dict) or type(profile.get("id")) is not int:
                        return self.send_json(401, {"error":"Відкрийте застосунок знову через меню Telegram."})
                    uid = profile["id"]
                    if not db.login_profile(uid):
                        return self.send_json(403, {"error":"Запросіть доступ через /start у боті."})
                    return self.send_json(200, {"token":db.web_token(uid, "session")})
                if parsed.path == "/api/login":
                    u = db.web_user(str(b.get("code", "")), True)
                    if not u:
                        return self.send_json(401, {'error': 'Код недійсний або вже використаний.'})
                    return self.send_json(200, {"token":db.web_token(u["tg_id"], "session")})
                u, _ = self.authenticate()
                if not u or u['source'] != 'browser':
                    return self.send_json(401, {'error': 'Потрібно увійти.'})
                if parsed.path == "/api/logout":
                    with db.lock:
                        db.conn.execute('DELETE FROM web_access WHERE digest=?', (web_digest(self.headers['X-Web-Session']),))
                else:
                    db = office_db(u)
                    a = b["action"]
                    role = u["role"]
                    i = int(b.get("id", 0))
                    note = str(b.get("note", ""))
                    if a == "staff" and role == "administrator" and u.get("office_admin"): change_staff(db, u, b, TEST_ID)
                    elif a == "project" and role in ("manager", "pto", "engineerS", "engineerO"): operations.transact(db, u, dict(b, engineer=b.get("engineer", "Обидва")), True)
                    elif a == "approve" and role == "pto": db.approve_request(i, u, to_kop(b["amount"]), note)
                    elif a == "return" and role == "pto": db.return_request(i, u, note)
                    elif a in ("acceptReport", "rejectReport") and role == "pto": db.review_report(i, b["pid"], u, a == "acceptReport", note)
                    elif a == "pay" and role == "accountant": db.add_payment(i, u, to_kop(b["amount"]), b.get("method", ""), note, b.get("date"))
                    elif a == "report" and role == "foreman" and any(r["id"] == i for r in db.list_requests(u)): db.create_report(i, u, to_kop(b["amount"]), note, [])
                    else: return self.send_json(403, {"error":"Дія недоступна"})
                return self.send_json(200, {"ok":True})
            except (ValueError, TypeError, KeyError, InvalidOperation) as e:
                return self.send_json(400, {"error":str(e)})
        if parsed.path != "/api/requests":
            self.send_json(404, {"error": "Not found"})
            return
        user, status = self.authenticate()
        if not user:
            self.send_json(status, {"error": "Немає доступу" if status == 403 else "Unauthorized"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length > 5 * 1024 * 1024:
                self.send_json(413, {"error": "Payload too large"})
                return
            body = json.loads(self.rfile.read(length).decode("utf-8"))
        except (ValueError, json.JSONDecodeError):
            self.send_json(400, {"error": "Invalid JSON"})
            return

        object_name = str(body.get("object_name") or body.get("project") or "").strip()
        executor = str(body.get("executor") or "").strip()
        description = str(body.get("description") or "").strip()
        due_date = str(body.get("due_date") or "").strip() or None

        work_items: list[dict[str, Any]] = []
        raw_items = body.get("work_items")
        try:
            if isinstance(raw_items, list) and raw_items:
                for w in raw_items:
                    title = str(w.get("title") or "").strip()
                    unit = str(w.get("unit") or "послуга").strip()
                    qty = float(w.get("quantity") or 1)
                    if not 0 < qty <= 10**8 or not title:
                        raise ValueError("Кожна позиція має містити назву та додатну кількість.")
                    price_kop = to_kop(w.get("price", 0))
                    work_items.append({"title": title, "unit": unit, "quantity": qty, "price_kop": price_kop})
            else:
                items_text = str(body.get("items") or body.get("title") or "").strip()
                amount_kop = to_kop(body.get("amount", 0))
                if not items_text or amount_kop <= 0:
                    raise ValueError("Потрібні поля object_name, items та додатна amount.")
                work_items.append({"title": items_text, "unit": "послуга", "quantity": 1.0, "price_kop": amount_kop})
        except ValueError as exc:
            self.send_json(400, {"error": str(exc)})
            return

        if not object_name:
            self.send_json(400, {"error": "Потрібне поле object_name (назва об’єкта)."})
            return

        if user["source"] == "browser" and user["role"] != "foreman":
            return self.send_json(403, {"error":"Потрібен кабінет прораба"})
        if body.get("edit_id"):
            i = int(body["edit_id"])
            if user["role"] != "foreman" or not any(r["id"] == i and r["project"] == object_name and r["due_date"] == due_date for r in office_db(user).list_requests(user)):
                return self.send_json(403, {"error":"Неможливо змінити об’єкт або дату під час виправлення."})
            try: office_db(user).resubmit_request(i, user, executor, work_items, description)
            except ValueError as e: return self.send_json(400, {"error":str(e)})
            return self.send_json(200, {"id":i})
        actor = dict(user)
        if user["source"] == "site":
            actor["full_name"] = str(body.get("foreman") or "Веб-сайт").strip()
            actor["engineer"] = str(body.get("engineer") or "").strip()
            actor["tg_id"] = None

        try:
            created = office_db(user).create_request(
                user=actor,
                project=object_name,
                executor=executor,
                work_items=work_items,
                description=description,
                due_date=due_date,
            )
        except ValueError as exc:
            self.send_json(400, {"error": str(exc)})
            return

        self.send_json(201, {
            "ok": True,
            "id": int(created["id"]),
            "number": f"№{created['id']}",
            "item": serialize_request(created),
        })


def main() -> None:
    global TEST_ID
    TEST_ID = resolve_tester(get_database())
    if TEST_ID or settings.TRAINING_ACCOUNTS:
        get_database().training_db()
    admins = [p for p in staff_list(get_database()) if p["admin"]]
    if settings.TEMP_ADMIN_ID.isdigit():
        uid = int(settings.TEMP_ADMIN_ID)
        print("Temporary admin active:", bool(temporary_admin(uid) and get_database().login_profile(uid)), flush=True)
    print("Office admin profiles:", len(admins), "blocked:", sum(p["role"] == "blocked" for p in admins), flush=True)
    print("Additional training profiles:", len(settings.TRAINING_ACCOUNTS), flush=True)
    server = ThreadingHTTPServer((HOST, PORT), BudKontrolHandler)
    print(f"[WEB] BudKontrol API v2 listening on http://{HOST}:{PORT}", flush=True)
    print(f"[WEB] Site (v9): /  |  Mini App: /webapp  |  API: /api/requests  |  Snapshot: /api/backup/snapshot", flush=True)
    print("Storage web:", getattr(get_database().conn, "engine", "sqlite"), flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[WEB] Stopping...", flush=True)
        server.server_close()


if __name__ == "__main__":
    main()
