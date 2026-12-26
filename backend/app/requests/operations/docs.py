"""Опис POST /api/operation для /docs: поля та готовий приклад для кожної дії."""
from __future__ import annotations

from typing import Any

from app.core.openapi import json_body

# Найменше справжнє зображення (1×1), щоб приклади з фото можна було виконати без змін.
_PHOTO = {
    "name": "чек.png",
    "data": "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==",
}
_WORK = {"title": "Штукатурка стін", "unit": "м²", "quantity": 120, "price": 180}
_TARGET = {"id": 1, "version": 0}
_REPORT_ID = "id звіту з GET /api/office"
_PROJECT = "Назва об’єкта з GET /api/projects"

DESCRIPTION = """
Один роут для всіх дій із заявкою. Що саме зробити, вказує поле `action`.

**Як користуватися:**
1. Натисніть **Try it out** і у списку **Examples** оберіть дію: поля заповняться самі.
2. Для нової заявки візьміть назву об’єкта з **GET /api/projects**.
3. Для решти дій відкрийте **GET /api/office**, знайдіть заявку й перепишіть її `id` та `version`.
4. Натисніть **Execute**. У відповіді буде `id` заявки.

`version` змінюється після **кожної** дії, тому щоразу беріть її заново. Відповідь 409 саме про це.

**Порядок для заявки на роботи**

| Крок | `action` | Хто | Що далі |
|---|---|---|---|
| 1 | `new` | Прораб | Заявка чекає на ПТО |
| 2 | `approve` або `return` | ПТО | Погоджено → оплата. Повернуто → прораб виправляє через `edit` |
| 3 | `pay` | Бухгалтер | Можна частинами |
| 4 | `report` | Прораб | Звіт чекає на ПТО. Можна частинами |
| 5 | `acceptReport` або `rejectReport` | ПТО | Прийнято → 1С. Відхилено → прораб подає новий `report` |
| 6 | `refund` | Бухгалтер | Лише якщо прораб повертає невикористані гроші |
| 7 | `post1c` | Бухгалтер | Звіт проведено |

**Порядок для відшкодування за чеками:** `newReceipt` → `approve` на повну суму → `pay` і `post1c`
з `reportId: "receipt"`. Окремий звіт не потрібен: чеки вже є звітом.

Адміністратор може виконувати дії ПТО та бухгалтера, але не подає заявок і звітів за прораба.
"""

