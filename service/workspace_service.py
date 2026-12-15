"""可配置工作台，始终实时校验账号、工作台与工具权限。"""

from fastapi import HTTPException
from sqlalchemy import delete
from sqlalchemy.exc import IntegrityError
from sqlmodel import select

from core.database import db_manager
from models.auth import AuthUser
from models.tool import Tool
from models.workspace import (
    Workspace,
    WorkspaceGroup,
    WorkspaceGroupUpdate,
    WorkspaceItem,
    WorkspaceItemUpdate,
    WorkspaceMember,
    WorkspaceUpdate,
)
from service.access_control_service import allowed_projects, require_active_user
from service.tool_queries import published_tools_statement


def identity(user, admin=False):
    return require_active_user(user, admin=admin)


def _workspace(session, user, wid, admin=False):
    row = session.get(Workspace, wid)
    if not row:
        raise HTTPException(404, "工作台不存在")
    if (
        not admin
        and user.role != "admin"
        and (
            not row.enabled
            or (not row.public and not session.get(WorkspaceMember, (wid, user.id)))
        )
    ):
        raise HTTPException(403, "没有该工作台的访问权限")
    if not admin and not row.enabled:
        raise HTTPException(404, "工作台已停用")
    return row


def list_workspaces(user, admin=False):
    user = identity(user, admin)
    with db_manager.session_scope() as session:
        statement = select(Workspace).order_by(Workspace.sort_order, Workspace.id)
        if not admin:
            statement = statement.where(Workspace.enabled.is_(True))
            if user.role != "admin":
                memberships = select(WorkspaceMember.workspace_id).where(
                    WorkspaceMember.user_id == user.id
                )
                statement = statement.where(Workspace.public.is_(True) | Workspace.id.in_(memberships))
        result = [row.model_dump() for row in session.exec(statement)]
        if admin:
            members = {row["id"]: [] for row in result}
            for wid, uid in session.exec(select(WorkspaceMember.workspace_id, WorkspaceMember.user_id)):
                if wid in members:
                    members[wid].append(uid)
            for row in result:
                row["user_ids"] = members[row["id"]]
    return result


def save_workspace(user, body: WorkspaceUpdate, wid=None):
    identity(user, True)
    if not body.name.strip():
        raise HTTPException(422, "名称不能为空")
    with db_manager.session_scope() as session:
        row = _workspace(session, user, wid, True) if wid else Workspace(name=body.name)
        for key, value in body.model_dump(exclude={"user_ids"}).items():
            setattr(row, key, value.strip() if isinstance(value, str) else value)
        for uid in set(body.user_ids):
            if not session.get(AuthUser, uid):
                raise HTTPException(422, "指定用户不存在")
        session.add(row)
        session.flush()
        session.exec(
            delete(WorkspaceMember).where(WorkspaceMember.workspace_id == row.id)
        )
        for uid in set(body.user_ids):
            session.add(WorkspaceMember(workspace_id=row.id, user_id=uid))
        return row.model_dump()


def groups(user, wid):
    user = identity(user, True)
    with db_manager.session_scope() as session:
        _workspace(session, user, wid, True)
        return [
            g.model_dump()
            for g in session.exec(
                select(WorkspaceGroup)
                .where(WorkspaceGroup.workspace_id == wid)
                .order_by(WorkspaceGroup.sort_order, WorkspaceGroup.id)
            ).all()
        ]


def save_group(user, wid, body: WorkspaceGroupUpdate, gid=None):
    user = identity(user, True)
    if not body.name.strip():
        raise HTTPException(422, "名称不能为空")
    with db_manager.session_scope() as session:
        _workspace(session, user, wid, True)
        row = (
            session.get(WorkspaceGroup, gid)
            if gid
            else WorkspaceGroup(workspace_id=wid, name=body.name)
        )
        if not row or row.workspace_id != wid:
            raise HTTPException(404, "菜单分组不存在")
        for key, value in body.model_dump().items():
            setattr(row, key, value.strip() if isinstance(value, str) else value)
        session.add(row)
        session.flush()
        return row.model_dump()


def items(user, wid, admin=False, *, tool_id=None):
    return workspace_menu(user, wid, admin, tool_id=tool_id)[1]


def workspace_menu(user, wid, admin=False, *, tool_id=None):
    user = identity(user, admin)
    projects = allowed_projects(user) if not admin else None
    with db_manager.session_scope() as session:
        workspace = _workspace(session, user, wid, admin)
        statement = (
            select(WorkspaceItem, WorkspaceGroup, Tool)
            .join(WorkspaceGroup, WorkspaceGroup.id == WorkspaceItem.group_id)
            .join(Tool, Tool.id == WorkspaceItem.tool_id)
            .where(WorkspaceItem.workspace_id == wid)
        )
        if tool_id is not None:
            statement = statement.where(WorkspaceItem.tool_id == tool_id)
        if not admin:
            statement = statement.where(
                WorkspaceItem.enabled.is_(True),
                WorkspaceGroup.enabled.is_(True),
                Tool.id.in_(published_tools_statement().with_only_columns(Tool.id)),
            )
            if projects is not None:
                statement = statement.where(Tool.project.in_(projects))
        rows = session.exec(statement.order_by(
            WorkspaceGroup.sort_order, WorkspaceGroup.id,
            WorkspaceItem.sort_order, WorkspaceItem.tool_id,
        )).all()
        return workspace.model_dump(), [
            {
                "tool_id": tool.id,
                "menu_name": item.name or tool.display_name or tool.filename[:-3],
                "menu_group": group.name,
                "group_id": group.id,
                "project": tool.project,
                "tool_name": tool.filename[:-3],
                "sort_order": item.sort_order,
                "enabled": item.enabled,
            }
            for item, group, tool in rows
        ]


