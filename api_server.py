"""BudKontrol REST API + Web + Telegram Mini App server.

Працює напряму з реальним класом Database із bot.py (жодних сторонніх бібліотек).
Маршрути:
  GET  /api/health            — перевірка стану сервера й БД
  GET  /api/me                — профіль поточного користувача
  GET  /api/projects          — список об'єктів
  GET  /api/requests          — реєстр заявок (?status=..., ?q=...) з RBAC як у боті
  POST /api/requests          — створення заявки (масив work_items або плоскі поля)
  GET  /api/backup/snapshot   — JSON-знімок, сумісний із site/backup.js (для адмін-ролей)
  GET  /webapp                — Telegram Mini App (таблиця/картки заявок)
  GET  /                      — статичний вебсайт BudKontrol_Source_v9 (папка site/)
"""

import threading
import hashlib
import hmac
import json
import mimetypes
import os
import time
import urllib.parse
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import bot as bk_bot
import v23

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

BOT_TOKEN = os.getenv("BOT_TOKEN", bk_bot.BOT_TOKEN).strip()
DB_PATH = bk_bot.DB_PATH
HOST = os.getenv("WEB_HOST", "0.0.0.0")
PORT = int(os.getenv("WEB_PORT", "8080"))
SITE_DIR = Path(os.getenv("SITE_DIR", str(BASE_DIR / "site")))
if not SITE_DIR.is_absolute():
    SITE_DIR = (BASE_DIR / SITE_DIR).resolve()
WEBAPP_DIR = Path(os.getenv("WEBAPP_DIR", str(BASE_DIR / "webapp")))
if not WEBAPP_DIR.is_absolute():
    WEBAPP_DIR = (BASE_DIR / WEBAPP_DIR).resolve()

SITE_API_KEY = os.getenv("SITE_API_KEY", "").strip()
DEV_MODE = False
SEED_DEMO_IF_EMPTY = os.getenv("SEED_DEMO_IF_EMPTY", "0").strip() == "1"
INIT_DATA_MAX_AGE = int(os.getenv("INIT_DATA_MAX_AGE", "86400"))

ADMIN_ROLES = {"administrator","manager", "pto", "accountant"}
BLOCKED_ROLES = {"pending", "blocked"}

DB: bk_bot.Database | None = None


TEST_ID = os.getenv("BK_TEST_TG_ID","").strip()
TEST_ROLES = {"foreman","manager","pto","accountant","engineerS","engineerO"}



def staff_list(db,viewer=None):
    result = []
    for row in db.list_users(only_active=False):
        tid = row["tg_id"]
        admin = bk_bot.is_office_admin(tid, TEST_ID)
        result.append(dict(id=tid, name=row["full_name"], role=row["role"], engineer=row["engineer"],
                           requested=row["requested_role"], admin=admin, locked=bk_bot.temporary_admin(tid) or (tid!=viewer and (admin or tid in bk_bot.ADMIN_IDS))))
    seen = {str(person["id"]) for person in result}
    for key,name in bk_bot.OFFICE_ADMINS.items():
        uid = TEST_ID if key=="primary" else key
        if uid.isdigit() and uid not in seen:
            result.append(dict(id=int(uid),name=name,role="",engineer="",requested="",admin=True,locked=int(uid)!=viewer))
    return result


def office_db(user):
    if user.get("tester"):
        return get_database().training_db()
    return get_database()


def test_identity(user, requested):
    role = requested if requested in TEST_ROLES else "foreman"
    get_database().training_db()
    return dict(user, tester=True, role=role, engineer=bk_bot.engineer_for_role(role) or "Саша")


def get_database() -> bk_bot.Database:
    global DB
    if DB is None:
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        DB = bk_bot.Database(DB_PATH)
        if DEV_MODE:
            _ensure_dev_users(DB)
    return DB


def _ensure_dev_users(database: bk_bot.Database) -> None:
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


def format_work_items_text(work_items: list[dict[str, Any]], fallback_title: str) -> str:
    if not work_items:
        return fallback_title or ""
    parts = []
    for w in work_items:
        qty = bk_bot.fmt_qty(w.get("quantity"))
        unit = (w.get("unit") or "").strip()
        title = (w.get("title") or "").strip()
        parts.append(f"{title} — {qty} {unit}".strip(" —"))
    return "; ".join(parts)


