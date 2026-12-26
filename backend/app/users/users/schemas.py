from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.common.constants import LOCAL_ID_START, ROLE_LABELS


class UserOut(BaseModel):
    tg_id: int = Field(description="Номер працівника: Telegram ID або внутрішній номер, якщо Telegram немає")
    name: str = Field(description="ПІБ")
    role: str = Field(description="Роль у поточному кабінеті, наприклад foreman")
    role_label: str = Field(description="Та сама роль українською")
    engineer: str = Field(description="Команда: Саша або Олег. Порожньо, якщо роль без команди")
    work_role: str | None = Field(description="Власна робоча роль, якщо адміністратор відкрив інший кабінет")
    office_admin: bool = Field(description="Чи це адміністратор")
    can_test: bool = Field(description="Чи може відкривати навчальні кабінети")
    tester: bool = Field(description="true: зараз відкрито навчальний кабінет, справжні дані не змінюються")
    training_only: bool = Field(description="true: доступний лише навчальний кабінет")

    @classmethod
    def from_user(cls, user: dict[str, Any]) -> UserOut:
        role = user.get("role") or ""
        return cls(
            tg_id=user["tg_id"],
            name=user.get("full_name") or "",
            role=role,
            role_label=user.get("role_label") or ROLE_LABELS.get(role, ""),
            engineer=user.get("engineer") or "",
            work_role=user.get("work_role"),
            office_admin=bool(user.get("office_admin")),
            can_test=bool(user.get("can_test")),
            tester=bool(user.get("tester")),
            training_only=bool(user.get("training_only")),
        )


class StaffOut(BaseModel):
    id: int
    name: str
    role: str
    engineer: str
    requested: str
    admin: bool
    locked: bool
    login: str = ""
    two_factor: bool = False
    telegram: bool = True


LOGIN_RULES = "Від 3 символів: латинські літери, цифри та . _ - @. Має бути вільним"


class StaffCreateIn(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [
        {"name": "Іваненко Іван", "role": "foreman", "engineer": "Саша", "login": "ivanenko"}
    ]})

    name: str = Field(max_length=200, description="ПІБ працівника")
    role: str = Field(description=(
        "foreman: виконроб, pto: ВТВ, accountant: бухгалтер, manager: керівник, "
        "engineerS: гол. інженер Саша, engineerO: гол. інженер Олег"
    ))
    engineer: str = Field("", description="Команда виконроба: Саша або Олег. Для інших ролей не потрібно")
    login: str = Field(max_length=64, description=LOGIN_RULES)
    tg_id: int | None = Field(None, gt=0, lt=LOCAL_ID_START, description=(
        "Telegram ID, якщо є. Потрібен для сповіщень і входу з Telegram, додати його пізніше не можна"
    ))


class StaffLoginIn(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [{"login": "ivanenko"}]})

    login: str = Field(max_length=64, description=LOGIN_RULES + ". Щоб лише скинути пароль, впишіть теперішній логін")


class StaffPasswordOut(BaseModel):
    """Тимчасовий пароль. Показується лише один раз."""
    id: int = Field(description="Номер працівника. Він же uid в інших роутах цього розділу")
    login: str = Field(description="Логін для входу")
    password: str = Field(description="Тимчасовий пароль. Передайте працівнику, вдруге його не покажуть")


class MemberOut(BaseModel):
    name: str
    engineer: str
    role: str = "foreman"
    active: bool = True


class MeOut(BaseModel):
    user: UserOut = Field(description="Ваш профіль")
