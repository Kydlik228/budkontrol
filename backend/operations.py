"""Adapter for the v23 business rules. Only the server opens the database and files."""
import time, base64, hashlib, json, os, secrets, subprocess
from pathlib import Path
from datetime import datetime, timezone, timedelta

def get(db, key, default=None):
    row = db.conn.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
    return json.loads(row[0]) if row else default

def put(db, key, value):
    db.conn.execute("INSERT INTO meta(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, json.dumps(value, ensure_ascii=False)))

def team(db, name):
    return get(db, 'project:'+name, 'Обидва')

def allowed(db, name, user):
    return user["role"] != "foreman" or team(db, name) in ("Обидва", user.get("engineer"))

def projects(db, u):
    eng = {"engineerS":"Саша", "engineerO":"Олег"}.get(u.get("role"))
    return [dict(name=p["name"], addedBy=p["added_by"], date=p["created_at"], engineer=p["engineer"])
            for p in db.list_projects() if (not eng or p["engineer"] in (eng, "Обидва")) and allowed(db, p["name"], u)]

def project(db, u, p):
    role = u["role"]
    if role not in ('administrator', 'manager', 'pto', 'engineerS', 'engineerO'):
        raise ValueError('Немає доступу')
    eng = {"engineerS":"Саша", "engineerO":"Олег"}.get(role, p.get("engineer"))
    if eng not in ('Саша', 'Олег', 'Обидва'):
        raise ValueError('Виберіть команду')
    name = " ".join(p["name"].split())
    if p.get("action") == "assign":
        if role not in ('administrator', 'manager', 'pto') or not any((x['name'] == name for x in db.list_projects())):
            raise ValueError('Перевірте права і назву')
        if "previous" in p and p["previous"] != team(db, name):
            raise Rejected(409, "Інший працівник уже змінив команду об’єкта. Перевірте оновлені дані.")
    else: db.add_project(name, u["full_name"])
    put(db, 'project:'+name, eng)
    return {"ok":True}

def enrich(db, r):
    extra = get(db, 'v23:'+str(r['id']), {})
    details = extra.pop('reportInfo', {})
    r.update(extra)
    r["files"] = list(dict.fromkeys(r["files"]+[f["name"] for f in r.get("attachments", [])]))
    for x in r["reports"]:
        x.update(details.get(x["id"], {}))
        x["files"] = list(dict.fromkeys(x["files"]+[f["name"] for f in x.get("attachments", [])]))
    r["version"] = int(hashlib.sha256(json.dumps({k:v for k, v in r.items() if k != 'own'}, sort_keys=True).encode()).hexdigest()[:13], 16)

    if r['stage'] == 'cancelled':
        r['restoreUntil'] = restore_deadline(r)

def restore_deadline(r):
    try:
        deleted = datetime.fromisoformat(r['cancelledAt'].replace('Z', '+00:00'))
        deadline = deleted + timedelta(days=7)
        if deleted.tzinfo and deleted <= datetime.now(timezone.utc) < deadline:
            return deadline.isoformat()
    except (KeyError, AttributeError, ValueError, OverflowError):
        pass
    return None

def restore_request(db, u, p, r):
    if not r:
        raise Rejected(404, 'Заявку не знайдено')
    if r['stage'] != 'cancelled' or r['version'] != p.get('version'):
        raise Rejected(409, 'Заявку вже змінено. Оновіть кошик.')
    if u['role'] not in ('administrator', 'pto') and not (
        u['role'] == 'foreman' and r['own'] and r.get('cancelledByRole') == 'foreman'
    ):
        raise Rejected(403, 'Немає права відновлювати цю заявку.')
    if not restore_deadline(r):
        raise Rejected(409, 'Строк відновлення заявки минув.')
    # The original stage and all ledger entries remain in their source tables.
    rid = r['id']
    key = 'v23:'+str(rid)
    extra = get(db, key, {})
    for field in ('stage', 'cancelledAt', 'cancelledBy', 'cancelledByRole'):
        extra.pop(field, None)
    put(db, key, extra)
    db.conn.execute("DELETE FROM meta WHERE key=?", ('cancel:'+str(rid),))
    db._add_history_tx(rid, u['full_name'], u['role'], 'Заявку відновлено з кошика')
    return {'id': rid}

def money(n):
    return round(n*100)

def persist(db, u, c, previous):
    q = db.conn.execute
    r = c["record"]
    rid = c['id']
    uid = int(c['creator']) if c['creator'] else None
    now = datetime.now(timezone.utc).isoformat()
    old = previous.get(rid, {})
    cancelled = r["stage"] == "cancelled"
    if cancelled:
        put(db, 'cancel:'+str(rid), True)
    fields = ('project', 'person_tg_id', 'person', 'engineer', 'executor', 'title', 'category', 'unit', 'quantity', 'amount_kop', 'approved_kop', 'stage', 'created_at', 'due_date', 'review_at', 'note', 'description')
    vals = (r["project"], uid, r["person"], r.get("engineer", ""), r["executor"], r["title"], r["category"], r.get("unit", ""), r.get("quantity"), money(r["amount"]), money(r["approved"]), old.get("stage", "new") if cancelled else r["stage"], r["created"], r["due"], r.get("review"), r.get("note", ""), r.get("description", ""))
    if old:
        q("UPDATE requests SET "+','.join(k+'=?' for k in fields)+" WHERE id=?", (*vals, rid))
    else:
        q("INSERT INTO requests(id,"+','.join(fields)+") VALUES(?"+',?'*len(fields)+")", (rid, *vals))
    if r['workItems'] != old.get('workItems', []):
        q("DELETE FROM work_items WHERE request_id=?", (rid,))
        for i, w in enumerate(r["workItems"], 1):
            q("INSERT INTO work_items(request_id,pos,title,unit,quantity,price_kop) VALUES(?,?,?,?,?,?)", (rid, i, w['title'], w['unit'], w['quantity'], money(w['price']) if w['price'] is not None else None))
    for x in r["payments"][len(old.get("payments", [])):]:
        q("INSERT INTO payments(request_id,amount_kop,pay_date,method,note,created_by,created_at) VALUES(?,?,?,?,?,?,?)", (rid, money(x["amount"]), x["date"], x["method"], x["note"], u["full_name"], now))
    for x in r["refunds"][len(old.get("refunds", [])):]:
        q("INSERT INTO refunds(request_id,amount_kop,date,note,created_by) VALUES(?,?,?,?,?)", (rid, money(x["amount"]), x["date"], x["note"], u["full_name"]))
    for h in r["history"][len(old.get('history', [])):]:
        db._add_history_tx(rid, u['full_name'], u['role'], h["action"])
    extra = {k:r[k] for k in ('kind', 'receiptType', 'receipts', 'attachments', 'archivedAttachments', 'workFlags', 'revisions', 'corrections', 'posting', 'cancelledAt', 'cancelledBy', 'cancelledByRole') if k in r}
    if cancelled:
        extra['stage'] = 'cancelled'
    extra['reportInfo'] = {}
    for x in r['reports']:
        moved = x['state'] == 'moved'
        q("""INSERT INTO reports(id,request_id,amount_kop,date,note,state,review_at,comment,created_by)
             VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET amount_kop=excluded.amount_kop,date=excluded.date,
             note=excluded.note,state=excluded.state,review_at=excluded.review_at,comment=excluded.comment WHERE reports.request_id=excluded.request_id""",
          (x['id'], rid, money(x['amount']), x['date'], x['note'], 'rejected' if moved else x['state'], x.get('review'), x.get('comment', ''), u['full_name']))
        extra['reportInfo'][x['id']] = {k:v for k, v in x.items() if k not in ('id', 'date', 'state', 'amount', 'note', 'review', 'comment', 'files')}
        if moved:
            extra['reportInfo'][x['id']]['state'] = 'moved'
    put(db, 'v23:'+str(rid), extra)

def root(db):
    return db.path.parent/('training-documents' if db.path.name == 'training-shared.sqlite' else 'documents')

def upload(d):
    data = base64.b64decode(d["data"], validate=True)
    if not 0 < len(data) <= 8000000:
        raise ValueError('До 8 МБ на файл')
    mime = ''
    if data.startswith(b'\xff\xd8\xff'): mime = 'image/jpeg'
    elif data.startswith(b'\x89PNG\r\n\x1a\n'): mime = 'image/png'
    elif data[:4] == b'RIFF' and data[8:12] == b'WEBP':mime = 'image/webp'
    elif data[4:8] == b'ftyp' and data[8:12] in (b'heic', b'heix', b'mif1', b'avif'):mime = 'image/heic' if data[8:12] != b'avif' else 'image/avif'
    return dict(name=str(d['name'])[:160], size=len(data), imageType=mime, key=secrets.token_hex(24), digest=hashlib.sha256(data).hexdigest()), data

def document(db, u, rid, key):
    with db.lock:
        if not u.get('tester') and (not any((r['id'] == rid for r in db.list_requests(u)))):
            return
        x = get(db, 'v23:'+str(rid), {})
        for group in [x, *x.get('reportInfo', {}).values()]:
            for f in group.get("attachments", []):
                if f['key'] == key and len(key) == 48 and key.isalnum():
                    return (root(db)/key).read_bytes(), f['imageType']

class Rejected(ValueError):
    def __init__(self, status, reason):
        self.status = status
        super().__init__(reason)

def operate(db, u, p, files):
    if u['role'] not in ('administrator', 'foreman', 'pto', 'accountant'):
        raise Rejected(403, 'Немає доступу')
    new = p['action'] in ('new', 'newReceipt')
    uid = str(u["tg_id"])
    if new:
        if not isinstance(p.get('clientId'), str) or not 1 <= len(p['clientId']) <= 80:
            raise ValueError('Немає коду операції')
        unique = 'client:'+uid+':'+str(p['clientId'])
        existing = get(db, unique)
        if existing:
            return {'id': existing, 'duplicate': True}
    targets = p.get('targets', [])
    if not isinstance(targets, list) or len(targets) > 10:
        raise ValueError('Перевірте розподіл')
    ids = [] if new else [p["id"]]+[a['id'] for a in targets]
    if any((type(x) != int or not 0 < x < 2 ** 53 for x in ids)):
        raise ValueError('Перевірте номер заявки')
    snapshot = db.build_snapshot(u, ids)
    previous = {r['id']:r for r in snapshot["requests"]}
    if p['action'] == 'restoreRequest':
        return restore_request(db, u, p, previous.get(p['id']))
    rows = []
    for rid, r in previous.items():
        owner = db.conn.execute('SELECT person_tg_id FROM requests WHERE id=?', (rid,)).fetchone()[0]
        rows.append(dict(id=rid, version=r['version'], creator_email=str(owner) if owner else '', record=json.dumps(r, ensure_ascii=False)))
    members = [dict(name=x["full_name"], engineer=x["engineer"], email=str(x['tg_id'])) for x in db.list_users('foreman')]
    env = dict(user=dict(name=u["full_name"], role=u["role"], engineer=u.get("engineer", ""), email=uid),
             payload=p, uploads=[f for f, data in files], projects=snapshot["projects"], members=members,
             rows=rows, next=db._next_req_id_tx() if new else None)
    proc = subprocess.run(["node", str(Path(__file__).with_name("rules.mjs"))], input=json.dumps(env).encode(), capture_output=True, env={"PATH":os.environ["PATH"]}, timeout=8)
    if proc.returncode:
        raise ValueError('Помилка перевірки операції')
    out = json.loads(proc.stdout)
    if 'error' in out:
        raise Rejected(out['status'], out['error'])
    for c in out['changes']:
        persist(db, u, c, previous)
    if new:
        put(db, unique, out['result']['id'])
    if files:
        root(db).mkdir(exist_ok=True, mode=0o700)
        for f, data in files:
            with (root(db) / f['key']).open('xb') as stream:
                stream.write(data)
    return out['result']

def notice(db, uid, role, text, **info):
    put(db, "notice:"+str(time.time_ns())+":"+secrets.token_hex(5), dict(uid=uid, role=role, text=text, **info))

def notify_request(db, u, p, rid):
    if u.get('tester') or not hasattr(db, 'path') or db.path.name == 'training-shared.sqlite':
        return
    action = p["action"]
    topics = {
        "restoreRequest": ("Заявку відновлено з кошика", "pto"),
        "new": ("Нова заявка", "pto"), "newReceipt": ("Нові чеки", "pto"),
        "edit": ("Заявку оновлено", "pto"), "editReceipt": ("Чеки оновлено", "pto"),
        "cancelRequest": ("Заявку відкликано", "pto"), "approve": ("Заявку погоджено", "accountant"),
        "return": ("Повернуто на доопрацювання", ""), "pay": ("Зареєстровано оплату", ""),
        "report": ("Новий звіт", "pto"), "acceptReport": ("Звіт погоджено", "accountant"),
        "rejectReport": ("Звіт повернуто", ""), "refund": ("Зареєстровано повернення", ""),
        "post1c": ("Проведення в 1С підтверджено", ""), "correct1c": ("Коригування в 1С підтверджено", ""),
        "editReport": ("Звіт відредаговано", "accountant"), "transferReport": ("Звіт перенесено", "accountant"),
        "ptoEdit": ("Заявку змінено", "accountant")}
    label, role = topics[action]
    if action == "restoreRequest" and db.conn.execute("SELECT stage FROM requests WHERE id=?", (rid,)).fetchone()[0] == "approved":
        role = "accountant"
    if action == "cancelRequest" and u["role"] in ("administrator", "pto"):
        label = "Заявку видалено з робочого реєстру"
        role = "accountant" if db.conn.execute("SELECT stage FROM requests WHERE id=?", (rid,)).fetchone()[0] == "approved" else ""
    owner = db.conn.execute("SELECT person_tg_id FROM requests WHERE id=?", (rid,)).fetchone()[0]
    text = f"БудКонтроль · №{rid}\n{label}"
    if action == "return":
        text = f"❗ Заявку №{rid} повернуто на доопрацювання\nКоментар ПТО: {p['note'].strip()}"
    if role:
        for tid in db.notify_targets({role}):
            notice(db, tid, role, text)
    if owner and owner != u["tg_id"]:
        notice(db, owner, "foreman", text, id=rid, own=True)

def transact(db, u, p, is_project=False):
    if u["role"] == "administrator" and (not u.get("office_admin") or u.get("tester")):
        raise Rejected(403, "Немає доступу")
    docs = p.pop('_uploads', [])
    if len(docs) > 15 or (docs and p.get('action') not in ('new', 'newReceipt', 'edit', 'editReceipt', 'report')):
        raise ValueError('Перевірте файли')
    files = [upload(x) for x in docs]
    if sum((len(d) for f, d in files)) > 30000000:
        raise ValueError('До 30 МБ на заявку')
    with db.lock:
        db._begin()
        try:
            result = project(db, u, p) if is_project else operate(db, u, p, files)
            if not is_project and (not result.get('duplicate')):
                notify_request(db, u, p, result['id'])
            db._commit()
            return result
        except Exception:
            db._rollback()
            raise
