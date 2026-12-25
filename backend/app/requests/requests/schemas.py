from __future__ import annotations

from typing import Any

from pydantic import BaseModel

from app.common.constants import STATUS_LABELS
from app.common.money import kop_to_float, to_kop
from app.requests.requests.utils import format_work_items
from app.users.users.schemas import UserOut


class WorkItemIn(BaseModel):
    title: str
    unit: str
    quantity: float
    price_kop: int


class RequestCreate(BaseModel):
    project: str
    executor: str
    description: str
    due_date: str | None
    work_items: list[WorkItemIn]
    edit_id: int | None = None

    @classmethod
    def from_body(cls, body: dict[str, Any]) -> RequestCreate:
        """Приймає позиції робіт або старий формат з одним описом і сумою."""
        items = []
        raw_items = body.get("work_items")
        if isinstance(raw_items, list) and raw_items:
            for raw in raw_items:
                title = str(raw.get("title") or "").strip()
                quantity = float(raw.get("quantity") or 1)
                if not 0 < quantity <= 10**8 or not title:
                    raise ValueError("Кожна позиція має містити назву та додатну кількість.")
                items.append(WorkItemIn(
                    title=title, unit=str(raw.get("unit") or "послуга").strip(),
                    quantity=quantity, price_kop=to_kop(raw.get("price", 0)),
                ))
        else:
            title = str(body.get("items") or body.get("title") or "").strip()
            amount_kop = to_kop(body.get("amount", 0))
            if not title or amount_kop <= 0:
                raise ValueError("Потрібні поля object_name, items та додатна amount.")
            items.append(WorkItemIn(title=title, unit="послуга", quantity=1.0, price_kop=amount_kop))
        project = str(body.get("object_name") or body.get("project") or "").strip()
        if not project:
            raise ValueError("Потрібне поле object_name (назва об’єкта).")
        return cls(
            project=project,
            executor=str(body.get("executor") or "").strip(),
            description=str(body.get("description") or "").strip(),
            due_date=str(body.get("due_date") or "").strip() or None,
            work_items=items,
            edit_id=int(body["edit_id"]) if body.get("edit_id") else None,
        )

    def items_as_dicts(self) -> list[dict[str, Any]]:
        return [item.model_dump() for item in self.work_items]


class WorkItemOut(BaseModel):
    pos: int
    title: str
    unit: str
    quantity: float
    price: float | None


class RequestOut(BaseModel):
    id: int
    number: str
    engineer: str
    foreman: str
    foreman_tg_id: int | None
    executor: str
    object_name: str
    req_date: str
    due_date: str
    items: str
    title: str
    category: str
    description: str
    amount: float
    approved_amount: float
    paid_amount: float
    remaining_amount: float
    outstanding_amount: float
    reported_amount: float
    pending_report_amount: float
    return_amount: float
    stage: str
    status: str
    status_label: str
    pto_comment: str
    work_items: list[WorkItemOut]

    @classmethod
    def from_request(cls, r: dict[str, Any]) -> RequestOut:
        return cls(
            id=r["id"],
            number=f"№{r['id']}",
            engineer=r["engineer"] or "",
            foreman=r["person"] or "",
            foreman_tg_id=r["person_tg_id"],
            executor=r["executor"] or "",
            object_name=r["project"] or "",
            req_date=(r["created_at"] or "")[:10],
            due_date=r["due_date"] or "",
            items=format_work_items(r["work_items"], r["title"]),
            title=r["title"] or "",
            category=r["category"] or "Роботи",
            description=r["description"] or "",
            amount=kop_to_float(r["amount_kop"]),
            approved_amount=kop_to_float(r["approved_kop"]),
            paid_amount=kop_to_float(r["paid_kop"]),
            remaining_amount=kop_to_float(max(0, r["due_kop"])),
            outstanding_amount=kop_to_float(r["outstanding_kop"]),
            reported_amount=kop_to_float(r["reported_kop"]),
            pending_report_amount=kop_to_float(r["pending_kop"]),
            return_amount=kop_to_float(r["refunded_kop"]),
            stage=r["stage"],
            status=r["status"],
            status_label=STATUS_LABELS.get(r["status"], r["status"]),
            pto_comment=r["note"] or "",
            work_items=[
                WorkItemOut(
                    pos=item["pos"], title=item["title"], unit=item["unit"], quantity=item["quantity"],
                    price=kop_to_float(item["price_kop"]) if item["price_kop"] is not None else None,
                )
                for item in r["work_items"]
            ],
        )


class RequestListOut(BaseModel):
    user: UserOut
    items: list[RequestOut]


class RequestCreatedOut(BaseModel):
    ok: bool = True
    id: int
    number: str
    item: RequestOut


class RequestIdOut(BaseModel):
    id: int
