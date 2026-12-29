"""Administration of platform resources from the Vue shell."""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ValidationError

from core.auth.service import auth_service
from models.datasource import DataSourceCreate, DataSourceUpdate
from models.enum_definition import EnumDefinitionCreate, EnumDefinitionUpdate
from models.nicetool_environment import (
    NiceToolEnvironmentCreate,
    NiceToolEnvironmentUpdate,
)
from models.variable import VariableCreate, VariableUpdate
from public.api.workspace_api import administrator
from service import admin_tool_service as tools
from service import datasource_service as db
from service import enum_service as enums
from service import nicetool_environment_service as env
from service import variable_service as variables
from service.access_control_service import get_user_projects, update_user_projects

router = APIRouter(prefix="/api/web/admin", dependencies=[Depends(administrator)])

# Explicit handlers, never resolve method names from client input.
resources = {
    "sources": (
        db.list_datasources,
        DataSourceCreate,
        db.create_datasource,
        DataSourceUpdate,
        db.update_datasource,
        db.delete_datasource,
    ),
    "variables": (
        variables.list_variables,
        VariableCreate,
        variables.create_variable,
        VariableUpdate,
        variables.update_variable,
        variables.delete_variable,
    ),
    "enums": (
        enums.list_enum_definitions,
        EnumDefinitionCreate,
        enums.create_enum_definition,
        EnumDefinitionUpdate,
        enums.update_enum_definition,
        enums.delete_enum_definition,
    ),
    "environments": (
        env.list_environments,
        NiceToolEnvironmentCreate,
        env.create_environment,
        NiceToolEnvironmentUpdate,
        env.update_environment,
        env.delete_environment,
    ),
}


def resource(kind):
    if kind not in resources:
        raise HTTPException(404)
    return resources[kind]


@router.get("/resources/{kind}")
def rows(kind: str):
    listing, create, *_ = resource(kind)
    return dict(
        fields=create.model_json_schema()["properties"],
        rows=[row.model_dump(exclude={"password", "value"}) for row in listing()],
    )


@router.post("/resources/{kind}")
def save(kind: str, body: dict, row_id: int | None = None):
    _, create_schema, create, update_schema, update, _ = resource(kind)
    try:
        if row_id is None:
            result = create(create_schema.model_validate(body))
        else:
            for field in ("password", "value"):
                if not body.get(field):
                    body.pop(field, None)
            result = update(row_id, update_schema.model_validate(body))
    except ValidationError as exc:
        raise HTTPException(
            422, exc.errors(include_input=False, include_context=False)
        ) from exc
    except ValueError as exc:
        raise HTTPException(400, "字段无效或名称已存在") from exc
    if not result:
        raise HTTPException(404)
    return {"id": result.id}


@router.delete("/resources/{kind}/{row_id}")
def remove(kind: str, row_id: int):
    return {"success": resource(kind)[-1](row_id)}


class Member(BaseModel):
    username: str
    email: str
    role: Literal["user", "admin"]
    is_active: bool = True
    projects: list[str] = []


@router.get("/members")
def members():
    return [
        dict(
            id=user.id,
            username=user.username,
            email=user.email or "",
            role=user.role,
            is_active=user.is_active,
            projects=get_user_projects(user.id),
        )
        for user in auth_service.list_users()
    ]


@router.post("/members")
def save_member(body: Member, row_id: int | None = None):
    password = None
    try:
        if row_id is None:
            user, password = auth_service.create_user_with_temporary_password(
                body.username, body.email, body.role
            )
        else:
            user = auth_service.update_user_access(
                row_id, role=body.role, is_active=body.is_active
            )
        if body.role == "user":
            update_user_projects(user.id, body.projects)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"temporary_password": password}


@router.get("/versions/{tid}")
def versions(tid: int):
    return tools.list_tool_versions(tid)


@router.post("/versions/{tid}/{vid}")
def rollback(tid: int, vid: int, expected_version: str):
    result = tools.rollback_tool_to_version(tid, vid, expected_version=expected_version)
    if not result["success"]:
        raise HTTPException(409, result.get("error", "回滚失败"))
    return {"success": True}


@router.post("/members/{uid}/password")
def reset_password(uid: int):
    return {"temporary_password": auth_service.reset_user_password(uid)}


@router.post("/sources/{sid}/test")
def test_source(sid: int):
    return db.test_datasource_connection(sid)


@router.get("/tools")
def tool_list():
    return tools.list_tools()


@router.get("/tools/{tid}")
def details(tid: int):
    return tools.get_tool_workspace(tid)


@router.get("/versions/{tid}/{vid}")
def inspect_version(tid: int, vid: int, diff: bool = False):
    return (tools.diff_with_previous_version if diff else tools.get_version_content)(
        tid, vid
    )
