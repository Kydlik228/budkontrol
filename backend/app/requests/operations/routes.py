from typing import Annotated, Any

from fastapi import APIRouter, Depends

from app.core.deps import BrowserUser, get_office_services
from app.core.http import JSONBody, bad_request_errors

router = APIRouter(prefix="/api", tags=["operations"])

# Фото передаються всередині JSON у base64.
OperationBody = Annotated[dict[str, Any], Depends(JSONBody(41_000_000))]


@router.post("/operation")
def execute_operation(user: BrowserUser, payload: OperationBody) -> dict[str, Any]:
    with bad_request_errors():
        return get_office_services(user).operations.execute(user, payload)
