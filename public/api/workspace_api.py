from fastapi import APIRouter, HTTPException, Request

from core.auth.actor import TOOL_ADMIN, TOOL_PUBLISH, actor_from_user
from core.auth.dependencies import require_admin, require_user
from models.workspace import (
    MarketPublish,
    WorkspaceGroupUpdate,
    WorkspaceItemUpdate,
    WorkspaceUpdate,
)
from service import market_service, workspace_service

router = APIRouter(tags=["market-workspaces"])


def publisher(request):
    user = require_user(request)
    if request.headers.get("Authorization", "").startswith("Bearer "):
        scopes = getattr(request.state, "auth_token_scopes", set())
        if not actor_from_user(user, token_scopes=scopes).has_scope(TOOL_PUBLISH):
            raise HTTPException(403, "Token 缺少 tool:publish 权限")
    return user


def administrator(request: Request):
    user = require_admin(request)
    if request.headers.get("Authorization", "").startswith("Bearer "):
        scopes = getattr(request.state, "auth_token_scopes", set())
        if not actor_from_user(user, token_scopes=scopes).has_scope(TOOL_ADMIN):
            raise HTTPException(403, "Token 缺少 tool:admin 权限")
    return user


@router.get("/api/market/tools")
def catalog(request: Request, mine: bool = False):
    return market_service.catalog(require_user(request), mine)


@router.post("/api/market/tools")
def publish(request: Request, body: MarketPublish):
    return market_service.publish(publisher(request), body)


@router.get("/api/workspaces")
def workspaces(request: Request):
    return workspace_service.list_workspaces(require_user(request))


@router.get("/api/workspaces/{wid}/menus")
def menus(request: Request, wid: int):
    return workspace_service.items(require_user(request), wid)


@router.get("/api/workspaces/admin/config")
def configuration(request: Request):
    return workspace_service.list_workspaces(require_admin(request), True)


@router.post("/api/workspaces/admin/config")
def create(request: Request, body: WorkspaceUpdate):
    return workspace_service.save_workspace(administrator(request), body)


@router.put("/api/workspaces/admin/config/{wid}")
def update(request: Request, wid: int, body: WorkspaceUpdate):
    return workspace_service.save_workspace(administrator(request), body, wid)


@router.get("/api/workspaces/admin/config/{wid}/groups")
def groups(request: Request, wid: int):
    return workspace_service.groups(require_admin(request), wid)


@router.post("/api/workspaces/admin/config/{wid}/groups")
def create_group(request: Request, wid: int, body: WorkspaceGroupUpdate):
    return workspace_service.save_group(administrator(request), wid, body)


@router.put("/api/workspaces/admin/config/{wid}/groups/{gid}")
def update_group(request: Request, wid: int, gid: int, body: WorkspaceGroupUpdate):
    return workspace_service.save_group(administrator(request), wid, body, gid)


@router.delete("/api/workspaces/admin/config/{wid}/groups/{gid}")
def delete_group(request: Request, wid: int, gid: int):
    workspace_service.delete_group(administrator(request), wid, gid)
    return {"success": True}


@router.get("/api/workspaces/admin/config/{wid}/items")
def items(request: Request, wid: int):
    return workspace_service.items(require_admin(request), wid, True)


@router.put("/api/workspaces/admin/config/{wid}/items")
def save_item(request: Request, wid: int, body: WorkspaceItemUpdate):
    return workspace_service.save_item(administrator(request), wid, body)


@router.delete("/api/workspaces/admin/config/{wid}/items/{tid}")
def remove_item(request: Request, wid: int, tid: int):
    workspace_service.remove_item(administrator(request), wid, tid)
    return {"success": True}
