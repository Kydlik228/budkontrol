from __future__ import annotations

from backend import operations
from backend.domain import (
    engineer_for_role,
    fmt_money,
    line_amount_kop,
    now_utc_iso,
    today_kyiv,
)
from backend.settings import (
    PAY_METHODS,
    ROLE_LABELS,
    WORK_LIMIT,
)
from typing import Any
import sqlite3
import uuid


class RequestRepository:
    # -- Заявки та фінансовий баланс ----------------------------------------

    def _next_req_id_tx(self) -> int:
        row_max = self.conn.execute("SELECT COALESCE(MAX(id), 1046) FROM requests").fetchone()[0]
        row_meta = self.conn.execute("SELECT value FROM meta WHERE key='next_request_id'").fetchone()
        meta_next = int(row_meta["value"]) if row_meta else 1047
        req_id = max(meta_next, int(row_max) + 1)
        self.conn.execute(
            "INSERT INTO meta(key, value) VALUES('next_request_id', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (str(req_id + 1),),
        )
        return req_id

    def _hydrate_request(self, row: sqlite3.Row) -> dict[str, Any]:
        r = dict(row)
        rid = r["id"]
        r["work_items"] = [
            dict(x) for x in self.conn.execute(
                "SELECT * FROM work_items WHERE request_id=? ORDER BY pos, id", (rid,)
            ).fetchall()
        ]
        r["payments"] = [
            dict(x) for x in self.conn.execute(
                "SELECT * FROM payments WHERE request_id=? ORDER BY id", (rid,)
            ).fetchall()
        ]
        r["reports"] = [
            dict(x) for x in self.conn.execute(
                "SELECT * FROM reports WHERE request_id=? ORDER BY date, id", (rid,)
            ).fetchall()
        ]
        r["refunds"] = [
            dict(x) for x in self.conn.execute(
                "SELECT * FROM refunds WHERE request_id=? ORDER BY id", (rid,)
            ).fetchall()
        ]
        r["attachments"] = [
            dict(x) for x in self.conn.execute(
                "SELECT * FROM attachments WHERE request_id=? ORDER BY id", (rid,)
            ).fetchall()
        ]
        r["history"] = [
            dict(x) for x in self.conn.execute(
                "SELECT * FROM history WHERE request_id=? ORDER BY id", (rid,)
            ).fetchall()
        ]
        for rep in r["reports"]:
            rep["files"] = [a for a in r["attachments"] if a["report_id"] == rep["id"]]
        paid_kop = sum(int(x["amount_kop"]) for x in r["payments"])
        reported_kop = sum(int(x["amount_kop"]) for x in r["reports"] if x["state"] == "accepted")
        pending_kop = sum(int(x["amount_kop"]) for x in r["reports"] if x["state"] == "pending")
        refunded_kop = sum(int(x["amount_kop"]) for x in r["refunds"])
        approved_kop = int(r["approved_kop"])
        due_kop = approved_kop - paid_kop
        outstanding_kop = paid_kop - reported_kop - refunded_kop
        if r["category"].startswith("Відшкодування"):
            reported_kop = approved_kop
        outstanding_kop = max(0, paid_kop - reported_kop - refunded_kop)
        available_kop = max(0, approved_kop - reported_kop - refunded_kop - pending_kop)
        r["paid_kop"] = paid_kop
        r["reported_kop"] = reported_kop
        r["pending_kop"] = pending_kop
        r["refunded_kop"] = refunded_kop
        r["due_kop"] = due_kop
        r["outstanding_kop"] = outstanding_kop
        r["available_kop"] = available_kop
        r["refundable_kop"] = max(0, outstanding_kop - pending_kop)
        if r["stage"] == "new":
            st = "new"
        elif r["stage"] == "returned":
            st = "returned"
        elif pending_kop > 0:
            st = "report"
        elif due_kop == 0 and outstanding_kop == 0 and paid_kop > 0:
            st = "closed"
        elif paid_kop == 0:
            st = "approved"
        elif due_kop > 0:
            st = "partial"
        elif reported_kop > 0 or refunded_kop > 0:
            st = "balance"
        else:
            st = "paid"
        r["status"] = st
        return r

    def get_request(self, req_id: int) -> dict[str, Any] | None:
        with self.lock:
            row = self.conn.execute("SELECT * FROM requests WHERE id=? AND NOT EXISTS (SELECT 1 FROM meta WHERE key='cancel:' || CAST(requests.id AS TEXT))", (req_id,)).fetchone()
            return self._hydrate_request(row) if row else None

    def list_requests(self, user: dict[str, Any] | None = None, ids=None, archive=False) -> list[dict[str, Any]]:
        with self.lock:
            sql = "SELECT * FROM requests WHERE " + ("1=1" if archive else "NOT EXISTS (SELECT 1 FROM meta WHERE key='cancel:' || CAST(requests.id AS TEXT))")
            if ids is not None:
                if not ids:
                    return []
                sql += " AND id IN ("+",".join("?" for _ in ids)+")"
            rows = self.conn.execute(sql+" ORDER BY id DESC", tuple(ids or [])).fetchall()
            items = [self._hydrate_request(r) for r in rows]
        if not user:
            return items
        role = user["role"]
        if role == "foreman":
            return [
                r for r in items
                if r["person_tg_id"] == user["tg_id"]
            ]
        eng = engineer_for_role(role)
        if eng:
            return [r for r in items if (r["engineer"] or "") == eng]
        return items

    def _add_history_tx(self, req_id: int, actor: str, role_key: str, action: str) -> None:
        self.conn.execute(
            "INSERT INTO history(request_id, date, actor, role, action) VALUES(?, ?, ?, ?, ?)",
            (req_id, now_utc_iso(), actor, "Адміністратор" if role_key == "administrator" else ROLE_LABELS.get(role_key, role_key), action),
        )

    def create_request(
        self,
        user: dict[str, Any],
        project: str,
        executor: str,
        work_items: list[dict[str, Any]],
        description: str = "",
        due_date: str | None = None,
    ) -> dict[str, Any]:
        if not work_items or len(work_items) > WORK_LIMIT:
            raise ValueError(f"У заявці має бути від 1 до {WORK_LIMIT} позицій.")
        total_kop = 0
        for w in work_items:
            amt = line_amount_kop(w["quantity"], w.get("price_kop"))
            if amt is None or amt < 0:
                raise ValueError("Некоректна ціна в позиції робіт.")
            total_kop += amt
        if total_kop <= 0:
            raise ValueError("Загальна сума заявки має бути більшою за нуль.")
        first = work_items[0]
        title = first["title"] if len(work_items) == 1 else f"{first['title']} (+ ще {len(work_items) - 1})"
        unit = first["unit"] if len(work_items) == 1 else ""
        qty = first["quantity"] if len(work_items) == 1 else None
        due = due_date or today_kyiv()
        now = now_utc_iso()
        with self.lock:
            self._begin()
            try:
                if not operations.allowed(self, project, user):
                    raise ValueError('Об’єкт іншої команди.')
                rid = self._next_req_id_tx()
                self.conn.execute(
                    """INSERT INTO requests(
                         id, project, person_tg_id, person, engineer, executor,
                         title, category, unit, quantity, amount_kop, approved_kop,
                         stage, created_at, due_date, review_at, note, description
                       ) VALUES(?, ?, ?, ?, ?, ?, ?, 'Роботи', ?, ?, ?, 0, 'new', ?, ?, NULL, '', ?)""",
                    (
                        rid, project, user["tg_id"], user["full_name"],
                        user.get("engineer", ""), executor.strip(),
                        title, unit, qty, total_kop, now, due, description.strip(),
                    ),
                )
                for pos, w in enumerate(work_items, 1):
                    self.conn.execute(
                        """INSERT INTO work_items(request_id, pos, title, unit, quantity, price_kop)
                           VALUES(?, ?, ?, ?, ?, ?)""",
                        (rid, pos, w["title"], w["unit"], w["quantity"], w.get("price_kop")),
                    )
                self._add_history_tx(
                    rid, user["full_name"], user["role"],
                    f"Подано заявку на {fmt_money(total_kop)} · {len(work_items)} поз."
                )
                self._commit()
            except Exception:
                self._rollback()
                raise
            return self.get_request(rid)  # type: ignore[return-value]

    def resubmit_request(
        self,
        req_id: int,
        user: dict[str, Any],
        executor: str | None,
        work_items: list[dict[str, Any]],
        description: str | None = None,
    ) -> dict[str, Any]:
        total_kop = 0
        for w in work_items:
            amt = line_amount_kop(w["quantity"], w.get("price_kop"))
            if amt is None or amt < 0:
                raise ValueError("Некоректна ціна в позиції.")
            total_kop += amt
        if total_kop <= 0:
            raise ValueError("Сума має бути більшою за нуль.")
        first = work_items[0]
        title = first["title"] if len(work_items) == 1 else f"{first['title']} (+ ще {len(work_items) - 1})"
        unit = first["unit"] if len(work_items) == 1 else ""
        qty = first["quantity"] if len(work_items) == 1 else None
        with self.lock:
            self._begin()
            try:
                row = self.conn.execute("SELECT * FROM requests WHERE id=? AND NOT EXISTS (SELECT 1 FROM meta WHERE key='cancel:' || CAST(requests.id AS TEXT))", (req_id,)).fetchone()
                if not row:
                    raise ValueError("Заявку не знайдено.")
                if row["category"].startswith("Відшкодування"):
                    raise ValueError("Для операцій із чеками відкрийте сайт через /site.")
                if row["person_tg_id"] != user["tg_id"]:
                    raise ValueError("Ви не є автором цієї заявки.")
                if row["stage"] != "returned":
                    raise ValueError("Виправляти можна лише заявку на доопрацюванні.")
                new_exec = row["executor"] if executor is None else executor.strip()
                new_desc = row["description"] if description is None else description.strip()
                self.conn.execute(
                    """UPDATE requests
                       SET executor=?, title=?, unit=?, quantity=?, amount_kop=?,
                           stage='new', note='', description=?
                       WHERE id=?""",
                    (new_exec, title, unit, qty, total_kop, new_desc, req_id),
                )
                self.conn.execute("DELETE FROM work_items WHERE request_id=?", (req_id,))
                for pos, w in enumerate(work_items, 1):
                    self.conn.execute(
                        """INSERT INTO work_items(request_id, pos, title, unit, quantity, price_kop)
                           VALUES(?, ?, ?, ?, ?, ?)""",
                        (req_id, pos, w["title"], w["unit"], w["quantity"], w.get("price_kop")),
                    )
                self._add_history_tx(
                    req_id, user["full_name"], user["role"],
                    f"Повторно подано заявку на {fmt_money(total_kop)} · {len(work_items)} поз."
                )
                self._commit()
            except Exception:
                self._rollback()
                raise
            return self.get_request(req_id)  # type: ignore[return-value]

    def approve_request(self, req_id: int, actor: dict[str, Any], approved_kop: int | None, note: str = "") -> dict[str, Any]:
        with self.lock:
            self._begin()
            try:
                row = self.conn.execute("SELECT * FROM requests WHERE id=? AND NOT EXISTS (SELECT 1 FROM meta WHERE key='cancel:' || CAST(requests.id AS TEXT))", (req_id,)).fetchone()
                if not row:
                    raise ValueError("Заявку не знайдено.")
                if row["category"].startswith("Відшкодування"):
                    raise ValueError("Для операцій із чеками відкрийте сайт через /site.")
                if row["stage"] != "new":
                    raise ValueError("Заявка вже оброблена.")
                amt = int(row["amount_kop"]) if approved_kop is None else int(approved_kop)
                if amt <= 0 or amt > int(row["amount_kop"]):
                    raise ValueError(f"Погоджена сума має бути від 0,01 ₴ до {fmt_money(int(row['amount_kop']))}.")
                self.conn.execute(
                    "UPDATE requests SET approved_kop=?, stage='approved', review_at=?, note=? WHERE id=?",
                    (amt, now_utc_iso(), note.strip(), req_id),
                )
                msg = f"Погоджено {fmt_money(amt)}"
                if note.strip():
                    msg += f": {note.strip()}"
                self._add_history_tx(req_id, actor["full_name"], actor["role"], msg)
                self._commit()
            except Exception:
                self._rollback()
                raise
            return self.get_request(req_id)  # type: ignore[return-value]

    def return_request(self, req_id: int, actor: dict[str, Any], note: str) -> dict[str, Any]:
        reason = (note or "").strip()
        if not reason:
            raise ValueError("Вкажіть причину повернення.")
        with self.lock:
            self._begin()
            try:
                row = self.conn.execute("SELECT * FROM requests WHERE id=? AND NOT EXISTS (SELECT 1 FROM meta WHERE key='cancel:' || CAST(requests.id AS TEXT))", (req_id,)).fetchone()
                if not row:
                    raise ValueError("Заявку не знайдено.")
                if row["stage"] != "new":
                    raise ValueError("Заявка вже не перебуває на погодженні.")
                self.conn.execute(
                    "UPDATE requests SET stage='returned', note=?, review_at=? WHERE id=?",
                    (reason, now_utc_iso(), req_id),
                )
                self._add_history_tx(req_id, actor["full_name"], actor["role"], f"Повернуто на доопрацювання: {reason}")
                self._commit()
            except Exception:
                self._rollback()
                raise
            return self.get_request(req_id)  # type: ignore[return-value]

    def add_payment(
        self, req_id: int, actor: dict[str, Any], amount_kop: int, method: str, note: str = "", pay_date: str | None = None
    ) -> dict[str, Any]:
        with self.lock:
            self._begin()
            try:
                row = self.conn.execute("SELECT * FROM requests WHERE id=? AND NOT EXISTS (SELECT 1 FROM meta WHERE key='cancel:' || CAST(requests.id AS TEXT))", (req_id,)).fetchone()
                if not row:
                    raise ValueError("Заявку не знайдено.")
                if row["stage"] != "approved":
                    raise ValueError("Оплачувати можна лише погоджену заявку.")
                paid_kop = int(
                    self.conn.execute(
                        "SELECT COALESCE(SUM(amount_kop), 0) FROM payments WHERE request_id=?", (req_id,)
                    ).fetchone()[0]
                )
                due_kop = int(row["approved_kop"]) - paid_kop
                if due_kop <= 0:
                    raise ValueError("Цю заявку вже повністю оплачено.")
                if amount_kop <= 0 or amount_kop > due_kop:
                    raise ValueError(f"Сума має бути від 0,01 ₴ до {fmt_money(due_kop)}.")
                m = method if method in PAY_METHODS else "Безготівково"
                d = pay_date or today_kyiv()
                self.conn.execute(
                    """INSERT INTO payments(request_id, amount_kop, pay_date, method, note, created_by, created_at)
                       VALUES(?, ?, ?, ?, ?, ?, ?)""",
                    (req_id, amount_kop, d, m, note.strip(), actor["full_name"], now_utc_iso()),
                )
                self._add_history_tx(
                    req_id, actor["full_name"], actor["role"],
                    f"Зафіксовано видачу {fmt_money(amount_kop)} ({m})" + (f": {note.strip()}" if note.strip() else "")
                )
                self._commit()
            except Exception:
                self._rollback()
                raise
            return self.get_request(req_id)  # type: ignore[return-value]

    def add_refund(
        self, req_id: int, actor: dict[str, Any], amount_kop: int, note: str = "", date_str: str | None = None
    ) -> dict[str, Any]:
        with self.lock:
            self._begin()
            try:
                row = self.conn.execute("SELECT * FROM requests WHERE id=? AND NOT EXISTS (SELECT 1 FROM meta WHERE key='cancel:' || CAST(requests.id AS TEXT))", (req_id,)).fetchone()
                if not row:
                    raise ValueError("Заявку не знайдено.")
                if row["category"].startswith("Відшкодування"):
                    raise ValueError("Для операцій із чеками відкрийте сайт через /site.")
                paid_kop = int(
                    self.conn.execute("SELECT COALESCE(SUM(amount_kop), 0) FROM payments WHERE request_id=?", (req_id,)).fetchone()[0]
                )
                acc_kop = int(
                    self.conn.execute(
                        "SELECT COALESCE(SUM(amount_kop), 0) FROM reports WHERE request_id=? AND state='accepted'", (req_id,)
                    ).fetchone()[0]
                )
                pend_kop = int(
                    self.conn.execute(
                        "SELECT COALESCE(SUM(amount_kop), 0) FROM reports WHERE request_id=? AND state='pending'", (req_id,)
                    ).fetchone()[0]
                )
                ref_kop = int(
                    self.conn.execute("SELECT COALESCE(SUM(amount_kop), 0) FROM refunds WHERE request_id=?", (req_id,)).fetchone()[0]
                )
                avail_kop = paid_kop - acc_kop - ref_kop - pend_kop
                if avail_kop <= 0:
                    raise ValueError("За цією заявкою немає вільного залишку для повернення (перевірте звіти на перевірці).")
                if amount_kop <= 0 or amount_kop > avail_kop:
                    raise ValueError(f"Сума повернення має бути від 0,01 ₴ до {fmt_money(avail_kop)}.")
                d = date_str or today_kyiv()
                self.conn.execute(
                    "INSERT INTO refunds(request_id, amount_kop, date, note, created_by) VALUES(?, ?, ?, ?, ?)",
                    (req_id, amount_kop, d, note.strip(), actor["full_name"]),
                )
                self._add_history_tx(
                    req_id, actor["full_name"], actor["role"],
                    f"Повернено кошти {fmt_money(amount_kop)}" + (f": {note.strip()}" if note.strip() else "")
                )
                self._commit()
            except Exception:
                self._rollback()
                raise
            return self.get_request(req_id)  # type: ignore[return-value]

    def create_report(
        self,
        req_id: int,
        actor: dict[str, Any],
        amount_kop: int,
        note: str,
        files: list[dict[str, Any]],
        report_id: str | None = None,
    ) -> tuple[dict[str, Any], str]:
        rep_id = report_id or f"r_{uuid.uuid4().hex[:12]}"
        with self.lock:
            self._begin()
            try:
                row = self.conn.execute("SELECT * FROM requests WHERE id=? AND NOT EXISTS (SELECT 1 FROM meta WHERE key='cancel:' || CAST(requests.id AS TEXT))", (req_id,)).fetchone()
                if not row:
                    raise ValueError("Заявку не знайдено.")
                if row["category"].startswith("Відшкодування"):
                    raise ValueError("Для операцій із чеками відкрийте сайт через /site.")
                if actor["role"] == "foreman" and row["person_tg_id"] != actor["tg_id"]:
                    raise ValueError("Ви не є автором цієї заявки.")
                paid_kop = int(
                    self.conn.execute("SELECT COALESCE(SUM(amount_kop), 0) FROM payments WHERE request_id=?", (req_id,)).fetchone()[0]
                )
                acc_kop = int(
                    self.conn.execute(
                        "SELECT COALESCE(SUM(amount_kop), 0) FROM reports WHERE request_id=? AND state='accepted'", (req_id,)
                    ).fetchone()[0]
                )
                pend_kop = int(
                    self.conn.execute(
                        "SELECT COALESCE(SUM(amount_kop), 0) FROM reports WHERE request_id=? AND state='pending'", (req_id,)
                    ).fetchone()[0]
                )
                ref_kop = int(
                    self.conn.execute("SELECT COALESCE(SUM(amount_kop), 0) FROM refunds WHERE request_id=?", (req_id,)).fetchone()[0]
                )
                avail_kop = row["approved_kop"] - acc_kop - ref_kop - pend_kop
                if avail_kop <= 0:
                    raise ValueError("За цією заявкою зараз немає доступної суми для звітування.")
                if amount_kop <= 0 or amount_kop > avail_kop:
                    raise ValueError(f"Сума звіту має бути від 0,01 ₴ до {fmt_money(avail_kop)}.")
                now = now_utc_iso()
                self.conn.execute(
                    """INSERT INTO reports(id, request_id, amount_kop, date, note, state, review_at, comment, created_by)
                       VALUES(?, ?, ?, ?, ?, 'pending', NULL, '', ?)""",
                    (rep_id, req_id, amount_kop, now, note.strip(), actor["full_name"]),
                )
                for f in files:
                    self.conn.execute(
                        """INSERT INTO attachments(
                             request_id, report_id, tg_file_id, kind, orig_name,
                             local_path, mime_type, size_bytes, created_at
                           ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                        (
                            req_id, rep_id, f.get("tg_file_id", ""), f["kind"], f["orig_name"],
                            f.get("local_path", ""), f.get("mime_type", ""), int(f.get("size_bytes", 0)), now,
                        ),
                    )
                label = f"Подано звіт {fmt_money(amount_kop)}"
                if files:
                    label += f" ({len(files)} файлів)"
                self._add_history_tx(req_id, actor["full_name"], actor["role"], label)
                self._commit()
            except Exception:
                self._rollback()
                raise
            return self.get_request(req_id), rep_id  # type: ignore[return-value]

    def review_report(
        self, req_id: int, report_id: str, actor: dict[str, Any], accept: bool, comment: str = ""
    ) -> dict[str, Any]:
        c = (comment or "").strip()
        if not accept and not c:
            raise ValueError("Вкажіть причину повернення звіту.")
        with self.lock:
            self._begin()
            try:
                rep = self.conn.execute(
                    "SELECT * FROM reports WHERE id=? AND request_id=?", (report_id, req_id)
                ).fetchone()
                if not rep:
                    raise ValueError("Звіт не знайдено.")
                if rep["state"] != "pending":
                    raise ValueError("Цей звіт уже перевірено.")
                new_state = "accepted" if accept else "rejected"
                self.conn.execute(
                    "UPDATE reports SET state=?, review_at=?, comment=? WHERE id=?",
                    (new_state, now_utc_iso(), c, report_id),
                )
                action = (
                    f"{'Погоджено' if accept else 'Повернуто'} звіт {fmt_money(int(rep['amount_kop']))}"
                    + (f": {c}" if c else "")
                )
                self._add_history_tx(req_id, actor["full_name"], actor["role"], action)
                self._commit()
            except Exception:
                self._rollback()
                raise
            return self.get_request(req_id)  # type: ignore[return-value]
