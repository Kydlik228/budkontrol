"""Вхід без Telegram-бота: poetry run python -m app.scripts.dev_login

Створює по одному тестовому працівнику на роль і друкує одноразові посилання.
Працює лише з PostgreSQL на цьому комп'ютері.
"""
import sys

from psycopg.conninfo import conninfo_to_dict

from app.core.config import settings
from app.core.database import Database
from app.core.factories import build_services

LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
ADMIN_ID = 9001
USERS = (
    (ADMIN_ID, "Адміністратор Тестовий", "pto", "", "Адміністратор"),
    (9002, "Прораб Саші Тестовий", "foreman", "Саша", "Прораб · команда Саші"),
    (9003, "Прораб Олега Тестовий", "foreman", "Олег", "Прораб · команда Олега"),
    (9004, "ПТО Тестовий", "pto", "", "ПТО"),
    (9005, "Бухгалтер Тестовий", "accountant", "", "Бухгалтерія"),
    (9006, "Керуючий Тестовий", "manager", "", "Керуючий"),
    (9007, "Інженер Саша Тестовий", "engineerS", "Саша", "Гол. інженер · Саша"),
    (9008, "Інженер Олег Тестовий", "engineerO", "Олег", "Гол. інженер · Олег"),
)
PROJECTS = ("Тестовий об’єкт 1", "Тестовий об’єкт 2")


def require_local_database() -> None:
    if not settings.use_postgres:
        sys.exit("Потрібен BK_STORAGE=postgres у .env.")
    # Перевіряємо адресу до підключення, щоб не торкатися віддаленої бази.
    info = conninfo_to_dict(settings.DATABASE_URL)
    hosts = {str(info.get(key) or "") for key in ("host", "hostaddr")} - {""}
    if not hosts or not hosts <= LOCAL_HOSTS:
        sys.exit("Зупинено: команда працює лише з базою на localhost.")


def main() -> None:
    require_local_database()
    db = Database(settings.DB_PATH)
    services = build_services(db)
    existing = {project["name"] for project in services.projects.get_all()}
    for name in PROJECTS:
        if name not in existing:
            services.projects.add(name, "Локальна розробка")
    print("Кожне посилання відкривайте в окремій вкладці: одна вкладка – одна роль.")
    print("Діють 5 хвилин, лише один раз.\n")
    for uid, name, role, engineer, label in USERS:
        if not services.user_repo.get(uid):
            services.user_repo.upsert(uid, "", name, role, engineer)
            if uid == ADMIN_ID:
                services.meta.put(f"admin_home:{uid}", True)
        print(f"{label:<24} http://localhost:{settings.WEB_PORT}/#login={services.auth.create_token(uid)}")
    if str(ADMIN_ID) not in settings.OFFICE_ADMINS:
        print(f'\nДля прав адміністратора додайте в backend/.env: BK_OFFICE_ADMINS={{"{ADMIN_ID}":"Адміністратор"}}')
    db.close()


if __name__ == "__main__":
    main()