def serialize_request(r: dict[str, Any]) -> dict[str, Any]:
    """Перетворює запис із bot.Database._hydrate_request() у формат для WebApp та сайту."""
    due_kop = max(0, int(r.get("due_kop", 0)))
    outstanding_kop = max(0, int(r.get("outstanding_kop", 0)))
    return {
        "id": int(r["id"]),
        "number": f"№{r['id']}",
        "engineer": r.get("engineer") or "",
        "foreman": r.get("person") or "",
        "foreman_tg_id": r.get("person_tg_id"),
        "executor": r.get("executor") or "",
        "object_name": r.get("project") or "",
        "req_date": (r.get("created_at") or "")[:10],
        "due_date": r.get("due_date") or "",
        "items": format_work_items_text(r.get("work_items") or [], r.get("title") or ""),
        "title": r.get("title") or "",
        "category": r.get("category") or "Роботи",
        "description": r.get("description") or "",
        "amount": bk_bot.kop_to_float(int(r.get("amount_kop", 0))),
        "approved_amount": bk_bot.kop_to_float(int(r.get("approved_kop", 0))),
        "paid_amount": bk_bot.kop_to_float(int(r.get("paid_kop", 0))),
        "remaining_amount": bk_bot.kop_to_float(due_kop),
        "outstanding_amount": bk_bot.kop_to_float(outstanding_kop),
        "reported_amount": bk_bot.kop_to_float(int(r.get("reported_kop", 0))),
        "pending_report_amount": bk_bot.kop_to_float(int(r.get("pending_kop", 0))),
        "return_amount": bk_bot.kop_to_float(int(r.get("refunded_kop", 0))),
        "stage": r.get("stage") or "new",
        "status": r.get("status") or "new",
        "status_label": bk_bot.STATUS_PLAIN.get(r.get("status") or "new", r.get("status") or ""),
        "pto_comment": r.get("note") or "",
        "work_items": [
            {
                "pos": int(w.get("pos", 1)),
                "title": w.get("title") or "",
                "unit": w.get("unit") or "",
                "quantity": float(w.get("quantity") or 0),
                "price": bk_bot.kop_to_float(int(w["price_kop"])) if w.get("price_kop") is not None else None,
            }
            for w in (r.get("work_items") or [])
        ],
    }


