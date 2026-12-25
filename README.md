# БудКонтроль · модульна версія 2

Сайт і Telegram Mini App відкривають один інтерфейс. HTTP-сервер і Telegram-бот працюють в окремих процесах та використовують спільні серверні модулі.

| Що змінюємо | Де шукати |
| --- | --- |
| Сторінка та події інтерфейсу | frontend/index.html, app.js, render.js, styles/ |
| Вхід, запити до API, стан кабінету | frontend/session.js, api.js, state.js |
| Реєстр, роботи, заявки й погодження | frontend/registry.js, works.js, requests.js, review.js |
| Оплати, чеки та проведення в 1С | frontend/payments.js, receipts.js, posting.js |
| Камера, перегляд фото та масштабування | frontend/camera.js, photos.js |
| Працівники та об’єкти | frontend/staff.js, projects.js |
| HTTP, підпис Telegram і одночасне редагування | backend/server.py, security.py, presence.py |
| Ролі, доступ і зміна ПІБ | backend/settings.py, staff.py |
| PostgreSQL та SQLite | backend/storage.py, schema.sql, database.py |
| Заявки, експорт і резервні копії | backend/requests.py, exports.py |
| Збереження операцій та файлів | backend/operations.py |
| Правила фінансових операцій | backend/rules.mjs, validation.mjs, fields.mjs, balances.mjs, edit.mjs, transfer.mjs |
| Запуск бота, меню та команди | telegram_bot/main.py, handlers.py |
| Telegram API і сповіщення | telegram_bot/client.py, delivery.py |
| Тести | tests/ |

## Запуск

Виконуйте команди з кореня репозиторію. Для спільного запуску використовуйте `python run_all.py`. Для окремого запуску HTTP-сервера використовуйте `python -m backend.server`, бота — `python -m telegram_bot.main`. Фронтенд використовує браузерні ES-модулі без збірки, сервер віддає його за адресами `/` і `/webapp/`.

Під час розробки інтерфейсу можна запустити лише сервер з окремою локальною базою. Для тестів використовуйте тимчасові дані. Зміни дозволів завжди перевіряйте на сервері.


Запуск через Docker або python run_all.py з Python 3.12 та Node.js 24. Запускайте лише один екземпляр бота. Для іншого домену вкажіть BK_MINI_URL з повною HTTPS-адресою /webapp/. Сервер використовує frontend/ для обох адрес. Залиште постійний диск /app/data підключеним.

## Telegram

/start відкриває меню, /app показує кнопку Mini App, /site видає одноразовий код для браузера, /id показує Telegram ID. Заявки, оплати і фото подаються через єдиний сайт. Бот доставляє повідомлення про робочі події. Тестові дії не створюють сповіщень працівникам.

Адміністратори з BK_OFFICE_ADMINS керують працівниками в особистому чаті. /user відкриває список. /user add ID ПІБ додає профіль без доступу до підтвердження ролі. /user level ID відкриває вибір ролі. /user delete ID відкликає доступ зі збереженням історії. Підтвердження діє п’ять хвилин. Профілі адміністраторів захищені.

## PostgreSQL на Railway

Сервіс budkontrol запускає python run_all.py. Для production встановіть BK_STORAGE=postgres і DATABASE_URL як посилання на DATABASE_URL сервісу Postgres. Паролі не записуйте в Git. Docker встановлює psycopg з requirements.txt. SQLite залишається локальним режимом для тестів.

При першому запуску потрібна вихідна SQLite-база в DB_PATH на постійному диску. До старту API і бота виконується перевірка в тимчасових таблицях, копіювання в окрему схему budkontrol та звірка всіх колонок. Таблиця migration_state запобігає повторному імпорту. Після міграції обидва процеси читають та змінюють тільки PostgreSQL. Збережіть /app/data для файлів і переносних резервних копій SQLite та JSON. Початкова база після перемикання більше не оновлюється. Не перемикайте на неї робочий сервіс. Для відновлення використовуйте актуальний знімок PostgreSQL і відповідні файли диска. Перевірка підключення — GET /api/health (database=postgresql).

## Бізнес-правила та дані

Вебсайт і бот використовують Telegram ID та спільний PostgreSQL. У Docker є Python 3.12 та Node.js 24 для правил operations у backend/rules.mjs. Для локального запуску обидві програми мають бути в PATH. Змінні доступу BK_OFFICE_ADMINS, BK_TEST_TG_ID, BK_TEST_NAME та BK_TRAINING_ACCOUNTS залишаються на сервері. Червоною штриховкою позначені лише записи спільного навчального реєстру training-shared.sqlite. Працівників змінює адміністратор. Застосунок не потребує входу через ChatGPT, D1 або R2.

Робочі дані чеків, ознак перевірки, перенесень і проведення 1С доповнюють наявні таблиці через meta. Ключі v23:, project:, cancel: та client: необхідні для відновлення. Попередні об’єкти без явно призначеної команди доступні обом командам. Вкладка 1С фіксує ручне підтвердження бухгалтера. Файли на постійному томі /app/data у documents, training-documents та uploads. Для відновлення зберігайте і том, і PostgreSQL. Excel та JSON не містять байтів фото.

Перевірки у тимчасовому SQLite з Node.js 24
```
python -m tests.test_layout
python -m tests.test_shared
python -m tests.test_v23
```
Додатковий тест для локально встановленого Playwright з Chromium запускається через UI_CHECK=1 python -m tests.test_v23. За потреби задайте CHROMIUM_PATH.
