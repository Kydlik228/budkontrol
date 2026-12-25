from __future__ import annotations

from backend import operations
from backend.domain import (
    fmt_date,
    fmt_qty,
    kop_to_float,
    line_amount_kop,
    make_csv_bytes,
    now_utc_iso,
    today_kyiv,
)
from backend.settings import (
    BACKUPS_DIR,
    BACKUP_KEEP_COUNT,
    ENGINEERS,
    STATUS_PLAIN,
)
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
import json
import os
import sqlite3


class ExportRepository:
    def build_snapshot(self, viewer=None, ids=None) -> dict[str, Any]:
        reqs = self.list_requests(None if viewer and viewer.get("tester") else viewer, ids, archive=True)
        projects = operations.projects(self, viewer or {})
        users = [viewer] if viewer else self.list_users(only_active=False)

        directory_map: dict[str, str] = {}
        for u in users:
            if u["engineer"] in ENGINEERS and u["full_name"].strip():
                directory_map[u["full_name"].strip()] = u["engineer"]
        for r in reqs:
            if r["engineer"] in ENGINEERS and r["person"].strip():
                directory_map.setdefault(r["person"].strip(), r["engineer"])
        directory = [{"name": k, "engineer": v} for k, v in directory_map.items()]

        out_reqs: list[dict[str, Any]] = []
        for r in sorted(reqs, key=lambda x: x["id"], reverse=True):
            req_obj: dict[str, Any] = {
                "id": int(r["id"]),
                "project": str(r["project"]),
                "person": str(r["person"]),
                "own": bool(viewer and viewer.get("tg_id") == r["person_tg_id"]),
                "title": str(r["title"]),
                "category": r["category"],
                "amount": kop_to_float(int(r["amount_kop"])),
                "approved": kop_to_float(int(r["approved_kop"])),
                "stage": r["stage"],
                "created": r["created_at"],
                "due": r["due_date"] or today_kyiv(),
                "note": r["note"] or "",
                "description": r["description"] or "",
                "executor": r["executor"] or "",
                "files": [a["orig_name"] for a in r["attachments"] if not a["report_id"]],
                "review": r["review_at"],
                "workItems": [
                    {
                        "title": str(w["title"]),
                        "unit": str(w["unit"]),
                        "quantity": float(w["quantity"]),
                        "price": kop_to_float(int(w["price_kop"])) if w["price_kop"] is not None else None,
                    }
                    for w in r["work_items"]
                ],
                "payments": [
                    {
                        "amount": kop_to_float(int(p["amount_kop"])),
                        "date": p["pay_date"] if len(p["pay_date"]) > 10 else p["pay_date"] + "T12:00:00Z",
                        "method": p["method"] or "Не вказано",
                        "note": p["note"] or "",
                    }
                    for p in r["payments"]
                ],
                "reports": [
                    {
                        "id": str(rep["id"]),
                        "amount": kop_to_float(int(rep["amount_kop"])),
                        "date": rep["date"],
                        "note": rep["note"] or "",
                        "state": rep["state"],
                        "review": rep["review_at"],
                        "comment": rep["comment"] or "",
                        "files": [a["orig_name"] for a in rep["files"]],
                    }
                    for rep in r["reports"]
                ],
                "refunds": [
                    {
                        "amount": kop_to_float(int(rf["amount_kop"])),
                        "date": rf["date"] if len(rf["date"]) > 10 else rf["date"] + "T12:00:00Z",
                        "note": rf["note"] or "",
                    }
                    for rf in r["refunds"]
                ],
                "history": [
                    {
                        "date": h["date"],
                        "actor": str(h["actor"]),
                        "role": str(h["role"]),
                        "action": str(h["action"]),
                    }
                    for h in r["history"]
                ],
            }
            if r["engineer"] in ENGINEERS:
                req_obj["engineer"] = r["engineer"]
            if r["unit"]:
                req_obj["unit"] = r["unit"]
            if r["quantity"] is not None:
                req_obj["quantity"] = float(r["quantity"])
            operations.enrich(self, req_obj)
            out_reqs.append(req_obj)

        return {
            "format": "budkontrol-demo-backup",
            "version": 1,
            "createdAt": now_utc_iso(),
            "requests": out_reqs,
            "directory": directory,
            "projects": projects,
        }

    def backup_to_disk(self) -> tuple[Path, Path]:
        BACKUPS_DIR.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        json_path = BACKUPS_DIR / f"budkontrol-backup-{stamp}.json"
        db_bak_path = BACKUPS_DIR / f"budkontrol-{stamp}.db"
        snap = self.build_snapshot()

        tmp_json = json_path.with_suffix(".json.tmp")
        tmp_json.write_text(json.dumps(snap, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp_json, json_path)

        tmp_db = db_bak_path.with_suffix(".db.tmp")
        tmp_db.unlink(missing_ok=True)
        with self.lock:
            dest = sqlite3.connect(str(tmp_db))
            try:
                self.conn.backup(dest)
            finally:
                dest.close()
        os.replace(tmp_db, db_bak_path)

        # Ротація старих копій
        for pattern in ("budkontrol-backup-*.json", "budkontrol-*.db"):
            files = sorted(BACKUPS_DIR.glob(pattern))
            for old in files[:-BACKUP_KEEP_COUNT]:
                try:
                    old.unlink()
                except OSError:
                    pass
        return json_path, db_bak_path

    # -- CSV-експорти -------------------------------------------------------

    def build_register_csv(self, user: dict[str, Any] | None = None) -> bytes:
        reqs = self.list_requests(user)
        header = [
            "№ заявки", "Головний інженер", "Прораб", "Виконавець", "Назва об’єкта",
            "Дата заявки", "Позиції робіт", "Сума заявки", "Погоджено", "Отримав",
            "Дата останньої видачі", "Треба отримати", "Відзвітував",
            "Дата погодження останнього звіту", "Повернено", "Треба відзвітувати",
            "Статус", "Коментар ПТО",
        ]
        rows: list[list[Any]] = [header]
        for r in reqs:
            last_pay = fmt_date(r["payments"][-1]["pay_date"]) if r["payments"] else ""
            accepted = [x for x in r["reports"] if x["state"] == "accepted"]
            last_rep = fmt_date(accepted[-1]["review_at"]) if accepted else ""
            works_str = " | ".join(
                f"{w['title']} ({fmt_qty(w['quantity'])} {w['unit']}"
                + (f" × {kop_to_float(w['price_kop']):.2f}" if w["price_kop"] is not None else "")
                + ")"
                for w in r["work_items"]
            )
            rows.append([
                r["id"],
                r["engineer"] or "Не призначено",
                r["person"],
                r["executor"],
                r["project"],
                fmt_date(r["created_at"]),
                works_str,
                f"{kop_to_float(r['amount_kop']):.2f}".replace(".", ","),
                f"{kop_to_float(r['approved_kop']):.2f}".replace(".", ","),
                f"{kop_to_float(r['paid_kop']):.2f}".replace(".", ","),
                last_pay,
                f"{kop_to_float(r['due_kop']):.2f}".replace(".", ",") if r["stage"] == "approved" else "",
                f"{kop_to_float(r['reported_kop']):.2f}".replace(".", ","),
                last_rep,
                f"{kop_to_float(r['refunded_kop']):.2f}".replace(".", ","),
                f"{kop_to_float(r['outstanding_kop']):.2f}".replace(".", ","),
                STATUS_PLAIN[r["status"]],
                r["note"],
            ])
        return make_csv_bytes(rows)

    def build_works_csv(self, user: dict[str, Any] | None = None) -> bytes:
        reqs = self.list_requests(user)
        rows: list[list[Any]] = [[
            "№ заявки", "Об’єкт", "Інженер", "Прораб", "№ позиції",
            "Назва роботи", "Од. виміру", "Кількість", "Ціна за од.", "Сума",
        ]]
        for r in reqs:
            for w in r["work_items"]:
                amt = line_amount_kop(w["quantity"], w["price_kop"])
                rows.append([
                    r["id"], r["project"], r["engineer"] or "Не призначено", r["person"],
                    w["pos"], w["title"], w["unit"],
                    str(w["quantity"]).replace(".", ","),
                    f"{kop_to_float(w['price_kop']):.2f}".replace(".", ",") if w["price_kop"] is not None else "",
                    f"{kop_to_float(amt):.2f}".replace(".", ",") if amt is not None else "",
                ])
        return make_csv_bytes(rows)

    def build_operations_csv(self, kind: str, user: dict[str, Any] | None = None) -> bytes:
        reqs = self.list_requests(user)
        if kind == "issued":
            rows: list[list[Any]] = [["Дата", "№ заявки", "Інженер", "Прораб", "Об’єкт", "Сума", "Спосіб", "Примітка", "Залишок до видачі"]]
            for r in reqs:
                for p in r["payments"]:
                    rows.append([
                        fmt_date(p["pay_date"]), r["id"], r["engineer"] or "Не призначено", r["person"],
                        r["project"], f"{kop_to_float(p['amount_kop']):.2f}".replace(".", ","),
                        p["method"], p["note"], f"{kop_to_float(r['due_kop']):.2f}".replace(".", ","),
                    ])
            return make_csv_bytes(rows)
        if kind == "reported":
            rows = [["Дата звіту", "№ заявки", "Інженер", "Прораб", "Об’єкт", "Сума", "Статус", "Коментар", "Примітка ПТО", "Дата погодження", "Файли"]]
            state_ua = {"pending": "На перевірці", "accepted": "Погоджено", "rejected": "Повернуто"}
            for r in reqs:
                for rep in r["reports"]:
                    rows.append([
                        fmt_date(rep["date"]), r["id"], r["engineer"] or "Не призначено", r["person"],
                        r["project"], f"{kop_to_float(rep['amount_kop']):.2f}".replace(".", ","),
                        state_ua[rep["state"]], rep["note"], rep["comment"],
                        fmt_date(rep["review_at"]), " | ".join(a["orig_name"] for a in rep["files"]),
                    ])
            return make_csv_bytes(rows)
        rows = [["Дата", "№ заявки", "Інженер", "Прораб", "Об’єкт", "Сума повернення", "Примітка"]]
        for r in reqs:
            for rf in r["refunds"]:
                rows.append([
                    fmt_date(rf["date"]), r["id"], r["engineer"] or "Не призначено", r["person"],
                    r["project"], f"{kop_to_float(rf['amount_kop']):.2f}".replace(".", ","), rf["note"],
                ])
        return make_csv_bytes(rows)
