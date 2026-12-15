"""工具市场：真实账号归属、个人命名空间和直接发布。"""

import re

from fastapi import HTTPException
from sqlalchemy import func, literal
from sqlmodel import select

from core.auth.actor import TOOL_PUBLISH, Actor
from core.database import db_manager
from models.auth import AuthUser
from models.tool import Tool, ToolVersion
from models.workspace import MarketPublish, MarketTool
from service import tool_lifecycle_service
from service.access_control_service import allowed_projects, require_active_user
from service.tool_queries import published_tools_statement
from service.tool_runtime import validate_tool_entrypoint


def catalog(user, mine=False, admin=False, *, tool_id=None):
    return _catalog(user, mine, admin, tool_id=tool_id)


def filter_options(user):
    require_active_user(user)
    with db_manager.session_scope() as session:
        # The base statement is a SQLModel scalar select; preserve both columns.
        options = session.execute(
            published_tools_statement().with_only_columns(Tool.project, Tool.tags).distinct()
        ).all()
    return (
        sorted({project for project, _ in options}),
        sorted({tag.strip() for _, tags in options for tag in (tags or "").split(",") if tag.strip()}),
    )


def catalog_page(user, mine, *, search, project, tags, page, size):
    return _catalog(
        user, mine, False, search=search, project=project, tags=tags,
        page=page, size=size,
    )


def _catalog(user, mine, admin, *, tool_id=None, search="", project=None,
             tags=(), page=None, size=10):
    user = require_active_user(user, admin=admin)
    projects = allowed_projects(user)
    with db_manager.session_scope() as session:
        statement = (
            published_tools_statement()
            .add_columns(MarketTool.owner_id, AuthUser.username)
            .outerjoin(MarketTool, MarketTool.tool_id == Tool.id)
            .outerjoin(AuthUser, AuthUser.id == MarketTool.owner_id)
            .order_by(Tool.updated_at.desc(), Tool.id.desc())
        )
        if mine:
            statement = statement.where(MarketTool.owner_id == user.id)
        if tool_id is not None:
            statement = statement.where(Tool.id == tool_id)
        if project is not None:
            statement = statement.where(Tool.project == project)
        for tag in tags:
            statement = statement.where(
                Tool.tags.regexp_match(rf"(^|,)\s*{re.escape(tag)}\s*(,|$)")
            )
        if search.strip():
            name = func.substr(Tool.filename, 1, func.length(Tool.filename) - 3)
            fields = (
                func.coalesce(func.nullif(Tool.display_name, ""), name),
                name, Tool.project, Tool.description, Tool.tags,
                func.coalesce(AuthUser.username, Tool.creator),
            )
            haystack = literal("")
            for field in fields:
                haystack = haystack + literal(" ") + func.coalesce(field, "")
            statement = statement.where(
                func.lower(haystack).contains(search.strip().lower(), autoescape=True)
            )
        if page is not None:
            total = session.execute(
                select(func.count()).select_from(
                    statement.order_by(None).with_only_columns(Tool.id).subquery()
                )
            ).scalar_one()
            page = max(1, min(page, (total + size - 1) // size))
            statement = statement.offset((page - 1) * size).limit(size)
        result = []
        for tool, owner_id, owner_name in session.execute(statement):
            owned = owner_id == user.id
            result.append(
                {
                    "id": tool.id,
                    "name": tool.filename[:-3],
                    "project": tool.project,
                    "title": tool.display_name or tool.filename[:-3],
                    "display_name": tool.display_name,
                    "description": tool.description or "",
                    "tags": tool.tags or "",
                    "creator": owner_name if owner_name is not None else tool.creator or "",
                    "version": tool.current_version,
                    "owned": owned,
                    "can_run": projects is None or tool.project in projects,
                }
            )
        return result if page is None else (result, total, page)


def publish(user, body: MarketPublish):
    user = require_active_user(user)
    try:
        validate_tool_entrypoint(body.content)
    except (ValueError, SyntaxError) as exc:
        raise HTTPException(422, str(exc)) from exc
    project = f"user_{user.id}"
    # Storage verifies ownership under the same lock as the version update.
    result = tool_lifecycle_service.publish_tool(
        Actor(type="user", id=str(user.id), name=user.username, scopes={TOOL_PUBLISH}),
        project,
        body.name,
        body.content,
        expected_version=body.expected_version,
        market_owner_id=user.id,
    )
    if not result.success:
        status = {"permission_denied": 403, "version_conflict": 409, "storage_error": 503}
        raise HTTPException(status.get(result.code, 422), result.message)
    return {
        "tool_id": result.data["tool_id"],
        "project": project,
        "version": result.data.get("version"),
        "url": result.data.get("url"),
        "success": True,
    }


def source(user, tid):
    user = require_active_user(user)
    with db_manager.session_scope() as session:
        market = session.get(MarketTool, tid)
        tool = session.get(Tool, tid)
        if not tool or not market or market.owner_id != user.id:
            raise HTTPException(403, "只能编辑自己的工具")
        version = session.exec(
            select(ToolVersion).where(
                ToolVersion.tool_id == tid,
                ToolVersion.version == tool.current_version,
                ToolVersion.status == "published",
            )
        ).first()
        if not version:
            raise HTTPException(404, "工具版本不存在")
        return {"name": tool.filename[:-3], "content": version.content, "version": version.version}