_FIELDS: dict[str, dict[str, Any]] = {
    "action": {"type": "string", "description": "Яку дію виконати. Обов’язкове завжди"},
    "id": {"type": "integer", "description": "Номер заявки. Для всіх дій, крім new і newReceipt"},
    "version": {
        "type": "integer",
        "description": "Свіжа версія цієї заявки з GET /api/office. Для всіх дій, крім new і newReceipt",
    },
    "clientId": {
        "type": "string",
        "description": (
            "Лише new і newReceipt: будь-який ваш код до 80 символів. Для кожної нової заявки інший. "
            "Якщо надіслати той самий двічі, другу заявку не буде створено (у відповіді duplicate: true)"
        ),
    },
    "project": {"type": "string", "description": "Назва об’єкта точно як у GET /api/projects"},
    "executor": {"type": "string", "description": "Хто виконує роботи: людина або компанія"},
    "due": {"type": "string", "description": "Бажана дата, РРРР-ММ-ДД"},
    "description": {"type": "string", "description": "Пояснення, необов’язково"},
    "workItems": {
        "type": "array", "description": "Від 1 до 15 робіт. Сума заявки рахується сама: кількість × ціна",
        "items": {"type": "object", "properties": {
            "title": {"type": "string", "description": "Назва роботи"},
            "unit": {"type": "string", "description": "Одиниця: м², шт, послуга"},
            "quantity": {"type": "number", "description": "Кількість, більша за 0"},
            "price": {"type": "number", "description": "Ціна за одиницю, грн"},
        }},
    },
    "receiptType": {
        "type": "string", "description": "Категорія чеків: materials (матеріали), car (заправка авто), generator",
    },
    "receiptItems": {
        "type": "array", "description": "Від 1 до 15 чеків, у кожного власне фото",
        "items": {"type": "object", "properties": {
            "amount": {"type": "number", "description": "Сума чека, грн"},
            "note": {"type": "string", "description": "Що купили, необов’язково"},
            "fileIndex": {"type": "integer", "description": "Нове фото: його місце в _uploads, рахуючи від 0"},
            "photoKey": {"type": "string", "description": "Збережене фото: attachments[].key (для editReceipt)"},
        }},
    },
    "_uploads": {
        "type": "array",
        "description": "Файли для new, newReceipt, edit, editReceipt, report. До 15, кожен до 8 МБ, разом до 30 МБ",
        "items": {"type": "object", "properties": {
            "name": {"type": "string", "description": "Назва файлу"},
            "data": {"type": "string", "description": "Вміст файлу в base64"},
        }},
    },
    "removePhotos": {
        "type": "array", "items": {"type": "string"}, "description": "Лише edit: attachments[].key фото, які прибрати",
    },
    "amount": {"type": "number", "description": "Сума, грн. Не більша за доступний залишок"},
    "date": {"type": "string", "description": "Дата операції, РРРР-ММ-ДД. Для pay і refund не пізніше сьогодні"},
    "method": {"type": "string", "description": "Лише pay: Безготівково, Готівка або Не вказано"},
    "note": {"type": "string", "description": "Коментар. Для return, rejectReport і refund обов’язковий"},
    "workFlags": {
        "type": "array", "items": {"type": "integer"},
        "description": "approve і return, необов’язково: номери рядків робіт із зауваженнями, від 1. Тоді потрібен note",
    },
    "reportId": {
        "type": "string", "description": "id звіту: requests[].reports[].id. Для заявки з чеками в post1c: receipt",
    },
    "reason": {"type": "string", "description": "Причина зміни. Для ptoEdit, editReport і transferReport обов’язкова"},
    "reference": {"type": "string", "description": "Номер документа 1С. Немає номера: напишіть «нема»"},
    "correctionId": {"type": "string", "description": "Лише correct1c: requests[].corrections[].id"},
    "targets": {
        "type": "array", "description": "Лише transferReport: до 10 заявок. Разом рівно сума розписки",
        "items": {"type": "object", "properties": {
            "id": {"type": "integer", "description": "Номер заявки, на яку переносимо"},
            "version": {"type": "integer", "description": "Її свіжа version"},
            "amount": {"type": "number", "description": "Яку частину перенести, грн"},
        }},
    },
    "crossForeman": {"type": "boolean", "description": "transferReport: true, якщо цільова заявка іншого прораба"},
    "approved": {"type": "number", "description": "ptoEdit для вже погодженої заявки на роботи: погоджена сума, грн"},
    "person": {"type": "string", "description": "ptoEdit, необов’язково: ПІБ прораба, якому передати заявку"},
    "created": {"type": "string", "description": "ptoEdit, необов’язково: дата подання, РРРР-ММ-ДД"},
    "receipts": {
        "type": "array", "items": {"type": "object"},
        "description": "ptoEdit для чеків: amount і note кожного чека, у тому ж порядку та кількості",
    },
    "confirmed": {"type": "boolean", "description": "Лише cancelRequest: true, підтвердження видалення"},
}

