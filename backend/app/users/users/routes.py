from fastapi import APIRouter

from app.core.deps import CurrentUser
from app.users.users.schemas import MeOut, UserOut

router = APIRouter(prefix="/api", tags=["users"])


@router.get("/me")
def get_me(user: CurrentUser) -> MeOut:
    return MeOut(user=UserOut.from_user(user))
