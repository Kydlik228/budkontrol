"""Тексти й налаштування сторінки /docs (Swagger), спільні для всіх розділів."""
from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from fastapi import FastAPI
from pydantic import BaseModel, Field

LOGIN = "1. Вхід"
ACCOUNT = "2. Безпека мого акаунта"
STAFF = "3. Працівники"
OFFICE = "4. Кабінет"
PROJECTS = "5. Об’єкти"
REQUESTS = "6. Заявки"
SERVICE = "7. Службове"

DESCRIPTION = """
## З чого почати

1. Відкрийте **POST /api/login**, натисніть **Try it out**, впишіть логін і пароль, натисніть **Execute**.
2. Подивіться на відповідь:
   - є `token` → вхід завершено, переходьте до пункту 3;
   - є `step` і `ticket` → потрібен ще один крок. Який саме роут відкрити, показує таблиця в розділі «1. Вхід».
3. Скопіюйте `token` (без лапок), натисніть **Authorize** угорі сторінки, вставте його в поле **X-Web-Session**
   і натисніть **Authorize**. Після цього працюють усі роути із замком.
4. Перевірте себе: **GET /api/me** покаже, хто ви і яка у вас роль.

Що означає кожне поле, написано в таблиці **«Що вписати»** всередині роута.

Логіна ще немає? Першого адміністратора створює команда в папці `backend`:
`poetry run python -m app.scripts.create_admin`. Решту працівників він додає через **POST /api/staff**.

## Словник

| Слово | Що це |
|---|---|
| `token` | Перепустка в кабінет. Діє 8 годин. Вставляється в **Authorize** |
| `ticket` | Тимчасовий номерок між кроками входу: сервер за ним пам’ятає, що пароль ви вже ввели. Береться з попередньої відповіді, у кабінет не пускає, для Authorize не підходить |
| `code` | 6 цифр із Google Authenticator або резервний код |
| `device` | Ключ запам’ятованого пристрою: 30 днів вхід без коду |
| `id` | Номер заявки або працівника |
| `version` | Відбиток поточного стану заявки. Захищає від того, щоб двоє змінили її одночасно |

## Якщо щось не так

Будь-яка помилка має вигляд `{"error": "пояснення"}`.

| Код | Що означає |
|---|---|
| 400 | Помилка в даних: поле порожнє, не того типу або не проходить правила |
| 401 | Ви не увійшли, `token` чи `ticket` застарів, або неправильний логін чи пароль |
| 403 | Ваша роль цього не може. Інколи також означає, що ви не натиснули Authorize |
| 404 | Такого запису немає або він не ваш |
| 409 | Запис уже змінив хтось інший або дію вже виконано. Візьміть свіжі дані й повторіть |
| 413 | Завеликий запит |
| 429 | Забагато невдалих спроб. Зачекайте 15 хвилин |

⚠️ Тут справжня база, до якої підключений сервер: усе, що ви створите чи зміните, збережеться.
"""

LOGIN_DESCRIPTION = """
Починайте завжди з **POST /api/login**. Далі дивіться на поле `step` у відповіді:

| У відповіді | Що відкрити далі | Що туди вписати |
|---|---|---|
| `token` | Нічого, вхід завершено. Вставте `token` в **Authorize** | |
| `step: "code"` | **POST /api/login/code** | `ticket` + 6 цифр із Google Authenticator |
| `step: "password"` | **POST /api/login/password** | `ticket` + новий власний пароль |
| `step: "setup"` | **POST /api/login/setup** | `ticket` + перший код після підключення застосунку |

Кожен крок видає **новий** `ticket`: беріть його з останньої відповіді, старий більше не діє.
Найдовший шлях: login → code → password → setup → `token`. Зайві кроки сервер пропускає сам.
"""

ACCOUNT_DESCRIPTION = """
Пароль і Google Authenticator того, хто зараз увійшов. Спершу потрібен **Authorize**.

- **Змінити пароль:** POST /api/account/password.
- **Увімкнути Google Authenticator:** two-factor/setup → додати ключ у застосунок → two-factor/enable.
- **Підключити інший телефон:** ті самі два роути, але в setup треба ввести чинний код.
- **Вимкнути:** two-factor/disable.
"""

