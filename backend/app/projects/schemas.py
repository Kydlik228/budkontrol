from pydantic import BaseModel


class ProjectOut(BaseModel):
    name: str
    addedBy: str
    date: str | None
    engineer: str
