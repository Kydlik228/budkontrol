from typing import Annotated, Any

from fastapi import APIRouter, Depends

from app.core.deps import BrowserUser, CurrentUser, get_office_services
from app.core.http import JSONBody, bad_request_errors

router = APIRouter(prefix="/api", tags=["projects"])

ProjectBody = Annotated[dict[str, Any], Depends(JSONBody(65535))]


@router.get("/projects")
def get_projects(user: CurrentUser) -> dict[str, Any]:
    return {"items": get_office_services(user).projects.get_allowed(user)}


@router.post("/project")
def save_project(user: BrowserUser, body: ProjectBody) -> dict[str, Any]:
    with bad_request_errors():
        return get_office_services(user).projects.save(user, body)
