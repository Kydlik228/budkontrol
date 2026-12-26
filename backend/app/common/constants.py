WORK_LIMIT = 15
# Номери працівників без Telegram. Telegram таких великих ID не видає (до 2**52).
LOCAL_ID_START = 2**52
ENGINEERS = ("Саша", "Олег")
BOTH_TEAMS = "Обидва"
ENGINEER_BY_ROLE = {"engineerS": "Саша", "engineerO": "Олег"}

ROLE_LABELS = {
    "foreman": "Виконроб",
    "pto": "ВТВ",
    "accountant": "Бухгалтерія",
    "manager": "Керівник (ГІП)",
    "engineerS": "Гол. інженер · Саша",
    "engineerO": "Гол. інженер · Олег",
    "pending": "Очікує доступу",
    "blocked": "Заблоковано",
}
TEST_ROLES = frozenset({"foreman", "manager", "pto", "accountant", "engineerS", "engineerO"})
BACKUP_ROLES = frozenset({"administrator", "manager", "pto", "accountant"})
BLOCKED_ROLES = frozenset({"pending", "blocked"})

STATUS_LABELS = {
    "new": "На погодженні",
    "returned": "На доопрацюванні",
    "approved": "Очікує оплати",
    "partial": "Частково оплачено",
    "paid": "Оплачено · під звітом",
    "report": "Звіт на перевірці",
    "balance": "Залишок під звітом",
    "closed": "Закрито",
}
PAY_METHODS = ("Безготівково", "Готівка")
REIMBURSEMENT_PREFIX = "Відшкодування"
