from pydantic import BaseModel, Field


class EditorsOut(BaseModel):
    names: list[str] = Field(description="ПІБ інших людей, які редагують цей запис. Порожньо, якщо нікого")
