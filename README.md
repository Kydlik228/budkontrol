# БудКонтроль · модульна версія 2

Сайт і Telegram Mini App відкривають один інтерфейс. HTTP-сервер і Telegram-бот працюють в окремих процесах та використовують спільні серверні модулі.

| Що змінюємо | Де шукати |
| --- | --- |
| Фронтенд | frontend/, див. «Структура фронтенду» |
| Бекенд | backend/app/, див. «Структура бекенду» |
| Міграції | backend/alembic/ |
| Telegram-бот | telegram_bot/, див. «Telegram» |
| Логін першого адміністратора | backend/app/scripts/create_admin.py |
| Тести | tests/ |

## Структура бекенду

Кожен домен має власну папку в `backend/app/` з однаковими файлами:

| Файл | За що відповідає |
| --- | --- |
| models.py | Таблиця SQLAlchemy (потрібна для міграцій) |
| schemas.py | Формат вхідних і вихідних даних (Pydantic) |
| repository.py | Лише SQL-запити |
| service.py | Бізнес-логіка і транзакції |
| routes.py | Адреси API (APIRouter) |

| Домен | Що всередині |
| --- | --- |
| auth | Вхід по кроках, сесії, обмеження спроб, підпис Telegram, права адміністраторів |
| users/users | Працівники та ролі |
| users/credentials, users/two_factor | Логіни й паролі, Google Authenticator |
| projects | Об’єкти та їхні команди |
| requests/requests | Заявки: створення, погодження, повернення |
| requests/work_items, payments, reports, refunds, attachments, history | Записи, що належать заявці |
| requests/operations | Дії з кабінету. Фінансові правила лежать у rules/: foreman.py, pto.py, accounting.py, transfer.py |
| office | Дані головної сторінки кабінету |
| notifications, editors, backups, training, meta | Сповіщення, одночасне редагування, копії, навчальний режим, таблиця meta |
| core | Налаштування, база, HTTP, збирання сервісів (factories.py, deps.py) |
| common | Константи, помилки, гроші, дати, текст |

`app/main.py` створює застосунок FastAPI й підключає всі маршрути, `app/models_registry.py` – усі моделі. Запит проходить шлях routes → service → repository.

## Структура фронтенду

Браузерні ES-модулі без збірки. `index.html` підключає `src/main.js` і стилі зі `src/styles/`, картинки й `telegram-init.js` лежать у `public/`.

| Папка в frontend/src/ | Що всередині |
| --- | --- |
| main.js, state.js | Точка входу та спільний стан кабінету |
| api/ | Запити до сервера: client.js – самі запити, actions.js – збереження дій, presence.js – хто зараз редагує |
| auth/ | Вхід по кроках, сеанс, «Безпека входу» |
| layout/ | Каркас кабінету: завантаження даних, шапка з ролями, меню, вибір сторінки |
| pages/ | Сторінки: реєстр, оплати, облік, об’єкти, працівники, кошик, резервні копії |
| dialogs/ | Вікна заявки, чеків, погодження та звітів |
| components/ | Спільні частини: форми, камера, фото, роботи, повідомлення |
| events/ | Обробники натискань |
| lib/ | Розрахунки, формати, вивантаження в Excel і CSV |

## Локальна розробка

Усе працює на вашому комп’ютері: Railway і Telegram-бот не потрібні.

Потрібні Python 3.12 або 3.13, Poetry 2 і PostgreSQL 16. Node.js 24 потрібен лише для тестів інтерфейсу.

Команди виконуйте з папки `backend/`:

```
poetry install
cp .env.example .env
createuser budkontrol
createdb -O budkontrol budkontrol_dev
poetry run alembic upgrade head
```

У `backend/.env` додайте локального адміністратора: `BK_OFFICE_ADMINS={"9001":"Адміністратор"}`. Лише для локальної розробки, не для робочого сервера.