_EXAMPLES: dict[str, tuple[str, str, dict[str, Any]]] = {
    "new": ("Прораб: подати заявку на роботи", "Перший крок. Далі ПТО виконує approve.", {
        "action": "new", "clientId": "заявка-1", "project": _PROJECT, "executor": "ФОП Петренко",
        "due": "2027-01-15", "description": "Другий поверх", "workItems": [_WORK],
    }),
    "newReceipt": ("Прораб: подати чеки на відшкодування", "Приклад уже містить маленьке тестове фото.", {
        "action": "newReceipt", "clientId": "чеки-1", "project": _PROJECT, "receiptType": "materials",
        "due": "2027-01-15", "description": "", "receiptItems": [{"amount": 450.5, "note": "Цемент", "fileIndex": 0}],
        "_uploads": [_PHOTO],
    }),
    "edit": ("Прораб: виправити заявку на роботи", (
        "Доки ПТО не погодив або після return. Надсилайте всі поля, а не лише змінені."
    ), {
        "action": "edit", **_TARGET, "project": _PROJECT, "executor": "ФОП Петренко", "due": "2027-01-15",
        "description": "Другий поверх", "workItems": [{**_WORK, "quantity": 100}],
    }),
    "editReceipt": ("Прораб: виправити заявку з чеками", "Категорію змінити не можна.", {
        "action": "editReceipt", **_TARGET, "project": _PROJECT, "due": "2027-01-15", "description": "",
        "receiptItems": [{"amount": 400, "note": "Цемент", "photoKey": "attachments[].key з GET /api/office"}],
    }),
    "approve": ("ПТО: погодити", "Не більше суми заявки, а для чеків рівно їхня сума. Далі pay.", {
        "action": "approve", **_TARGET, "amount": 21600, "note": "",
    }),
    "return": ("ПТО: повернути прорабу на доопрацювання", "note обов’язковий. Далі прораб виконує edit.", {
        "action": "return", **_TARGET, "note": "Уточніть площу", "workFlags": [1],
    }),
    "pay": ("Бухгалтер: внести оплату", "Лише для погодженої заявки. Далі прораб виконує report.", {
        "action": "pay", **_TARGET, "amount": 21600, "date": "2026-12-26", "method": "Безготівково", "note": "",
    }),
    "report": ("Прораб: відзвітувати", "Для погодженої заявки на роботи. Далі ПТО виконує acceptReport.", {
        "action": "report", **_TARGET, "amount": 21600, "note": "Роботи виконано", "_uploads": [_PHOTO],
    }),
    "acceptReport": ("ПТО: прийняти звіт", "Далі бухгалтер виконує post1c.", {
        "action": "acceptReport", **_TARGET, "reportId": _REPORT_ID, "note": "",
    }),
    "rejectReport": ("ПТО: повернути звіт", "note обов’язковий. Далі прораб подає новий report.", {
        "action": "rejectReport", **_TARGET, "reportId": _REPORT_ID, "note": "Немає підпису на розписці",
    }),
    "refund": ("Бухгалтер: прийняти повернення залишку", "Прораб віддав невикористані гроші. note обов’язковий.", {
        "action": "refund", **_TARGET, "amount": 600, "date": "2026-12-26", "note": "Залишок готівкою",
    }),
    "post1c": ("Бухгалтер: провести в 1С", "Для прийнятого звіту. Для заявки з чеками reportId: receipt.", {
        "action": "post1c", **_TARGET, "reportId": _REPORT_ID, "reference": "00012",
    }),
    "correct1c": ("Бухгалтер: підтвердити коригування в 1С", (
        "Коригування з’являється, коли ПТО змінив уже погоджену заявку або прийнятий звіт."
    ), {
        "action": "correct1c", **_TARGET, "correctionId": "id коригування з GET /api/office", "reference": "00013",
    }),
    "ptoEdit": ("ПТО: виправити будь-яку заявку", (
        "Також погоджену, тоді вкажіть і approved. Надсилайте всі поля. Без person прораб не зміниться."
    ), {
        "action": "ptoEdit", **_TARGET, "reason": "Помилка в кількості", "project": _PROJECT,
        "executor": "ФОП Петренко", "due": "2027-01-15", "description": "", "note": "", "workItems": [_WORK],
        "approved": 21600,
    }),
    "editReport": ("ПТО: виправити звіт", "Замінює суму, дату й коментар звіту.", {
        "action": "editReport", **_TARGET, "reportId": _REPORT_ID, "amount": 20000, "date": "2026-12-26",
        "note": "Роботи виконано", "reason": "Помилка в сумі",
    }),
    "transferReport": ("ПТО: перенести звіт на інші заявки", "Сума частин має точно дорівнювати сумі звіту.", {
        "action": "transferReport", **_TARGET, "reportId": _REPORT_ID, "reason": "Подано не до тієї заявки",
        "targets": [{"id": 2, "version": 0, "amount": 21600}], "crossForeman": False,
    }),
    "cancelRequest": ("Видалити в кошик", "Прораб: власну, доки не погоджено. ПТО та адміністратор: будь-яку.", {
        "action": "cancelRequest", **_TARGET, "confirmed": True,
    }),
    "restoreRequest": ("Відновити з кошика", "Доки не минув строк restoreUntil із GET /api/office.", {
        "action": "restoreRequest", **_TARGET,
    }),
}

BODY = json_body({"type": "object", "required": ["action"], "properties": _FIELDS}, _EXAMPLES)
BODY["requestBody"]["content"]["application/json"]["schema"]["properties"]["action"]["enum"] = list(_EXAMPLES)
