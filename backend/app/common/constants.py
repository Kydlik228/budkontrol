WORK_LIMIT = 15
ENGINEERS = ("Саша", "Олег")
BOTH_TEAMS = "Обидва"
ENGINEER_BY_ROLE = {"engineerS": "Саша", "engineerO": "Олег"}

ROLE_LABELS = {
    "foreman": "Прораб",
    "pto": "ПТО",
    "accountant": "Бухгалтерія",
    "manager": "Керуючий (ГІП)",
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
