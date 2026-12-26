"""Опис старих роутів заявок для /docs."""
from app.core.openapi import json_body, object_schema

_PROJECT = "Назва об’єкта з GET /api/projects"

CREATE = json_body(
    {
        **object_schema({
            "object_name": ("string", "Назва об’єкта точно як у GET /api/projects"),
            "executor": ("string", "Хто виконує роботи"),
            "description": ("string", "Пояснення, необов’язково"),
            "due_date": ("string", "Бажана дата, РРРР-ММ-ДД. Без неї буде сьогодні"),
            "items": ("string", "Короткий варіант: назва роботи одним рядком, разом з amount"),
            "amount": ("number", "Короткий варіант: сума, грн"),
            "work_items": ("array", "Повний варіант: список робіт із title, unit, quantity, price. Замінює items і amount"),
            "edit_id": ("integer", "Номер повернутої заявки, щоб подати її повторно. Об’єкт і дату змінювати не можна"),
        }, ("object_name",)),
    },
    {
        "items": ("Кілька робіт", "", {
            "object_name": _PROJECT, "executor": "ФОП Петренко", "due_date": "2027-01-15",
            "work_items": [{"title": "Штукатурка стін", "unit": "м²", "quantity": 120, "price": 180}],
        }),
        "short": ("Одна робота з готовою сумою", "", {
            "object_name": _PROJECT, "executor": "ФОП Петренко", "items": "Штукатурка стін", "amount": 21600,
        }),
        "resubmit": ("Подати повернуту заявку повторно", "", {
            "edit_id": 1, "object_name": _PROJECT, "executor": "ФОП Петренко", "due_date": "2027-01-15",
            "work_items": [{"title": "Штукатурка стін", "unit": "м²", "quantity": 100, "price": 180}],
        }),
    },
)

ACTION = json_body(
    object_schema({
        "action": ("string", "staff: змінити роль, команду або ПІБ працівника"),
        "id": ("integer", "Номер працівника: staff[].id з GET /api/office"),
        "newRole": ("string", (
            "Нова роль: foreman, pto, accountant, manager, engineerS, engineerO. "
            "blocked: закрити доступ. keep: лишити роль і змінити лише ПІБ"
        )),
        "engineer": ("string", "Команда виконроба: Саша або Олег. Для інших ролей не потрібно"),
        "newName": ("string", "Нове ПІБ, необов’язково. Тоді потрібен і oldName"),
        "oldRole": ("string", "Теперішня роль (staff[].role). Якщо вона вже інша, зміну буде відхилено"),
        "oldEngineer": ("string", "Теперішня команда (staff[].engineer), може бути порожня"),
        "oldName": ("string", "Теперішнє ПІБ (staff[].name)"),
    }, ("action",)),
    {
        "role": ("Змінити роль", "", {
            "action": "staff", "id": 1, "newRole": "foreman", "engineer": "Саша", "oldRole": "pto", "oldEngineer": "",
        }),
        "name": ("Змінити лише ПІБ", "", {
            "action": "staff", "id": 1, "newRole": "keep", "newName": "Іваненко Іван", "oldName": "Іваненко І.",
            "oldRole": "foreman", "oldEngineer": "Саша",
        }),
        "block": ("Закрити доступ", "", {
            "action": "staff", "id": 1, "newRole": "blocked", "oldRole": "foreman", "oldEngineer": "Саша",
        }),
    },
)
