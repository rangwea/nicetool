"""工作台：分组菜单、多标签及原生工具内容容器。"""

import asyncio
from collections import defaultdict

from fastapi import HTTPException, Request
from nicegui import run, ui

from component.auth_user import render_current_user
from component.brand_logo import render_brand_logo
from component.content_loading import (
    delayed_loading,
    load_section,
    render_content_loading,
)
from component.operations_tabs import OperationsTabs
from component.workspace_tool_panel import WorkspaceToolPanel
from core.auth.dependencies import require_user
from core.i18n import LocalizedPage, language_switch, tr
from core.settings import settings
from public.user.tools import render_project_tool
from service import workspace_service


@LocalizedPage("/operations/")
def operations(request: Request, tool: int | None = None):
    require_user(request)
    ui.navigate.to(settings.path_for("/workspaces"))


async def render_workspace(request: Request, wid: int, tool: int | None = None):
    user = require_user(request)
    workspace, menus = await run.io_bound(workspace_service.workspace_menu, user, wid)
    selected = next((row for row in menus if row["tool_id"] == tool), None)
    if tool is not None and selected is None:
        raise HTTPException(404, tr("工具未发布或无访问权限"))
    selected = selected or (menus[0] if menus else None)
    tabs = OperationsTabs()
    menu_by_id = {row["tool_id"]: row for row in menus}
    frames = {}
    menu_buttons = {}
    if selected:
        tabs.open(selected["tool_id"])

    def sync_view():
        for tool_id, frame in frames.items():
            frame.set_visibility(tool_id == tabs.active_id)
        empty_view.set_visibility(tabs.active_id is None)
        for tool_id, button in menu_buttons.items():
            button.props("color=primary" if tool_id == tabs.active_id else "color=grey-8")
            button.classes(
                remove="bg-blue-50 text-blue-700 text-gray-600 hover:bg-gray-50"
            )
            button.classes(
                add="bg-blue-50 text-blue-700"
                if tool_id == tabs.active_id
                else "text-gray-600 hover:bg-gray-50"
            )
        tab_bar.refresh()

    activation = 0

    async def activate(tool_id):
        nonlocal activation
        activation += 1
        generation = activation
        try:
            row = await run.io_bound(workspace_service.get_item, require_user(request), wid, tool_id)
        except HTTPException as exc:
            ui.notify(tr(str(exc.detail)), type="negative")
            return
        if generation != activation or tool_area.is_deleted:
            return
        tabs.open(tool_id)
        if tool_id not in frames:
            with tool_area:
                frames[tool_id] = WorkspaceToolPanel()
            sync_view()
            await load_panel(tool_id, frames[tool_id], row)
        else:
            sync_view()

    async def load_panel(tool_id, panel, row):
        async def render():
            with panel:
                loading = render_content_loading(tr("正在打开工具"))
                loading.set_visibility(False)
            try:
                with panel:
                    async with delayed_loading(lambda: loading.set_visibility(True)):
                        await render_project_tool(
                            request,
                            row["project"],
                            row["tool_name"],
                            show_header=False,
                            embedded=True,
                        )
            finally:
                if not panel.is_deleted:
                    loading.delete()

        with panel:
            task = asyncio.create_task(render(), name=f"workspace-tool-{tool_id}")
        try:
            await task
        except asyncio.CancelledError:
            if not panel.is_deleted:
                raise

    def close_tab(tool_id):
        nonlocal activation
        activation += 1
        tabs.close(tool_id)
        frame = frames.pop(tool_id, None)
        if frame is not None:
            frame.delete()
        sync_view()

    @ui.refreshable
    def tab_bar():
        if not tabs.open_ids:
            return
        with (
            ui.row()
            .classes(
                "operations-tabs w-full items-center gap-1 flex-nowrap overflow-x-auto"
            )
            .props(tr("role=tablist aria-label=已打开工具"))
        ):
            for tool_id in tabs.open_ids:
                current = menu_by_id[tool_id]
                with ui.row().classes(
                    "operations-tab items-center gap-1 flex-nowrap "
                    + ("operations-tab-active" if tool_id == tabs.active_id else "")
                ):
                    ui.button(
                        current["menu_name"],
                        on_click=lambda _, tid=tool_id: activate(tid),
                    ).props(
                        f"flat no-caps role=tab aria-selected={str(tool_id == tabs.active_id).lower()}"
                    ).classes("operations-tab-label")
                    ui.button(
                        icon="close", on_click=lambda _, tid=tool_id: close_tab(tid)
                    ).props(f'flat round dense aria-label="{tr("关闭标签")} {tool_id}"' ).tooltip(
                        tr("关闭{}").format(current['menu_name'])
                    ).classes("operations-tab-close")

    ui.page_title(workspace["name"] + " - NiceTool")
    with ui.row().classes(
        "app-operations-page corporate-page w-full h-screen overflow-hidden flex-nowrap gap-0 bg-gray-50"
    ):
        with ui.column().classes(
            "corporate-sidebar w-56 max-sm:w-44 h-full shrink-0 bg-white border-r border-gray-100 gap-0"
        ):
            with ui.link(target=settings.path_for("/")).classes(
                "operations-brand-bar w-full flex px-4 py-3 gap-2.5 items-center no-underline text-inherit"
            ):
                render_brand_logo("w-8 h-8")
                with ui.column().classes("min-w-0 gap-0"):
                    ui.label("NiceTool").classes(
                        "text-sm font-bold text-gray-900 leading-5"
                    )
                    ui.label(workspace["name"]).classes(
                        "text-xs text-gray-500 leading-4"
                    )
            groups = defaultdict(list)
            for menu in menus:
                groups[menu["menu_group"]].append(menu)
            with ui.column().classes(
                "operations-menu-list w-full flex-1 min-h-0 overflow-y-auto px-2 py-1.5 gap-0"
            ):
                for name, rows in groups.items():
                    with (
                        ui.expansion(
                            name,
                            value=bool(
                                selected and selected["group_id"] == rows[0]["group_id"]
                            ),
                            icon="folder_open",
                        )
                        .props('dense expand-icon-class="text-grey-6"')
                        .classes("operations-menu-group w-full mb-0")
                    ):
                        for row in rows:
                            active = selected and row["tool_id"] == selected["tool_id"]
                            button = (
                                ui.button(
                                    row["menu_name"],
                                    on_click=lambda _, tid=row["tool_id"]: activate(
                                        tid
                                    ),
                                )
                                .props(
                                    "flat no-caps align=left "
                                    + ("color=primary" if active else "color=grey-8")
                                )
                                .classes(
                                    "operations-menu-item w-full rounded-md px-2.5 py-2 text-left "
                                    + (
                                        "bg-blue-50 text-blue-700"
                                        if active
                                        else "text-gray-600 hover:bg-gray-50"
                                    )
                                )
                            )
                            menu_buttons[row["tool_id"]] = button
                if not menus:
                    ui.label(tr("暂无可用的工具")).classes("text-sm text-gray-500 px-3")
            with ui.column().classes("w-full border-t border-gray-100 p-2 gap-2"):
                language_switch()
                render_current_user()
        with ui.column().classes("flex-1 min-w-0 h-full gap-0"):
            tab_bar()
            with ui.column().classes(
                "operations-content-card flex-1 min-h-0 gap-0"
            ) as tool_area:
                if selected:
                    frames[selected["tool_id"]] = WorkspaceToolPanel()
                with ui.column().classes(
                    "app-empty-state w-full flex-1 items-center justify-center gap-3"
                ) as empty_view:
                    ui.icon("widgets").classes("text-4xl text-gray-300")
                    ui.label(tr("暂无打开的工具") if menus else tr("暂无可用的工具")).classes(
                        "text-sm font-medium text-gray-700"
                    )
                    ui.label(
                        tr("点击左侧菜单打开工具")
                        if menus
                        else tr("管理员发布工具并授予项目权限后，即可在这里使用。")
                    ).classes("text-xs text-gray-500 text-center px-4")
                empty_view.set_visibility(selected is None)

    if selected:
        await load_panel(selected["tool_id"], frames[selected["tool_id"]], selected)


