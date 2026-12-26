"""Поля форм: роботи, чеки, об’єкт, зауваження ВТВ."""
from __future__ import annotations

from typing import Any

from app.common.constants import BOTH_TEAMS, WORK_LIMIT
from app.common.errors import AppError
from app.common.money import kop_to_float
from app.requests.operations.rules.context import RulesContext
from app.requests.operations.rules.validation import (
    MAX_AMOUNT_KOP,
    RECEIPT_TYPES,
    as_dict,
    clean_amount,
    clean_date,
    clean_text,
    is_int,
    is_number,
    receipt_label,
    round_half_up,
    to_cents,
)

MAX_QUANTITY = 100_000_000


def check_works(items: Any) -> dict[str, Any]:
    """Перевіряє рядки робіт і рахує суму та назву заявки."""
    if not isinstance(items, list) or not 1 <= len(items) <= WORK_LIMIT:
        raise AppError("Додайте від 1 до 15 робіт.")
    total = 0
    works = []
    for item in map(as_dict, items):
        title = clean_text(item.get("title"), 160, required=True)
        unit = clean_text(item.get("unit"), 30, required=True)
        price = to_cents(item.get("price"))
        quantity = item.get("quantity")
        if not is_number(quantity) or not 0 < quantity <= MAX_QUANTITY:
            raise AppError("Некоректна кількість.")
        value = round_half_up(quantity * price)
        if value > MAX_AMOUNT_KOP:
            raise AppError("Перевірте суму робіт.")
        total += value
        works.append({"title": title, "unit": unit, "quantity": quantity, "price": kop_to_float(price)})
    if not 0 < total <= MAX_AMOUNT_KOP:
        raise AppError("Загальна сума має бути більшою за нуль і не перевищувати 1 млрд грн.")
    first, single = works[0], len(works) == 1
    return {
        "workItems": works,
        "amount": kop_to_float(total),
        "title": first["title"] if single else f"{first['title']} (+ ще {len(works) - 1})",
        "unit": first["unit"] if single else "",
        "quantity": first["quantity"] if single else None,
    }


def _check_project(ctx: RulesContext, previous: dict[str, Any] | None) -> str:
    name = clean_text(ctx.payload.get("project"), 160, required=True)
    project = next((x for x in ctx.projects if x["name"] == name), None)
    kept = previous is not None and previous["project"] == name
    if not project or not (project["engineer"] in (ctx.actor.engineer, BOTH_TEAMS) or kept):
        raise AppError("Оберіть об’єкт, закріплений за вашим головним інженером.")
    return name


def work_request_fields(ctx: RulesContext, previous: dict[str, Any] | None = None) -> dict[str, Any]:
    """Поля заявки на роботи. previous: заявка, яку редагують."""
    payload = ctx.payload
    project = _check_project(ctx, previous)
    return {
        **check_works(payload.get("workItems")),
        "project": project,
        "executor": clean_text(payload.get("executor"), 100, required=True),
        "description": clean_text(payload.get("description"), 2000),
        "due": clean_date(payload.get("due")),
        "category": "Роботи",
        "engineer": ctx.actor.engineer,
    }


def _check_receipt_type(payload: dict[str, Any], previous: dict[str, Any] | None) -> str | None:
    if previous is None:
        receipt_type = payload.get("receiptType")
    else:
        receipt_type = previous.get("receiptType") or None
        if "receiptType" in payload and payload["receiptType"] != receipt_type:
            raise AppError("Категорію поданої заявки не можна змінювати.")
        if receipt_type is None:
            return None  # Стара заявка без категорії.
    if not isinstance(receipt_type, str) or receipt_type not in RECEIPT_TYPES:
        raise AppError("Оберіть категорію відшкодування: матеріали, заправлення авто або генератор.")
    return receipt_type


def _check_receipts(ctx: RulesContext, previous: dict[str, Any] | None) -> tuple[list[dict[str, Any]], int]:
    """Кожен чек має власне фото: нове або вже збережене в заявці."""
    items = ctx.payload.get("receiptItems")
    if not isinstance(items, list) or not 1 <= len(items) <= WORK_LIMIT:
        raise AppError("Додайте від 1 до 15 чеків.")
    saved = {x["photo"]["key"]: x["photo"] for x in (previous or {}).get("receipts") or []}
    used_files: set[int] = set()
    seen_photos: set[str] = set()
    receipts = []
    total = 0
    for number, item in enumerate(map(as_dict, items), 1):
        amount = clean_amount(item.get("amount"), MAX_AMOUNT_KOP)
        total += to_cents(amount)
        index, key = item.get("fileIndex"), item.get("photoKey")
        photo = None
        if is_int(index) and 0 <= index < len(ctx.uploads):
            if index in used_files:
                raise AppError("Кожен чек повинен мати окреме фото.")
            used_files.add(index)
            photo = ctx.uploads[index]
        elif isinstance(key, str):
            photo = saved.get(key)
        if not photo or not photo.get("imageType"):
            raise AppError(f"Додайте фото чека №{number}.")
        identity = photo.get("digest") or photo["key"]
        if identity in seen_photos:
            raise AppError("Одне фото не можна додати до двох чеків.")
        seen_photos.add(identity)
        receipts.append({"amount": amount, "note": clean_text(item.get("note"), 160), "photo": photo})
    if len(used_files) != len(ctx.uploads) or total > MAX_AMOUNT_KOP:
        raise AppError("Перевірте фото та підсумкову суму.")
    return receipts, total


def receipt_request_fields(ctx: RulesContext, previous: dict[str, Any] | None = None) -> dict[str, Any]:
    """Поля заявки на відшкодування за чеками."""
    payload = ctx.payload
    receipt_type = _check_receipt_type(payload, previous)
    project = _check_project(ctx, previous)
    receipts, total = _check_receipts(ctx, previous)
    label = receipt_label(receipt_type)
    return {
        "kind": "receipt",
        "receiptType": receipt_type,
        "category": label,
        "title": label,
        "project": project,
        "engineer": ctx.actor.engineer,
        "executor": "",
        "description": clean_text(payload.get("description"), 2000),
        "due": clean_date(payload.get("due")),
        "amount": kop_to_float(total),
        "receipts": receipts,
        "workItems": [],
        "unit": "",
        "quantity": None,
        "files": [x["photo"]["name"] for x in receipts],
        "attachments": [x["photo"] for x in receipts],
    }


def _work_titles(record: dict[str, Any]) -> list[str]:
    if record.get("kind") == "receipt":
        return []
    if record.get("workItems"):
        return [item["title"] for item in record["workItems"]]
    return [record["title"]] if record.get("title") else []


def apply_work_flags(record: dict[str, Any], payload: dict[str, Any], note: str) -> str:
    """Зберігає позначені ВТВ рядки робіт і повертає текст для історії."""
    flags = payload.get("workFlags", [])
    titles = _work_titles(record)
    if (
        not isinstance(flags, list) or len(flags) > WORK_LIMIT
        or any(not is_int(x) or not 1 <= x <= len(titles) for x in flags) or len(set(flags)) != len(flags)
    ):
        raise AppError("Позначте лише наявні рядки робіт.")
    if flags and not note:
        raise AppError("Додайте коментар ВТВ до позначених робіт.")
    record["workFlags"] = sorted(flags)
    if not flags:
        return ""
    return " · Зауваження до рядків: " + "; ".join(f"№{x} {titles[x - 1]}" for x in record["workFlags"])
