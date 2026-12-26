from aiogram.types import BotCommand

MENU_BUTTON = "БудКонтроль"
COMMANDS = [
    BotCommand(command="start", description="Головне меню"),
    BotCommand(command="app", description="Відкрити БудКонтроль"),
    BotCommand(command="id", description="Мій Telegram ID"),
]

HOME = (
    "<b>БудКонтроль</b> · {title}\nTelegram ID: <code>{uid}</code>\n\n"
    "Заявки, оплати й звіти відкриваються в застосунку. Сповіщення надходитимуть сюди."
)
MY_ID = "Telegram ID: <code>{uid}</code>"

ACCESS_REQUEST = "Запит на доступ · {name} · {uid}\nРозглянути можна на сайті, сторінка «Працівники»."
ACCESS_SENT = "Запит передано адміністраторам."
ACCESS_EXISTS = "Профіль уже існує. Зверніться до адміністратора."

STAFF_MOVED = "Працівниками та ролями тепер керують на сайті, сторінка «Працівники»."
