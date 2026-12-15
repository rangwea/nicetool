"""运营菜单和一级菜单管理，访问仍使用实时项目授权。"""

from datetime import datetime

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlmodel import select

from core.database import db_manager
from models.operations import (
    OperationsGroup,
    OperationsGroupUpdate,
    OperationsMenu,
    OperationsMenuGroup,
    OperationsMenuUpdate,
)
from models.tool import Tool, ToolVersion
from service.access_control_service import allowed_projects, require_active_user
from service.tool_queries import published_tools_statement

# Compatibility for legacy API callers; current domains use the public helpers.
_user = require_active_user
_published = published_tools_statement


def _row(menu, tool, group=None):
    return {
        "tool_id": tool.id,
        "menu_name": menu.menu_name
        or tool.display_name
        or tool.filename.removesuffix(".py"),
        "group_id": group.id if group else None,
        "menu_group": group.name if group else "",
        "group_sort_order": group.sort_order if group else 0,
        "sort_order": menu.sort_order,
        "enabled": menu.enabled,
        "project": tool.project,
        "tool_name": tool.filename.removesuffix(".py"),
        "version": tool.current_version,
    }


def _group_for(session, tool_id):
    link = session.get(OperationsMenuGroup, tool_id)
    return (
        session.get(OperationsGroup, link.group_id) if link and link.group_id else None
    )


def migrate_legacy_groups():
    """幂等迁移旧字符串分组；已有归属记录（含已清空的记录）不会重建。"""
    with db_manager.session_scope() as session:
        for menu, tool in session.exec(
            select(OperationsMenu, Tool).join(Tool, Tool.id == OperationsMenu.tool_id)
        ).all():
            if session.get(OperationsMenuGroup, menu.tool_id):
                continue
            name = menu.menu_group.strip() or tool.project
            group = session.exec(
                select(OperationsGroup).where(OperationsGroup.name == name)
            ).first()
            if not group:
                try:
                    with session.begin_nested():
                        group = OperationsGroup(name=name, updated_by=menu.updated_by)
                        session.add(group)
                        session.flush()
                except IntegrityError:
                    group = session.exec(
                        select(OperationsGroup).where(OperationsGroup.name == name)
                    ).one()
            # Lock the legacy row so parallel startup migrations cannot add duplicate links.
            session.exec(
                select(OperationsMenu)
                .where(OperationsMenu.tool_id == menu.tool_id)
                .with_for_update()
            ).first()
            if not session.get(OperationsMenuGroup, menu.tool_id):
                session.add(
                    OperationsMenuGroup(tool_id=menu.tool_id, group_id=group.id)
                )
                session.flush()


def list_menus(user):
    user = _user(user)
    projects = allowed_projects(user)
    statement = (
        select(OperationsMenu, Tool, OperationsGroup)
        .join(Tool, OperationsMenu.tool_id == Tool.id)
        .join(
            ToolVersion,
            (ToolVersion.tool_id == Tool.id)
            & (ToolVersion.version == Tool.current_version)
            & (ToolVersion.status == "published"),
        )
        .join(OperationsMenuGroup, OperationsMenuGroup.tool_id == Tool.id)
        .join(OperationsGroup, OperationsGroup.id == OperationsMenuGroup.group_id)
        .where(OperationsMenu.enabled.is_(True), OperationsGroup.enabled.is_(True))
    )
    if projects is not None:
        statement = statement.where(Tool.project.in_(projects))
    with db_manager.session_scope() as session:
        rows = [
            _row(menu, tool, group)
            for menu, tool, group in session.exec(statement).all()
        ]
    return sorted(
        rows,
        key=lambda r: (
            r["group_sort_order"],
            r["menu_group"],
            r["group_id"],
            r["sort_order"],
            r["menu_name"],
            r["tool_id"],
        ),
    )


def get_menu(user, tool_id):
    user = _user(user)
    with db_manager.session_scope() as session:
        menu = session.get(OperationsMenu, tool_id)
        tool = session.exec(_published().where(Tool.id == tool_id)).first()
        group = _group_for(session, tool_id)
        if not menu or not menu.enabled or not tool or not group or not group.enabled:
            raise HTTPException(404, "工具或一级菜单未上架")
        projects = allowed_projects(user)
        if projects is not None and tool.project not in projects:
            raise HTTPException(403, "没有该项目的访问权限")
        return _row(menu, tool, group)


