"""Логін адміністратора: poetry run python -m app.scripts.create_admin

Потрібна для першого входу в порожню базу, а також коли адміністратор забув пароль
або втратив телефон. ID має бути в BK_OFFICE_ADMINS: саме там зберігаються права.
"""
import argparse
import getpass
import sys

from app.auth.permissions import office_admin_ids
from app.core.config import settings
from app.core.database import Database
from app.core.factories import build_services


def choose_admin(requested: str | None) -> int:
    admins = {uid: name for uid, name in office_admin_ids() if uid.isdigit()}
    if not admins:
        sys.exit('Спершу додайте адміністратора в backend/.env, наприклад: BK_OFFICE_ADMINS={"9001":"Ваше ім’я"}')
    if requested is None and len(admins) == 1:
        requested = next(iter(admins))
    if requested not in admins:
        listed = "\n".join(f"  {uid}  {name}" for uid, name in admins.items())
        sys.exit(f"Вкажіть --id одного з адміністраторів:\n{listed}")
    print(f"Адміністратор: {admins[requested]} (ID {requested})")
    return int(requested)


def main() -> None:
    parser = argparse.ArgumentParser(description="Задає логін і пароль адміністратора")
    parser.add_argument("--id", help="ID з BK_OFFICE_ADMINS")
    uid = choose_admin(parser.parse_args().id)

    db = Database(settings.DB_PATH)
    services = build_services(db)
    try:
        current = services.credentials.repo.get(uid)
        default = current["login"] if current else "admin"
        login = input(f"Логін [{default}]: ").strip() or default
        password = getpass.getpass("Пароль (від 10 символів, не показується): ")
        if password != getpass.getpass("Повторіть пароль: "):
            sys.exit("Паролі не збігаються.")
        services.credentials.create(uid, login, password)
        services.two_factor.reset(uid)
        services.auth.revoke_all(uid)
        # Після входу одразу відкривається кабінет адміністратора.
        services.meta.put(f"admin_home:{uid}", True)
    except ValueError as exc:
        sys.exit(str(exc))
    finally:
        db.close()
    print("Готово. Увійдіть на сайті з цим логіном і паролем.")


if __name__ == "__main__":
    main()
