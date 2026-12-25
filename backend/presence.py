from __future__ import annotations

import threading
import time


# Short-lived presence for the single HTTP server process.
editor_guard = threading.Lock()
editors = {}

def edit_presence(db, u, p):
    kind, key, tab = p.get("kind"), p.get("id"), p.get("tab")
    if not isinstance(tab, str) or not 1 <= len(tab) <= 64:
        raise ValueError()
    if kind == "request" and type(key) is int and 0<key<2**53:
        if u['role'] not in ('administrator', 'pto', 'accountant', 'foreman'):
            raise ValueError()
        with db.lock:
            row = db.conn.execute("SELECT person_tg_id FROM requests WHERE id=?", (key,)).fetchone()
            if not row or (u['role'] == 'foreman' and row[0] != u['tg_id']):
                raise ValueError()
    elif kind == "project" and isinstance(key, str) and 0<len(key) <= 160:
        if u['role'] not in ('administrator', 'manager', 'pto'):
            raise ValueError()
        with db.lock:
            if not db.conn.execute('SELECT 1 FROM projects WHERE name=?', (key,)).fetchone():
                raise ValueError()
    else: raise ValueError()
    scope = (bool(u.get("tester")), kind, key)
    actor = (u["tg_id"], tab)
    now = time.monotonic()
    with editor_guard:
        for k in list(editors):
            if editors[k][2] <= now:
                del editors[k]
        if p.get("leave"):
            editors.pop(actor, None)
        else:
            if actor not in editors and len(editors) >= 2000:
                raise ValueError()
            editors[actor] = (scope, u["full_name"], now+18)
        return sorted({name for k, (target, name, _) in editors.items() if k != actor and scope == target})