def get_config(user, tool_id):
    _user(user, admin=True)
    with db_manager.session_scope() as session:
        tool = session.get(Tool, tool_id)
        if not tool:
            raise HTTPException(404, "工具不存在")
        menu = session.get(OperationsMenu, tool_id)
        return _row(
            menu or OperationsMenu(tool_id=tool_id, enabled=False, updated_by=0),
            tool,
            _group_for(session, tool_id),
        )


def save_config(user, tool_id, body: OperationsMenuUpdate):
    user = _user(user, admin=True)
    with db_manager.session_scope() as session:
        tool = session.get(Tool, tool_id)
        if not tool:
            raise HTTPException(404, "工具不存在")
        if (
            body.enabled
            and not session.exec(_published().where(Tool.id == tool_id)).first()
        ):
            raise HTTPException(409, "请先发布工具正式版本，再发布到运营")
        # Serialize association changes against group deletion.
        group = (
            session.exec(
                select(OperationsGroup)
                .where(OperationsGroup.id == body.group_id)
                .with_for_update()
            ).first()
            if body.group_id
            else None
        )
        if body.group_id and not group:
            raise HTTPException(404, "一级菜单不存在")
        if body.enabled and (not group or not group.enabled):
            raise HTTPException(409, "请选择已启用的一级菜单")
        menu = session.get(OperationsMenu, tool_id) or OperationsMenu(
            tool_id=tool_id, updated_by=user.id
        )
        menu.menu_name = body.menu_name.strip()
        menu.menu_group = group.name if group else ""
        menu.sort_order = body.sort_order
        menu.enabled = body.enabled
        menu.updated_by = user.id
        menu.updated_at = datetime.now()
        session.add(menu)
        link = session.get(OperationsMenuGroup, tool_id) or OperationsMenuGroup(
            tool_id=tool_id
        )
        link.group_id = group.id if group else None
        session.add(link)
        return _row(menu, tool, group)


def list_groups(user):
    _user(user, admin=True)
    with db_manager.session_scope() as session:
        groups = session.exec(
            select(OperationsGroup).order_by(
                OperationsGroup.sort_order, OperationsGroup.name, OperationsGroup.id
            )
        ).all()
        return [group.model_dump() for group in groups]


def save_group(user, body: OperationsGroupUpdate, group_id=None):
    user = _user(user, admin=True)
    name = body.name.strip()
    if not name:
        raise HTTPException(400, "一级菜单名称不能为空")
    try:
        with db_manager.session_scope() as session:
            group = (
                session.get(OperationsGroup, group_id)
                if group_id
                else OperationsGroup(name=name, updated_by=user.id)
            )
            if not group:
                raise HTTPException(404, "一级菜单不存在")
            group.name, group.sort_order, group.enabled = (
                name,
                body.sort_order,
                body.enabled,
            )
            group.updated_by, group.updated_at = user.id, datetime.now()
            session.add(group)
            session.flush()
            return group.model_dump()
    except IntegrityError:
        raise HTTPException(409, "一级菜单名称已存在") from None


def delete_group(user, group_id):
    _user(user, admin=True)
    with db_manager.session_scope() as session:
        group = session.exec(
            select(OperationsGroup)
            .where(OperationsGroup.id == group_id)
            .with_for_update()
        ).first()
        if not group:
            raise HTTPException(404, "一级菜单不存在")
        if session.exec(
            select(OperationsMenu)
            .join(Tool, Tool.id == OperationsMenu.tool_id)
            .join(
                OperationsMenuGroup,
                OperationsMenuGroup.tool_id == OperationsMenu.tool_id,
            )
            .where(
                OperationsMenuGroup.group_id == group_id,
                OperationsMenu.enabled.is_(True),
            )
        ).first():
            raise HTTPException(409, "请先迁移或下架该菜单下的工具")
        for link in session.exec(
            select(OperationsMenuGroup).where(OperationsMenuGroup.group_id == group_id)
        ).all():
            link.group_id = None
            session.add(link)
        session.delete(group)
        return {"success": True}
