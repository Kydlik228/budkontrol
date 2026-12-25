from pydantic import BaseModel


class TokenOut(BaseModel):
    token: str


class OkOut(BaseModel):
    ok: bool = True