Створіть логін і пароль адміністратора (один раз):

```
poetry run python -m app.scripts.create_admin
```

Решту працівників додайте на сайті: «Працівники» → «Додати працівника».

Щоденна робота, у `backend/`:

| Команда | Що робить |
| --- | --- |
| `poetry run uvicorn app.main:app --reload` | Сервер на http://localhost:8000, перезапускається після змін у коді. Після змін у backend/.env перезапустіть його самі |

Після змін у frontend/ достатньо оновити сторінку. Опис API з можливістю пробних запитів: http://localhost:8000/docs (вмикає `API_DOCS=true`). Там українською описано кожен роут, поля й порядок кроків. Загальні тексти лежать у `core/openapi.py`, а описи роутів поруч із самими роутами.

Усі налаштування описані в `backend/.env.example`. Тести файл `.env` не читають і працюють у тимчасовому SQLite.

У контейнері `localhost` означає сам контейнер: для `docker compose` на Mac вкажіть у DATABASE_URL хост `host.docker.internal`.

### Міграції

Змініть `models.py` потрібного домену (новий файл додайте в `app/models_registry.py`), потім у `backend/`:

```
poetry run alembic revision --autogenerate -m "опис"
poetry run alembic upgrade head
poetry run alembic check
```

Доки застосунок підтримує SQLite, ту саму зміну внесіть у `backend/app/core/schema.sql`. Для бази, де ще не виконано імпорт зі старої SQLite, спершу запустіть `run_all.py`, а не Alembic: перша міграція позначає базу готовою, і імпорт буде пропущено.

## Вхід

Форма одна для всіх: логін і пароль, далі відкривається кабінет за роллю з бази. Зайві кроки пропускаються.

1. Логін і пароль. Після 10 невдалих спроб вхід закрито на 15 хвилин.
2. Код Google Authenticator або резервний код, якщо захист увімкнено і пристрій не запам’ятали на 30 днів.
3. Власний пароль замість тимчасового, під час першого входу.
4. Підключення Google Authenticator: обов’язкове для адміністраторів, ВТВ та бухгалтерії, решта вмикає його в «Безпека входу».

У Telegram Mini App пароль не потрібен, але код для цих ролей потрібен і там.

Працівнику видає логін і скидає пароль чи код адміністратор на сторінці «Працівники». Адміністратор, який втратив доступ, виконує `python -m app.scripts.create_admin` на сервері.

`TWO_FACTOR_KEY` шифрує секрети в базі. Збережіть його окремо від резервних копій: без нього всім доведеться підключати код заново. Для локальної розробки обов’язковість вимикає `TWO_FACTOR_REQUIRED=false`.

## Запуск

| Що | Папка | Команда |
| --- | --- | --- |
| Сервер | backend/ | `poetry run uvicorn app.main:app` |
| Бот | корінь | `poetry -P backend run python -m telegram_bot.main` |
| Обидва разом, як у Docker | корінь | `poetry -P backend run python run_all.py` |

Фронтенд використовує браузерні ES-модулі без збірки, сервер віддає його за адресами `/` і `/webapp/`.

Під час розробки інтерфейсу можна запустити лише сервер з окремою локальною базою. Для тестів використовуйте тимчасові дані. Зміни дозволів завжди перевіряйте на сервері.


Запуск через Docker або python run_all.py з Python 3.12. Запускайте лише один екземпляр бота. Для кнопки застосунку в боті вкажіть BK_MINI_URL з повною HTTPS-адресою /webapp/, без неї бот працює без кнопки. Сервер використовує frontend/ для обох адрес. Залиште постійний диск /app/data підключеним.

## Telegram

/start відкриває меню, /app показує кнопку Mini App, /id показує Telegram ID. Заявки, оплати і фото подаються через єдиний сайт. Бот доставляє повідомлення про робочі події. Тестові дії не створюють сповіщень працівникам. Нова людина може натиснути «Запросити доступ», а розглядає запит адміністратор на сайті.

