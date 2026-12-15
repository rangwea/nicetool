from fastapi import APIRouter, Request

from core.auth.dependencies import require_admin, require_user
from models.operations import OperationsGroupUpdate, OperationsMenuUpdate
from service import operations_service as service

router = APIRouter(prefix="/api/operations", tags=["operations"])


@router.get("/menus")
def menus(request: Request):
    return service.list_menus(require_user(request))


@router.get("/tools/{tool_id}")
def tool(request: Request, tool_id: int):
    return service.get_menu(require_user(request), tool_id)


@router.get("/admin/tools/{tool_id}")
def config(request: Request, tool_id: int):
    return service.get_config(require_admin(request), tool_id)


@router.put("/admin/tools/{tool_id}")
def publish(request: Request, tool_id: int, body: OperationsMenuUpdate):
    return service.save_config(require_admin(request), tool_id, body)


@router.get("/admin/groups")
def groups(request: Request):
    return service.list_groups(require_admin(request))


@router.post("/admin/groups")
def create_group(request: Request, body: OperationsGroupUpdate):
    return service.save_group(require_admin(request), body)


@router.put("/admin/groups/{group_id}")
def update_group(request: Request, group_id: int, body: OperationsGroupUpdate):
    return service.save_group(require_admin(request), body, group_id)


@router.delete("/admin/groups/{group_id}")
def remove_group(request: Request, group_id: int):
    return service.delete_group(require_admin(request), group_id)
