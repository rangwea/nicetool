"""工作台配置：基本信息、成员、菜单分组和工具引用。"""

from fastapi import HTTPException
from nicegui import ui
from sqlmodel import select

from component.admin_form import style_admin_form
from component.admin_table import admin_table
from core.auth.ui_session import authenticated_user as _user
from core.database import db_manager
from core.i18n import template, tr
from core.settings import settings
from models.auth import AuthUser
from models.workspace import WorkspaceGroupUpdate, WorkspaceItemUpdate, WorkspaceUpdate
from public.admin.base_controller import BaseController, Menu
from service import market_service, workspace_service


def guarded(action):
    try:
        return action()
    except (HTTPException, ValueError) as exc:
        ui.notify(tr(str(getattr(exc, "detail", exc))), type="negative")
        return None


def integer_order(value):
    try:
        number = float(value or 0)
    except (TypeError, ValueError) as exc:
        raise ValueError(tr("排序必须为整数")) from exc
    if not number.is_integer():
        raise ValueError(tr("排序必须为整数"))
    return int(number)


class WorkspaceManagementController(BaseController):
    def menu(self):
        return Menu(icon="dashboard_customize", label=tr("工作台管理"), color="primary")

    def render(self):
        with ui.column().classes(
            "admin-workspace workspace-management-page w-full gap-3"
        ):
            with ui.column().classes("workspace-page-heading w-full gap-1"):
                ui.label(tr("工作台管理")).classes("app-page-title")
                ui.label(
                    tr("配置工具集合、菜单及访问用户；工具仍独立校验项目权限。")
                ).classes("text-sm text-gray-500")

            def edit(row=None):
                workspace_service.identity(_user(), True)
                with db_manager.session_scope() as session:
                    users = {
                        u.id: u.username
                        for u in session.exec(
                            select(AuthUser).where(AuthUser.is_active.is_(True))
                        ).all()
                    }
                with ui.dialog() as dialog, ui.card().classes("w-full gap-3"):
                    ui.label(tr("编辑工作台") if row else tr("新增工作台")).classes(
                        "text-lg font-semibold"
                    )
                    name = ui.input(tr("名称"), value=row["name"] if row else "").classes(
                        "w-full"
                    )
                    description = ui.textarea(
                        tr("描述"), value=row["description"] if row else ""
                    ).classes("w-full")
                    icon = ui.input(
                        tr("图标（Material icon）"),
                        value=row["icon"] if row else "dashboard",
                    ).classes("w-full")
                    order = ui.number(
                        tr("排序"), value=row["sort_order"] if row else 0, step=1
                    ).classes("w-full")
                    public = ui.switch(
                        tr("所有登录用户可见"), value=row["public"] if row else True
                    )
                    members = (
                        ui.select(
                            users,
                            label=tr("指定用户"),
                            multiple=True,
                            value=row.get("user_ids", []) if row else [],
                        )
                        .props("use-chips")
                        .classes("w-full")
                    )
                    members.bind_visibility_from(
                        public, "value", backward=lambda value: not value
                    )
                    enabled = ui.switch(
                        tr("启用工作台"), value=row["enabled"] if row else True
                    )

                    def save():
                        def action():
                            workspace_service.save_workspace(
                                _user(),
                                WorkspaceUpdate(
                                    name=name.value or "",
                                    description=description.value or "",
                                    icon=icon.value or "dashboard",
                                    sort_order=integer_order(order.value),
                                    public=public.value,
                                    enabled=enabled.value,
                                    user_ids=members.value or [],
                                ),
                                row["id"] if row else None,
                            )
                            dialog.close()
                            listing.refresh()

                        guarded(action)

                    with ui.row().classes("w-full justify-end gap-2"):
                        ui.button(tr("取消"), on_click=dialog.close).props("outline")
                        ui.button(tr("保存"), on_click=save)
                style_admin_form(dialog)
                dialog.open()

            def configure(row):
                wid = row["id"]
                with (
                    ui.dialog() as dialog,
                    ui.card().classes(
                        "workspace-menu-dialog w-full max-w-5xl p-4 gap-3"
                    ),
                ):
                    with ui.row().classes("w-full justify-between items-center"):
                        ui.label(row["name"] + tr(" · 菜单配置")).classes(
                            "text-lg font-semibold"
                        )
                        ui.button(icon="close", on_click=dialog.close).props(
                            tr("flat round dense aria-label=关闭")
                        )

                    def group_form(group=None):
                        with ui.dialog() as form, ui.card().classes("w-full gap-3"):
                            ui.label(tr("编辑分组") if group else tr("新增分组")).classes(
                                "text-lg font-semibold"
                            )
                            name = ui.input(
                                tr("分组名称"), value=group["name"] if group else ""
                            ).classes("w-full")
                            order = ui.number(
                                tr("排序"),
                                value=group["sort_order"] if group else 0,
                                step=1,
                            ).classes("w-full")
                            enabled = ui.switch(
                                tr("启用"), value=group["enabled"] if group else True
                            )

                            def save():
                                def action():
                                    workspace_service.save_group(
                                        _user(),
                                        wid,
                                        WorkspaceGroupUpdate(
                                            name=name.value or "",
                                            sort_order=integer_order(order.value),
                                            enabled=enabled.value,
                                        ),
                                        group["id"] if group else None,
                                    )
                                    form.close()
                                    contents.refresh()

                                guarded(action)

                            with ui.row().classes("w-full justify-end gap-2"):
                                ui.button(tr("取消"), on_click=form.close).props("outline")
                                ui.button(tr("保存"), on_click=save)
                        style_admin_form(form)
                        form.open()

                    def item_form(item=None, parent_group_id=None):
                        groups = workspace_service.groups(_user(), wid)
                        tools = market_service.catalog(_user())
                        assigned = {
                            menu["tool_id"]
                            for menu in workspace_service.items(_user(), wid, True)
                        }
                        options = {
                            t["id"]: t["title"] + " · " + t["project"]
                            for t in tools
                            if item or t["id"] not in assigned
                        }
                        if item and item["tool_id"] not in options:
                            options[item["tool_id"]] = (
                                item["project"] + "/" + item["tool_name"] + tr("（未发布）")
                            )
                        with ui.dialog() as form, ui.card().classes("w-full gap-3"):
                            ui.label(tr("编辑菜单") if item else tr("新增菜单")).classes(
                                "text-lg font-semibold"
                            )
                            tool = (
                                ui.select(
                                    options,
                                    label=tr("工具"),
                                    value=item["tool_id"] if item else None,
                                )
                                .props("use-input")
                                .classes("w-full")
                            )
                            if item:
                                tool.disable()
                            elif not options:
                                ui.label(
                                    tr("暂无可添加的工具，已配置的工具请编辑原菜单。")
                                ).classes("text-xs text-gray-500")
                            group = ui.select(
                                {g["id"]: g["name"] for g in groups},
                                label=tr("菜单分组"),
                                value=item["group_id"] if item else parent_group_id,
                            ).classes("w-full")
                            name = ui.input(
                                tr("菜单名称（留空使用工具标题）"),
                                value=item["menu_name"] if item else "",
                            ).classes("w-full")
                            order = ui.number(
                                tr("排序"), value=item["sort_order"] if item else 0, step=1
                            ).classes("w-full")
                            enabled = ui.switch(
                                tr("启用"), value=item["enabled"] if item else True
                            )

                            def save():
                                def action():
                                    workspace_service.save_item(
                                        _user(),
                                        wid,
                                        WorkspaceItemUpdate(
                                            tool_id=tool.value or 0,
                                            group_id=group.value or 0,
                                            name=name.value or "",
                                            sort_order=integer_order(order.value),
                                            enabled=enabled.value,
                                        ),
                                        create_only=item is None,
                                    )
                                    form.close()
                                    contents.refresh()

                                guarded(action)

                            with ui.row().classes("w-full justify-end gap-2"):
                                ui.button(tr("取消"), on_click=form.close).props("outline")
                                save_button = ui.button(tr("保存"), on_click=save)
                                if not item and not options:
                                    save_button.disable()
                        style_admin_form(form)
                        form.open()

                    with ui.row().classes("w-full justify-end gap-2"):
                        ui.button(tr("新增分组"), on_click=lambda: guarded(group_form))

                    @ui.refreshable
                    def contents():
                        groups = workspace_service.groups(_user(), wid)
                        menus = workspace_service.items(_user(), wid, True)
                        if not groups:
                            with ui.column().classes(
                                "app-empty-state w-full items-center gap-2"
                            ):
                                ui.icon("account_tree").classes(
                                    "text-4xl text-gray-300"
                                )
                                ui.label(tr("暂无菜单分组")).classes("text-sm font-medium")
                                ui.label(
                                    tr("先新增分组，再在分组下添加指向工具的菜单")
                                ).classes("text-xs text-gray-500")
                            return
                        with ui.column().classes("workspace-menu-tree w-full gap-2"):
                            for group in groups:
                                children = [
                                    item
                                    for item in menus
                                    if item["group_id"] == group["id"]
                                ]
                                expansion = (
                                    ui.expansion(group["name"], value=True)
                                    .props("dense")
                                    .classes(
                                        "workspace-tree-group w-full border border-gray-100 rounded-lg"
                                    )
                                )
                                with (
                                    expansion.add_slot("header"),
                                    ui.row().classes(
                                        "workspace-tree-header w-full items-center gap-2 flex-nowrap"
                                    ),
                                ):
                                    ui.icon("folder_open").classes(
                                        "text-primary text-lg"
                                    )
                                    ui.label(group["name"]).classes(
                                        "font-semibold flex-1 min-w-0"
                                    )
                                    ui.label(
                                        tr("{} 个菜单 · 排序 {}").format(len(children), group['sort_order'])
                                    ).classes("text-xs text-gray-500")
                                    if not group["enabled"]:
                                        ui.badge(tr("停用")).props("color=grey")
                                    ui.button(
                                        tr("新增菜单"),
                                        on_click=lambda _, gid=group["id"]: guarded(
                                            lambda: item_form(parent_group_id=gid)
                                        ),
                                    ).props("flat dense color=primary").on(
                                        "click",
                                        js_handler="event => event.stopPropagation()",
                                    )
                                    remove_group_button = (
                                        ui.button(
                                            tr("移除分组"),
                                            on_click=lambda _, gid=group["id"]: guarded(
                                                lambda: (
                                                    workspace_service.delete_group(
                                                        _user(), wid, gid
                                                    ),
                                                    contents.refresh(),
                                                )
                                            ),
                                        )
                                        .props("flat dense color=negative")
                                        .on(
                                            "click",
                                            js_handler="event => event.stopPropagation()",
                                        )
                                    )
                                    if children:
                                        remove_group_button.disable()
                                        remove_group_button.tooltip(
                                            tr("请先移除或移出该分组下的菜单")
                                        )
                                    ui.button(
                                        tr("编辑分组"),
                                        on_click=lambda _, g=group: guarded(
                                            lambda: group_form(g)
                                        ),
                                    ).props("flat dense color=primary").on(
                                        "click",
                                        js_handler="event => event.stopPropagation()",
                                    )
                                with (
                                    expansion,
                                    ui.column().classes(
                                        "workspace-tree-children w-full gap-0"
                                    ),
                                ):
                                    if not children:
                                        ui.label(
                                            tr("暂无菜单，点击上方“新增菜单”选择工具")
                                        ).classes("text-xs text-gray-500 px-3 py-4")
                                    for item in children:
                                        with ui.row().classes(
                                            "workspace-tree-menu w-full items-center gap-3 flex-nowrap py-2"
                                        ):
                                            ui.icon("subdirectory_arrow_right").classes(
                                                "text-gray-400 text-base shrink-0"
                                            )
                                            with ui.column().classes(
                                                "flex-1 min-w-0 gap-0"
                                            ):
                                                ui.label(item["menu_name"]).classes(
                                                    "text-sm font-medium break-words"
                                                )
                                                ui.label(
                                                    tr("工具：{}/{}").format(item['project'], item['tool_name'])
                                                ).classes(
                                                    "text-xs text-gray-500 break-all"
                                                )
                                            ui.label(
                                                tr("排序 {}").format(item['sort_order'])
                                            ).classes("text-xs text-gray-500")
                                            ui.badge(
                                                tr("启用") if item["enabled"] else tr("停用")
                                            ).props(
                                                "color=positive"
                                                if item["enabled"]
                                                else "color=grey"
                                            )
                                            ui.button(
                                                tr("编辑菜单"),
                                                on_click=lambda _, menu=item: guarded(
                                                    lambda: item_form(menu)
                                                ),
                                            ).props("flat dense color=primary")
                                            ui.button(
                                                tr("移除"),
                                                on_click=lambda _, tid=item["tool_id"]: (
                                                    guarded(
                                                        lambda: (
                                                            workspace_service.remove_item(
                                                                _user(), wid, tid
                                                            ),
                                                            contents.refresh(),
                                                        )
                                                    )
                                                ),
                                            ).props("flat dense color=negative")

                    contents()
                dialog.open()

            with ui.card().classes("admin-content-card w-full").props("flat"):
                with ui.row().classes("admin-content-actions w-full justify-end"):
                    ui.button(tr("新增工作台"), on_click=lambda: guarded(edit))

                @ui.refreshable
                def listing():
                    rows = workspace_service.list_workspaces(_user(), True)
                    table = admin_table(
                        columns=[
                            {"name": k, "field": k, "label": v, "align": "left"}
                            for k, v in [
                                ("name", tr("工作台")),
                                ("description", tr("描述")),
                                ("public", tr("全员可见")),
                                ("enabled", tr("启用")),
                                ("actions", tr("操作")),
                            ]
                        ],
                        rows=rows,
                        row_key="id",
                        pagination={"rowsPerPage": 10},
                    ).classes("w-full")
                    table.add_slot(
                        "body-cell-public",
                        template('<q-td :props="props">{{ props.row.public ? "是" : "否" }}</q-td>'),
                    )
                    table.add_slot(
                        "body-cell-enabled",
                        template("<q-td :props=\"props\"><q-badge :color=\"props.row.enabled ? 'positive' : 'grey'\" :label=\"props.row.enabled ? '启用' : '停用'\" /></q-td>"),
                    )
                    table.add_slot(
                        "body-cell-actions",
                        template("""<q-td :props="props"><q-btn flat dense label="编辑" color="primary" @click="$parent.$emit('edit', props.row)"/><q-btn flat dense label="菜单配置" color="primary" @click="$parent.$emit('configure', props.row)"/><q-btn flat dense label="打开工作台" color="primary" :disable="!props.row.enabled" @click="$parent.$emit('open-workspace', props.row)"/></q-td>"""),
                    )
                    table.on("edit", lambda e: guarded(lambda: edit(e.args)))
                    table.on("configure", lambda e: guarded(lambda: configure(e.args)))

                    def open_workspace(event):
                        def action():
                            workspace_service.items(_user(), event.args["id"])
                            ui.navigate.to(
                                settings.path_for(f"/workspaces/{event.args['id']}")
                            )

                        guarded(action)

                    table.on("open-workspace", open_workspace)

                listing()


workspace_management_controller = WorkspaceManagementController()
