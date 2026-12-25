from pydantic import BaseModel


class ContactOut(BaseModel):
    id: str
    name: str
    username: str
