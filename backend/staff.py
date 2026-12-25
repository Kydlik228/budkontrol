from __future__ import annotations

from backend import operations
from backend import settings
from backend.domain import engineer_for_role
from backend.settings import (
    ADMIN_IDS,
    ENGINEERS,
    ROLE_LABELS,
    is_office_admin,
    temporary_admin,
)


def staff_name(value):
    name = " ".join(value.split()) if isinstance(value, str) else ""
    if not name or len(name)>100 or not any(c.isalpha() for c in name) or "\x00" in name:
        raise ValueError("Введіть ПІБ до 100 символів.")
    return name


def change_staff(db, actor, data, primary):
    tid = int(data["id"])
    role = data["newRole"]
    if actor["role"] != "administrator" or not actor.get("office_admin") or actor.get("tester"):
        raise ValueError("Недостатньо прав")
    if str(actor["tg_id"]) == settings.TEMP_ADMIN_ID and (not temporary_admin(actor["tg_id"]) or tid == actor["tg_id"]):
        raise ValueError("Тимчасовий доступ не дозволяє змінювати власну роль.")
    own = tid == actor["tg_id"] and is_office_admin(tid, primary)
    if (own and role == "blocked") or (not own and (tid == actor["tg_id"] or tid in ADMIN_IDS or is_office_admin(tid, primary))):
        raise ValueError("Цей обліковий запис захищений")
    if "newName" in data and not isinstance(data.get("oldName"), str):
        raise ValueError("Оновіть профіль працівника.")
    if role not in ("keep", "foreman", "engineerS", "engineerO", "pto", "manager", "accountant", "blocked"):
        raise ValueError("Невідома роль")
    engineer = data.get("engineer") if role == "foreman" else engineer_for_role(role) or ""
    if role == "foreman" and engineer not in ENGINEERS:
        raise ValueError("Виберіть головного інженера")
    with db.lock:
        db._begin()
        try:
            if own and data.get("oldRole") == "" and not db.get_user(tid):
                db.upsert_user(tid, "", settings.OFFICE_ADMINS.get(str(tid)) or settings.OFFICE_ADMINS["primary"], "pending")
                data = dict(data, oldRole="pending")
            current = db.get_user(tid)
            if not current:
                raise ValueError('Профіль не знайдено.')
            old_name = data.get("oldName", current["full_name"])
            name = staff_name(data["newName"]) if "newName" in data else current["full_name"]
            match = (tid, data["oldRole"], data["oldEngineer"], old_name)
            where = " WHERE tg_id=? AND role=? AND engineer=? AND full_name=?"
            if role == "keep":
                changed = db.conn.execute("UPDATE users SET full_name=?"+where, (name, *match))
            else:
                changed = db.conn.execute("UPDATE users SET full_name=?,role=?,engineer=?,active=?,requested_role=''"+where,
                                        (name, role, engineer, int(role != "blocked"), *match))
            if changed.rowcount != 1:
                raise ValueError("Дані змінилися. Оновіть сторінку.")
            if role == "keep":
                db._commit()
                return
            if own:
                operations.put(db, "admin_home:"+str(tid), False)
            else:
                db.conn.execute("DELETE FROM web_access WHERE uid=?", (tid,))
            db.conn.execute("DELETE FROM user_states WHERE tg_id=?", (tid,))
            operations.notice(db, tid, role, "Ваш доступ оновлено · "+ROLE_LABELS[role])
            db._commit()
        except Exception:
            db._rollback()
            raise