def delete_group(user, wid, gid):
    user = identity(user, True)
    with db_manager.session_scope() as session:
        _workspace(session, user, wid, True)
        group = session.exec(
            select(WorkspaceGroup).where(WorkspaceGroup.id == gid).with_for_update()
        ).first()
        if not group or group.workspace_id != wid:
            raise HTTPException(404, "菜单分组不存在")
        if session.exec(
            select(WorkspaceItem).where(
                WorkspaceItem.workspace_id == wid, WorkspaceItem.group_id == gid
            )
        ).first():
            raise HTTPException(409, "请先移除或移出该分组下的菜单")
        session.delete(group)


def save_item(user, wid, body: WorkspaceItemUpdate, *, create_only=False):
    user = identity(user, True)
    with db_manager.session_scope() as session:
        _workspace(session, user, wid, True)
        group = session.exec(
            select(WorkspaceGroup)
            .where(WorkspaceGroup.id == body.group_id)
            .with_for_update()
        ).first()
        if not group or group.workspace_id != wid:
            raise HTTPException(422, "请选择当前工作台的菜单分组")
        row = session.get(WorkspaceItem, (wid, body.tool_id))
        if create_only and row:
            raise HTTPException(409, "该工具已有菜单，请编辑已有菜单")
        if (row is None or body.enabled) and not session.exec(
            published_tools_statement().where(Tool.id == body.tool_id)
        ).first():
            raise HTTPException(422, "只能添加已发布工具")
        row = row or WorkspaceItem(workspace_id=wid, **body.model_dump())
        for key, value in body.model_dump().items():
            setattr(row, key, value)
        session.add(row)
        return row.model_dump()


def remove_item(user, wid, tid):
    user = identity(user, True)
    with db_manager.session_scope() as session:
        _workspace(session, user, wid, True)
        session.exec(
            delete(WorkspaceItem).where(
                WorkspaceItem.workspace_id == wid, WorkspaceItem.tool_id == tid
            )
        )


def get_item(user, wid, tid):
    for row in items(user, wid, tool_id=tid):
        if row["tool_id"] == tid:
            return row
    raise HTTPException(404, "工具未上架或无访问权限")


def migrate_legacy_workspaces():
    """将历史运营菜单一次性复制为普通工作台；新安装不创建专用工作台。"""
    from models.operations import OperationsGroup, OperationsMenu, OperationsMenuGroup

    try:
        with db_manager.session_scope() as session:
            workspace = session.exec(
                select(Workspace)
                .where(Workspace.legacy_key.in_(["operations", "operations_migrated"]))
                .with_for_update()
            ).first()
            if workspace and workspace.legacy_key == "operations_migrated":
                return workspace.id
            legacy_groups = session.exec(
                select(OperationsGroup).order_by(OperationsGroup.id)
            ).all()
            if not workspace and not legacy_groups:
                return None
            if not workspace:
                workspace = Workspace(
                    name="运营工作台",
                    description="运营工具集合",
                    legacy_key="operations",
                )
                session.add(workspace)
                session.flush()
            group_ids = {}
            for old in legacy_groups:
                group = WorkspaceGroup(
                    workspace_id=workspace.id,
                    name=old.name,
                    sort_order=old.sort_order,
                    enabled=old.enabled,
                )
                session.add(group)
                session.flush()
                group_ids[old.id] = group.id
            for menu, link in session.exec(
                select(OperationsMenu, OperationsMenuGroup).join(
                    OperationsMenuGroup,
                    OperationsMenuGroup.tool_id == OperationsMenu.tool_id,
                )
            ).all():
                if link.group_id not in group_ids or not session.get(
                    Tool, menu.tool_id
                ):
                    continue
                if not session.get(WorkspaceItem, (workspace.id, menu.tool_id)):
                    session.add(
                        WorkspaceItem(
                            workspace_id=workspace.id,
                            tool_id=menu.tool_id,
                            group_id=group_ids[link.group_id],
                            name=menu.menu_name,
                            sort_order=menu.sort_order,
                            enabled=menu.enabled,
                        )
                    )
            workspace.legacy_key = "operations_migrated"
            session.add(workspace)
            return workspace.id
    except IntegrityError:
        # A concurrent startup worker may already have committed the migration.
        with db_manager.session_scope() as session:
            row = session.exec(
                select(Workspace).where(Workspace.legacy_key == "operations_migrated")
            ).first()
            if row:
                return row.id
        raise


def ensure_default():
    """Compatibility for old links and preview fixtures, without a special workspace."""
    return migrate_legacy_workspaces()
