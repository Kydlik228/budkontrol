from pydantic import BaseModel


class EditorsOut(BaseModel):
    names: list[str]