TAGS = [
    {"name": LOGIN, "description": LOGIN_DESCRIPTION},
    {"name": ACCOUNT, "description": ACCOUNT_DESCRIPTION},
    {"name": STAFF, "description": "Хто я, а також додавання працівників і їхні логіни. Змінює лише адміністратор."},
    {"name": OFFICE, "description": "Усі дані кабінету одним запитом. Звідси беруть `id` і `version` заявок."},
    {"name": PROJECTS, "description": "Будівельні об’єкти та команди, за якими вони закріплені."},
    {"name": REQUESTS, "description": """
Шлях заявки на роботи. Усі кроки виконує **POST /api/operation**, змінюється лише `action`:

`new` (виконроб) → `approve` (ВТВ) → `pay` (бухгалтер) → `report` (виконроб) → `acceptReport` (ВТВ) → `post1c` (бухгалтер)

Перед кожним кроком відкрийте **GET /api/office**, знайдіть заявку й візьміть її `id` та свіжу `version`.
"""},
    {"name": SERVICE, "description": "Перевірка сервера, резервна копія та інше допоміжне."},
]


class ErrorOut(BaseModel):
    error: str = Field(description="Пояснення, що не так", examples=["Перевірте дані"])


ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    "4XX": {"model": ErrorOut, "description": "Помилка. Що означає кожен код, написано вгорі сторінки"},
}


def json_body(schema: dict[str, Any], examples: dict[str, tuple[str, str, dict[str, Any]]]) -> dict[str, Any]:
    """Опис тіла для роутів, які читають JSON самі. examples: ключ → (назва, пояснення, приклад)."""
    return {"requestBody": {"required": True, "content": {"application/json": {
        "schema": schema,
        "examples": {
            key: {"summary": title, "description": text, "value": value}
            for key, (title, text, value) in examples.items()
        },
    }}}}


def object_schema(fields: dict[str, tuple[str, str]], required: tuple[str, ...] = ()) -> dict[str, Any]:
    """Схема з полів: назва → (тип, пояснення)."""
    return {
        "type": "object",
        "required": list(required),
        "properties": {name: {"type": kind, "description": text} for name, (kind, text) in fields.items()},
    }


def json_examples(examples: dict[str, tuple[str, dict[str, Any]]]) -> dict[int | str, dict[str, Any]]:
    """Приклади успішної відповіді: ключ → (пояснення, приклад)."""
    return {200: {"description": "Успішно. Різні варіанти відповіді є у списку Examples", "content": {
        "application/json": {
            "examples": {key: {"summary": text, "value": value} for key, (text, value) in examples.items()},
        },
    }}}


def add_field_tables(app: FastAPI) -> None:
    """Swagger ховає пояснення полів у вкладці Schema, тому додаємо їх таблицею в опис роута."""
    build = app.openapi

    def openapi() -> dict[str, Any]:
        if app.openapi_schema:
            return app.openapi_schema
        spec = build()
        schemas = spec["components"]["schemas"]
        for methods in spec["paths"].values():
            for route in methods.values():
                if "requestBody" in route:
                    schema = route["requestBody"]["content"]["application/json"]["schema"]
                    route["description"] += _field_table(_resolve(schema, schemas))
        return spec

    app.openapi = openapi  # type: ignore[method-assign]


def _resolve(schema: dict[str, Any], schemas: dict[str, Any]) -> dict[str, Any]:
    return schemas[schema["$ref"].rsplit("/", 1)[1]] if "$ref" in schema else schema


def _field_table(schema: dict[str, Any]) -> str:
    rows = "\n".join(_field_rows(schema))
    return f"\n\n**Що вписати** (✱ обов’язкове поле)\n\n| Поле | Пояснення |\n|---|---|\n{rows}\n"


def _field_rows(schema: dict[str, Any], prefix: str = "") -> Iterator[str]:
    required = schema.get("required", ())
    for name, field in schema["properties"].items():
        yield f"| `{prefix}{name}`{' ✱' if name in required else ''} | {field['description']} |"
        items = field.get("items", {})
        if "properties" in items:
            yield from _field_rows(items, f"{prefix}{name}[].")