def to_kop(value: Any) -> int:
    try:
        dec = Decimal(str(value).replace(",", ".").replace(" ", "").strip())
    except (InvalidOperation, ValueError) as exc:
        raise ValueError("Некоректна сума.") from exc
    if not dec.is_finite() or dec > 10**12 or dec < 0:
        raise ValueError("Сума не може бути від’ємною.")
    return int((dec * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def verify_telegram_init_data(init_data: str, bot_token: str, max_age: int = INIT_DATA_MAX_AGE) -> dict[str, Any] | None:
    """Перевірка підпису Telegram.WebApp.initData (HMAC-SHA256) на стандартній бібліотеці."""
    if not init_data or not bot_token:
        return None
    try:
        pairs = dict(urllib.parse.parse_qsl(init_data, keep_blank_values=True, strict_parsing=True))
    except ValueError:
        return None
    received_hash = pairs.pop("hash", None)
    if not received_hash:
        return None
    data_check_string = "\n".join(f"{k}={pairs[k]}" for k in sorted(pairs))
    secret_key = hmac.new(b"WebAppData", bot_token.encode("utf-8"), hashlib.sha256).digest()
    expected_hash = hmac.new(secret_key, data_check_string.encode("utf-8"), hashlib.sha256).hexdigest()
    if not received_hash.isascii() or not hmac.compare_digest(expected_hash, received_hash):
        return None
    try: auth_date = int(pairs.get("auth_date", "0") or "0")
    except ValueError:return None
    if auth_date>time.time()+30:return None
    if max_age > 0 and (time.time() - auth_date) > max_age:
        return None
    user_raw = pairs.get("user")
    if not user_raw:
        return None
    try:
        return json.loads(user_raw)
    except json.JSONDecodeError:
        return None


def safe_static_path(root: Path, rel_path: str) -> Path | None:
    rel = rel_path.lstrip("/")
    if not rel:
        rel = "index.html"
    candidate = (root / rel).resolve()
    try:
        candidate.relative_to(root)
    except ValueError:
        return None
    if candidate.is_dir():
        candidate = candidate / "index.html"
    return candidate if candidate.is_file() else None


# Short-lived presence for the single HTTP server process.
editor_guard=threading.Lock()
editors={}

def edit_presence(db,u,p):
    kind,key,tab=p.get("kind"),p.get("id"),p.get("tab")
    if not isinstance(tab,str) or not 1<=len(tab)<=64:raise ValueError()
    if kind=="request" and type(key) is int and 0<key<2**53:
        if u["role"] not in ("administrator","pto","accountant","foreman"):raise ValueError()
        with db.lock:
            row=db.conn.execute("SELECT person_tg_id FROM requests WHERE id=?",(key,)).fetchone()
            if not row or (u["role"]=="foreman" and row[0]!=u["tg_id"]):raise ValueError()
    elif kind=="project" and isinstance(key,str) and 0<len(key)<=160:
        if u["role"] not in ("administrator","manager","pto"):raise ValueError()
        with db.lock:
            if not db.conn.execute("SELECT 1 FROM projects WHERE name=?",(key,)).fetchone():raise ValueError()
    else:raise ValueError()
    scope=(bool(u.get("tester")),kind,key)
    actor=(u["tg_id"],tab)
    now=time.monotonic()
    with editor_guard:
        for k in list(editors):
            if editors[k][2]<=now:del editors[k]
        if p.get("leave"):
            editors.pop(actor,None)
        else:
            if actor not in editors and len(editors)>=2000:raise ValueError()
            editors[actor]=(scope,u["full_name"],now+18)
        return sorted({name for k,(target,name,_) in editors.items() if k!=actor and scope==target})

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

        token=self.headers.get("X-Web-Session")
        if token:
            u=database.web_user(token)
            admin = bool(u and bk_bot.is_office_admin(u["tg_id"], TEST_ID))
            if u and (admin or str(u["tg_id"]) == TEST_ID or str(u["tg_id"]) in bk_bot.TRAINING_ACCOUNTS):
                requested = self.headers.get("X-Test-Role")
                u = dict(u, can_test=True, office_admin=admin, work_role=u.get("role"))
                if admin and not requested and bk_bot.temporary_admin(u["tg_id"]):
                    requested="administrator"
                if admin and not requested:
                    with database.lock:
                        if v23.get(database,"admin_home:"+str(u["tg_id"]),False):requested="administrator"
                if not requested and u.get("training_only"):
                    requested = "foreman"
                if requested == "administrator" and admin:
                    u = dict(u,role="administrator",role_label="Адміністратор",engineer="")
                elif requested == "officePto" and admin:
                    u = dict(u,role="pto",role_label="ПТО",engineer="")
                elif requested in TEST_ROLES:
                    u = test_identity(u, requested)
                elif requested:
                    return None, 403
            elif self.headers.get("X-Test-Role"):
                return None, 403
            return (dict(u,source="browser"),200) if u else (None,401)
        init_data = self.headers.get("X-Telegram-Init-Data", "")
        if init_data:
            tg_user = verify_telegram_init_data(init_data, BOT_TOKEN)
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
                "role_label": bk_bot.ROLE_LABELS.get(row["role"], row["role"]),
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
                    "role_label": bk_bot.ROLE_LABELS.get(row["role"], row["role"]),
                    "engineer": row.get("engineer", ""),
                    "source": "dev",
                }, 200

        return None, 401

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

        if path == "/api/health":
            db=get_database()
            try:
                with db.lock:
                    db.conn.execute("SELECT 1 FROM requests LIMIT 1").fetchone()
                self.send_json(200, {"ok":True,"database":getattr(db.conn,"engine","sqlite")})
            except Exception:
                self.send_json(503, {"ok":False})
            return

        if path == "/api/file":
            u,status=self.authenticate()
            if not u or u["source"]!="browser":return self.send_json(403,{"error":"Немає доступу"})
            try: found=v23.document(office_db(u),u,int(qs["id"][0]),qs["key"][0])
            except (OSError,ValueError,KeyError):found=None
            if not found:return self.send_json(404,{"error":"Файл недоступний"})
            data,mime=found
            self.send_response(200)
            self.send_header("Content-Type",mime or "application/octet-stream")
            self.send_header("Content-Disposition","inline" if mime else "attachment")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Cache-Control","private, no-store")
            self.send_header("Content-Length",str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        if path == "/api/office":
            u,status=self.authenticate()
            if not u or u["source"]!="browser":
                self.send_json(403 if status==403 else 401,{"error":"Введіть новий код із бота."})
                return
            db=office_db(u)
            with db.lock:
                db.conn.execute("BEGIN")
                try:
                    result=db.build_snapshot(u)
                    if u["role"] in ("administrator","pto"):
                        result["members"]=[dict(name=x["full_name"],engineer=x["engineer"],role="foreman",active=True) for x in db.list_users("foreman")]
                    if u["role"]=="administrator" and u.get("office_admin"):
                        result["staff"]=staff_list(db,u["tg_id"])
                finally: db.conn.rollback()
            contacts=[]
            live_db=get_database()
            with live_db.lock:
                for key,name in bk_bot.OFFICE_ADMINS.items():
                    uid=TEST_ID if key=="primary" else key
                    if not uid.isdigit():continue
                    account=live_db.get_user(int(uid))
                    if account and (not account["active"] or account["role"]=="blocked"):continue
                    info=v23.get(live_db,"contact:"+uid,{})
                    handle=info.get("username","") if info.get("updated",0)>bk_bot.time.time()-7200 else ""
                    contacts.append(dict(id=uid,name=name,username=handle))
            self.send_json(200,dict(result,user=_public_user(u),contacts=contacts))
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
            self.send_json(200, {"items": [x for x in office_db(user).list_projects() if v23.allowed(office_db(user),x["name"],user)]})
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
            path=path[len("/webapp"):] or "/"
        target = safe_static_path(SITE_DIR, path)
        if target:
            self.send_file(target)
            return
        self.send_json(404, {"error": "Not found"})

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path=="/api/editors":
            u,_=self.authenticate()
            if not u or u["source"]!="browser":return self.send_json(403,{"error":"Немає доступу"})
            try:
                size=int(self.headers.get("Content-Length",0))
                if not 0<size<=2048:raise ValueError()
                data=json.loads(self.rfile.read(size))
                if not isinstance(data,dict):raise ValueError()
                names=edit_presence(office_db(u),u,data)
            except (TypeError,ValueError):return self.send_json(403,{"error":"Запис недоступний"})
            return self.send_json(200,{"names":names})
        if parsed.path in ("/api/operation","/api/project"):
            u,status=self.authenticate()
            if not u or u["source"]!="browser":return self.send_json(403,{"error":"Немає доступу"})
            try:
                n=int(self.headers.get("Content-Length",0))
                if not 0<n<=41000000:raise ValueError("Завеликий запит")
                p=json.loads(self.rfile.read(n))
                if not isinstance(p,dict):raise ValueError("Перевірте дані")
                return self.send_json(200,v23.transact(office_db(u),u,p,parsed.path=="/api/project"))
            except v23.Rejected as e:return self.send_json(e.status,{"error":str(e)})
            except (ValueError,KeyError,AttributeError,TypeError,OverflowError) as e:
                return self.send_json(400,{"error":str(e)[:180]})
        if parsed.path in ("/api/login","/api/action","/api/logout","/api/mini"):
            try:
                n=int(self.headers.get("Content-Length",0))
                if not 0<n<65536: raise ValueError("Невірний розмір")
                b=json.loads(self.rfile.read(n))
                if not isinstance(b,dict): raise ValueError("Невірні дані")
                db=get_database()
                if parsed.path=="/api/mini":
                    data=b.get("initData")
                    profile=verify_telegram_init_data(data,BOT_TOKEN,300) if isinstance(data,str) else None
                    if not isinstance(profile,dict) or type(profile.get("id")) is not int:
                        return self.send_json(401,{"error":"Відкрийте застосунок знову через меню Telegram."})
                    uid=profile["id"]
                    if not db.login_profile(uid):
                        return self.send_json(403,{"error":"Запросіть доступ через /start у боті."})
                    return self.send_json(200,{"token":db.web_token(uid,"session")})
                if parsed.path=="/api/login":
                    u=db.web_user(str(b.get("code","")),True)
                    if not u: return self.send_json(401,{"error":"Код недійсний або вже використаний."})
                    return self.send_json(200,{"token":db.web_token(u["tg_id"],"session")})
                u,_=self.authenticate()
                if not u or u["source"]!="browser": return self.send_json(401,{"error":"Потрібно увійти."})
                if parsed.path=="/api/logout":
                    with db.lock: db.conn.execute("DELETE FROM web_access WHERE digest=?",(bk_bot.web_digest(self.headers["X-Web-Session"]),))
                else:
                    db=office_db(u)
                    a=b["action"]
                    role=u["role"]
                    i=int(b.get("id",0))
                    note=str(b.get("note",""))
                    if a=="staff" and role=="administrator" and u.get("office_admin"): bk_bot.change_staff(db,u,b,TEST_ID)
                    elif a=="project" and role in ("manager","pto","engineerS","engineerO"): v23.transact(db,u,dict(b,engineer=b.get("engineer","Обидва")),True)
                    elif a=="approve" and role=="pto": db.approve_request(i,u,to_kop(b["amount"]),note)
                    elif a=="return" and role=="pto": db.return_request(i,u,note)
                    elif a in ("acceptReport","rejectReport") and role=="pto": db.review_report(i,b["pid"],u,a=="acceptReport",note)
                    elif a=="pay" and role=="accountant": db.add_payment(i,u,to_kop(b["amount"]),b.get("method",""),note,b.get("date"))
                    elif a=="report" and role=="foreman" and any(r["id"]==i for r in db.list_requests(u)): db.create_report(i,u,to_kop(b["amount"]),note,[])
                    else: return self.send_json(403,{"error":"Дія недоступна"})
                return self.send_json(200,{"ok":True})
            except (ValueError,TypeError,KeyError,InvalidOperation) as e:
                return self.send_json(400,{"error":str(e)})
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

        if user["source"]=="browser" and user["role"]!="foreman":
            return self.send_json(403,{"error":"Потрібен кабінет прораба"})
        if body.get("edit_id"):
            i=int(body["edit_id"])
            if user["role"]!="foreman" or not any(r["id"]==i and r["project"]==object_name and r["due_date"]==due_date for r in office_db(user).list_requests(user)):
                return self.send_json(403,{"error":"Неможливо змінити об’єкт або дату під час виправлення."})
            try: office_db(user).resubmit_request(i,user,executor,work_items,description)
            except ValueError as e: return self.send_json(400,{"error":str(e)})
            return self.send_json(200,{"id":i})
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


def _public_user(user: dict[str, Any]) -> dict[str, Any]:
    return {
        "training_only": bool(user.get("training_only")),
        "office_admin": bool(user.get("office_admin")),
        "work_role": user.get("work_role"),
        "can_test": bool(user.get("can_test")),
        "tester": bool(user.get("tester")),
        "tg_id": user.get("tg_id"),
        "name": user.get("full_name") or "",
        "role": user.get("role") or "",
        "role_label": user.get("role_label") or bk_bot.ROLE_LABELS.get(user.get("role", ""), ""),
        "engineer": user.get("engineer") or "",
    }


def main() -> None:
    global TEST_ID
    TEST_ID = bk_bot.resolve_tester(get_database())
    if TEST_ID or bk_bot.TRAINING_ACCOUNTS:
        get_database().training_db()
    admins = [p for p in staff_list(get_database()) if p["admin"]]
    if bk_bot.TEMP_ADMIN_ID.isdigit():
        uid=int(bk_bot.TEMP_ADMIN_ID)
        print("Temporary admin active:",bool(bk_bot.temporary_admin(uid) and get_database().login_profile(uid)),flush=True)
    print("Office admin profiles:", len(admins), "blocked:", sum(p["role"]=="blocked" for p in admins),flush=True)
    print("Additional training profiles:", len(bk_bot.TRAINING_ACCOUNTS), flush=True)
    server = ThreadingHTTPServer((HOST, PORT), BudKontrolHandler)
    print(f"[WEB] BudKontrol API v2 listening on http://{HOST}:{PORT}", flush=True)
    print(f"[WEB] Site (v9): /  |  Mini App: /webapp  |  API: /api/requests  |  Snapshot: /api/backup/snapshot", flush=True)
    print("Storage web:",getattr(get_database().conn,"engine","sqlite"),flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[WEB] Stopping...", flush=True)
        server.server_close()


if __name__ == "__main__":
    main()
