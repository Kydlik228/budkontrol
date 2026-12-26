"""Role-specific Telegram messages. Only office recipients see staff names."""

# Status, receiving office, action performed by the current user.
EVENTS = {
    "new": ("🟡 Нова заявка очікує погодження", "pto", ""),
    "newReceipt": ("🟡 Нові чеки очікують погодження", "pto", ""),
    "edit": ("🟡 Заявку оновлено, очікує погодження", "pto", "Оновив"),
    "editReceipt": ("🟡 Чеки оновлено, очікують погодження", "pto", "Оновив"),
    "cancelRequest": ("🔴 Заявку видалено з робочого реєстру", "pto", "Видалив"),
    "restoreRequest": ("🟢 Заявку відновлено з кошика", "pto", "Відновив"),
    "approve": ("🟢 Заявку погоджено", "accountant", "Погодив"),
    "return": ("🔴 ❗ Заявку повернуто на доопрацювання", "pto", "Повернув на доопрацювання"),
    "pay": ("🟢 Зареєстровано оплату", "", ""),
    "report": ("🟡 Звіт очікує погодження", "pto", "Звіт подав"),
    "acceptReport": ("🟢 Звіт погоджено", "accountant", "Звіт погодив"),
    "rejectReport": ("🔴 Звіт повернуто на доопрацювання", "pto", "Звіт повернув"),
    "refund": ("🟢 Зареєстровано повернення", "", ""),
    "post1c": ("🟢 Проведення в обліковій програмі підтверджено", "", ""),
    "correct1c": ("🟢 Коригування в обліковій програмі підтверджено", "", ""),
    "editReport": ("🟡 Звіт відредаговано", "accountant", "Звіт змінив"),
    "transferReport": ("🟡 Звіт перенесено", "accountant", "Звіт переніс"),
    "ptoEdit": ("🟡 Заявку змінено", "accountant", "Змінив"),
}


def request_messages(rid, action, stage, creator, user):
    label, role, verb = EVENTS[action]
    if action in ("cancelRequest", "restoreRequest") and stage == "approved":
        role = "accountant"
    status = f"БудКонтроль · №{rid}\n{label}"
    office = f"{status}\nЗаявку подав: {creator}"
    if verb:
        office += f"\n{verb}: {user['full_name']}"
    return role, office, status
