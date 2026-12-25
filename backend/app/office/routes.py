from typing import Annotated, Any

from fastapi import APIRouter, Depends

from app.core.deps import BrowserUserDep, LiveServices, get_office_services
from app.users.users.schemas import UserOut

router = APIRouter(prefix="/api", tags=["office"])

OfficeUser = Annotated[dict[str, Any], Depends(BrowserUserDep("Введіть новий код із бота."))]


@router.get("/office")
def get_office(user: OfficeUser, live: LiveServices) -> dict[str, Any]:
    office = get_office_services(user).office.get_office(user)
    contacts = live.office.get_admin_contacts()
    return {
        **office,
        "user": UserOut.from_user(user).model_dump(),
        "contacts": [contact.model_dump() for contact in contacts],
    }