Працівниками, ролями та доступом керують лише на сайті, сторінка «Працівники». Резервні копії робить сервер (`backend/app/backups/scheduler.py`), навіть коли бота вимкнено.

| Файл у telegram_bot/ | За що відповідає |
| --- | --- |
| main.py | Точка входу: перевіряє налаштування, підключає обробники та фонову роботу |
| handlers/ | Відповіді людині: menu.py показує меню, access.py приймає запит на доступ |
| middlewares.py | Дії перед кожним повідомленням |
| workers/ | Фонова робота: notifications.py доставляє сповіщення, contacts.py оновлює контакти адміністраторів |
| keyboards.py, texts.py | Кнопки й тексти |
| quiet_hours.py | Коли надсилати повідомлення без звуку |

Бот побудовано на aiogram 3. Він не пише SQL: дані бере із сервісів бекенду через `asyncio.to_thread`, бо вони синхронні.

## PostgreSQL на Railway

Сервіс budkontrol запускає python run_all.py. Для production встановіть BK_STORAGE=postgres і DATABASE_URL як посилання на DATABASE_URL сервісу Postgres. Паролі не записуйте в Git. Docker встановлює залежності з backend/poetry.lock. SQLite залишається локальним режимом для тестів.

При першому запуску потрібна вихідна SQLite-база в DB_PATH на постійному диску. До старту API і бота виконується перевірка в тимчасових таблицях, копіювання в окрему схему budkontrol та звірка всіх колонок. Таблиця migration_state запобігає повторному імпорту. Після міграції обидва процеси читають та змінюють тільки PostgreSQL. Збережіть /app/data для файлів і переносних резервних копій SQLite та JSON. Початкова база після перемикання більше не оновлюється. Не перемикайте на неї робочий сервіс. Для відновлення використовуйте актуальний знімок PostgreSQL і відповідні файли диска. Перевірка підключення — GET /api/health (database=postgresql).

## Бізнес-правила та дані

Вебсайт і бот використовують Telegram ID та спільний PostgreSQL. Правила дій із заявками лежать у backend/app/requests/operations/rules/: це чистий Python без бази та HTTP. Змінні доступу BK_OFFICE_ADMINS, BK_TEST_TG_ID, BK_TEST_NAME, BK_TRAINING_ACCOUNTS, BK_PROTECTED_PTO_ADMINS та BK_PROTECTED_PENDING_ADMINS залишаються на сервері. Червоною штриховкою позначені лише записи спільного навчального реєстру training-shared.sqlite. Працівників змінює адміністратор. Застосунок не потребує входу через ChatGPT, D1 або R2.

Робочі дані чеків, ознак перевірки, перенесень і проведення в обліковій програмі доповнюють наявні таблиці через meta. Ключі v23:, project:, cancel: та client: необхідні для відновлення. Попередні об’єкти без явно призначеної команди доступні обом командам. Вкладка «Звіти · Облікова програма» фіксує ручне підтвердження бухгалтера. Файли на постійному томі /app/data у documents, training-documents та uploads. Для відновлення зберігайте і том, і PostgreSQL. Excel та JSON не містять байтів фото.

Перевірки з кореня репозиторію. test_shared і test_v23 працюють у тимчасовому SQLite та потребують Node.js 24:
```
poetry -P backend run python -m tests.test_rules
poetry -P backend run python -m tests.test_auth
poetry -P backend run python -m tests.test_bot
poetry -P backend run python -m tests.test_docs
poetry -P backend run python -m tests.test_layout
poetry -P backend run python -m tests.test_shared
poetry -P backend run python -m tests.test_v23
```
Додатковий тест для локально встановленого Playwright з Chromium запускається через UI_CHECK=1 poetry -P backend run python -m tests.test_v23. За потреби задайте CHROMIUM_PATH.