@LocalizedPage("/operations/tool/{tool_id}")
async def operations_tool(request: Request, tool_id: int):
    wid = await run.io_bound(workspace_service.migrate_legacy_workspaces)
    if wid is None:
        raise HTTPException(404, tr("工作台不存在"))
    row = await run.io_bound(workspace_service.get_item, require_user(request), wid, tool_id)
    await render_project_tool(
        request, row["project"], row["tool_name"], show_header=False
    )


@LocalizedPage("/workspaces/{wid}")
async def workspace_page(request: Request, wid: int, tool: int | None = None):
    return await render_workspace(request, wid, tool)


@LocalizedPage("/workspaces/{wid}/tool/{tool_id}")
async def workspace_tool(request: Request, wid: int, tool_id: int):
    row = await run.io_bound(workspace_service.get_item, require_user(request), wid, tool_id)
    await render_project_tool(
        request, row["project"], row["tool_name"], show_header=False
    )


@LocalizedPage("/workspaces")
def workspace_index(request: Request):
    user = require_user(request)
    ui.page_title(tr("工作台导航 - NiceTool"))
    with ui.column().classes(
        "app-workspace app-user-page corporate-page w-full min-h-screen bg-gray-50 gap-0"
    ):
        with ui.row().classes("w-full bg-white px-4 py-3 items-center justify-between"):
            with ui.link(target=settings.path_for("/")).classes(
                "flex items-center gap-2 no-underline text-inherit"
            ).props(tr('aria-label="NiceTool 首页"')):
                render_brand_logo("w-8 h-8")
                ui.label("NiceTool").classes("font-bold text-sm")
            with ui.row().classes("items-center gap-3"):
                ui.link(tr("工具市场"), settings.path_for("/user/index")).classes(
                    "no-underline"
                )
                if user.role == "admin":
                    ui.link(tr("管理后台"), settings.path_for("/admin")).classes(
                        "no-underline"
                    )
                language_switch()
                render_current_user()
        with ui.column().classes("w-full p-4 gap-3"):
            with ui.column().classes("gap-1"):
                ui.label(tr("工作台导航")).classes("app-page-title")
                ui.label(tr("按业务场景进入工作台，在多个工具之间自由切换。")).classes(
                    "app-page-description"
                )

            def search():
                listing.refresh()

            def reset():
                keyword.value = ""
                listing.refresh()

            with (
                ui.card().classes("app-search-card w-full").props("flat"),
                ui.row().classes("w-full gap-2 items-center"),
            ):
                keyword = (
                    ui.input(placeholder=tr("搜索工作台名称或描述"))
                    .props("outlined dense clearable")
                    .classes("flex-1")
                )
                ui.button(tr("查询"), on_click=search)
                ui.button(tr("重置"), on_click=reset).props("outline")
            keyword.on("keydown.enter", search)

            @ui.refreshable
            def listing():
                load_section(lambda: workspace_service.list_workspaces(user), draw_listing)

            def draw_listing(rows):
                query = (keyword.value or "").strip().casefold()
                filtered = [
                    row
                    for row in rows
                    if not query
                    or query in (row["name"] + " " + row["description"]).casefold()
                ]
                ui.label(
                    tr("可访问 {} 个工作台").format(len(rows))
                    + (tr(" · 匹配 {} 个").format(len(filtered)) if query else "")
                ).classes("text-xs text-gray-500")
                if not filtered:
                    with (
                        ui.card().classes("w-full").props("flat bordered"),
                        ui.column().classes(
                            "app-empty-state w-full items-center gap-2"
                        ),
                    ):
                        ui.icon("search_off" if query else "dashboard").classes(
                            "text-4xl text-gray-300"
                        )
                        ui.label(
                            tr("暂无匹配工作台") if query else tr("暂无可访问的工作台")
                        ).classes("text-sm font-medium")
                        ui.label(
                            tr("请调整搜索条件或点击重置")
                            if query
                            else tr("请联系管理员配置工作台及访问权限")
                        ).classes("text-xs text-gray-500")
                    return
                with ui.element("div").classes(
                    "workspace-navigation-grid grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-4 gap-3 w-full"
                ):
                    for row in filtered:
                        with (
                            ui.card()
                            .classes(
                                "workspace-navigation-card w-full h-full p-4 gap-3 border border-gray-100 rounded-lg shadow-none"
                            )
                            .props("flat")
                        ):
                            with ui.row().classes(
                                "w-full items-center gap-3 flex-nowrap"
                            ):
                                with ui.row().classes(
                                    "w-10 h-10 shrink-0 bg-blue-50 rounded-lg items-center justify-center"
                                ):
                                    ui.icon(row["icon"] or "dashboard").classes(
                                        "text-primary text-2xl"
                                    )
                                with ui.column().classes("min-w-0 gap-1"):
                                    ui.label(row["name"]).classes(
                                        "text-base font-semibold break-words"
                                    )
                                    ui.label(
                                        tr("所有登录用户") if row["public"] else tr("指定用户")
                                    ).classes("text-xs text-gray-500")
                            ui.label(
                                row["description"]
                                or tr("进入工作台，查看已配置的工具菜单。")
                            ).classes("text-sm text-gray-500 flex-1 break-words")
                            with ui.row().classes(
                                "w-full justify-end border-t border-gray-100 pt-3"
                            ):
                                ui.button(
                                    tr("进入工作台"),
                                    on_click=lambda _, wid=row["id"]: ui.navigate.to(
                                        settings.path_for(f"/workspaces/{wid}")
                                    ),
                                )

            listing()
