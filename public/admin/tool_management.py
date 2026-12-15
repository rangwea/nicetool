"""
工具管理控制器
"""

import json
from functools import partial
from typing import Any

from nicegui import run, ui

from component.admin_table import admin_table
from component.content_loading import load_section
from core.auth.actor import system_actor
from core.i18n import template, tr
from core.uix.design import summary_bar
from public.admin.base_controller import BaseController, Menu
from service import admin_tool_service, tool_lifecycle_service


class ToolManagementController(BaseController):
    """后台工具管理"""

    def __init__(self):
        super().__init__()
        self.tools_data: list[dict[str, Any]] = []
        self.filter_options: dict[str, list[str]] = {"projects": [], "tags": []}
        self.search_query = ""
        self.search_draft = ""
        self.project_filter = "all"
        self.selected_tags: list[str] = []
        self.pagination = {"page": 1, "rowsPerPage": 10, "sortBy": "updated_at", "descending": True, "rowsNumber": 0}
        self.totals = (0, 0, 0)

    def menu(self) -> Menu:
        return Menu(icon="construction", label=tr("工具管理"), color="primary")

    def prepare(self):
        self.filter_options = admin_tool_service.list_filter_options()
        query = self._page_query()
        self._apply_page(query())

    def render(self, *, prepared=False):
        if not prepared:
            self.prepare()

        with ui.column().classes("admin-workspace admin-tools-workspace w-full gap-3"):
            with ui.row().classes("w-full justify-between items-start gap-3 flex-wrap"):
                with ui.column().classes("gap-0.5"):
                    ui.label(tr("工具管理")).classes(
                        "text-lg font-semibold app-text-primary"
                    )
                    ui.label(tr("查看工具索引、检索筛选、管理历史版本")).classes(
                        "text-sm text-gray-500"
                    )

            self.render_summary()
            self.render_filters()

            with ui.card().classes("w-full").props("flat"):
                self.render_tool_table()

    @ui.refreshable
    def render_summary(self):
        total, projects, published = self.totals
        summary = [(tr("工具"), total), (tr("项目"), projects), (tr("已发布"), published)]
        summary_bar(summary)

    @ui.refreshable
    def render_filters(self):
        with ui.card().classes("w-full").props("flat"):
            with ui.card_section().classes("w-full py-3 px-3 sm:px-4"):
                with ui.row().classes("w-full gap-2 items-end flex-wrap"):
                    ui.input(
                        placeholder=tr("搜索工具名称、项目或描述..."),
                        value=self.search_draft,
                        on_change=self.on_search_change,
                    ).on("keydown.enter", self.submit_search).props("outlined dense color=primary clearable").classes(
                        "min-w-[16rem] flex-1"
                    )

                    project_options = {
                        "all": tr("全部项目"),
                        **{
                            project: project
                            for project in self.filter_options.get("projects", [])
                        },
                    }
                    ui.select(
                        options=project_options,
                        value=self.project_filter,
                        label=tr("项目"),
                        on_change=self.on_project_change,
                    ).props("outlined dense color=primary").classes("min-w-[10rem]")

                    tag_options = self.filter_options.get("tags", [])
                    ui.select(
                        options=tag_options,
                        value=self.selected_tags,
                        label=tr("标签"),
                        multiple=True,
                        on_change=self.on_tags_change,
                    ).props("outlined dense color=primary use-chips clearable").classes(
                        "min-w-[14rem] flex-1"
                    )

                    ui.button(tr("查询"), on_click=self.submit_search).props(
                        "color=primary dense"
                    )
                    ui.button(tr("重置"), on_click=self.reset_filters).props(
                        "color=grey-7 outline dense"
                    )

    @ui.refreshable
    def render_tool_table(self, reload_page=False):
        if reload_page:
            load_section(self._page_query(), self._show_page)
        else:
            self._draw_table()

    def _show_page(self, data):
        self._apply_page(data)
        self.render_summary.refresh()
        self._draw_table()

    def _draw_table(self):
        if not self.tools_data:
            with ui.column().classes("w-full items-center py-10 gap-1.5"):
                ui.icon("construction").classes("text-4xl text-gray-300")
                ui.label(tr("暂无工具")).classes("text-sm font-medium text-gray-700")
                ui.label(tr("创建或同步工具后会出现在这里")).classes(
                    "text-sm text-gray-400"
                )
            return

        columns = [
            {
                "name": "display_name",
                "label": tr("工具"),
                "field": "display_name",
                "align": "left",
                "sortable": True,
            },
            {
                "name": "project",
                "label": tr("项目"),
                "field": "project",
                "align": "left",
                "sortable": True,
            },
            {
                "name": "description",
                "label": tr("描述"),
                "field": "description",
                "align": "left",
            },
            {"name": "tags", "label": tr("标签"), "field": "tags", "align": "left"},
            {
                "name": "current_version",
                "label": tr("当前版本"),
                "field": "current_version",
                "align": "center",
            },
            {
                "name": "versions_count",
                "label": tr("历史"),
                "field": "versions_count",
                "align": "center",
                "sortable": True,
            },
            {
                "name": "updated_at",
                "label": tr("更新时间"),
                "field": "updated_at",
                "align": "center",
                "sortable": True,
            },
            {"name": "actions", "label": tr("操作"), "field": "actions", "align": "center"},
        ]

        table = (
            admin_table(
                columns=columns,
                rows=self.tools_data,
                row_key="id",
                pagination=self.pagination.copy(),
                on_page_request=self.change_page,
            )
            .props(tr('color=primary flat dense separator=horizontal rows-per-page-label="每页条数"'))
            .classes("w-full admin-tool-list-table")
        )

        table.add_slot(
            "body-cell-display_name",
            """
            <q-td :props="props">
                <div class="column">
                    <span class="text-weight-medium">{{ props.row.display_name }}</span>
                </div>
            </q-td>
        """,
        )
        table.add_slot(
            "body-cell-description",
            template("""
            <q-td :props="props">
                <span class="text-grey-8">
                    {{ props.row.description_preview || '暂无描述' }}
                    <q-tooltip v-if="props.row.description">
                        {{ props.row.description }}
                    </q-tooltip>
                </span>
            </q-td>
        """),
        )
        table.add_slot(
            "body-cell-tags",
            template("""
            <q-td :props="props">
                <div class="q-gutter-xs">
                    <q-badge
                        v-for="tag in props.row.tags_list"
                        :key="tag"
                        color="blue-grey-1"
                        text-color="blue-grey-8"
                        :label="tag"
                    />
                    <span v-if="!props.row.tags_list.length" class="text-caption text-grey-5">
                        无标签
                    </span>
                </div>
            </q-td>
        """),
        )
        table.add_slot(
            "body-cell-current_version",
            template("""
            <q-td :props="props">
                <q-badge
                    :color="props.value ? 'positive' : 'grey-5'"
                    :label="props.value || '未发布'"
                />
            </q-td>
        """),
        )
        table.add_slot(
            "body-cell-updated_at",
            """
            <q-td :props="props">
                {{ props.value ? new Date(props.value).toLocaleString('zh-CN') : '-' }}
            </q-td>
        """,
        )
        table.add_slot(
            "body-cell-actions",
            template("""
            <q-td :props="props" class="tool-list-actions">
                <div class="tool-list-action-buttons">
                <q-btn
                    icon="dashboard"
                    color="primary"
                    flat
                    round
                    size="sm"
                    @click="$parent.$emit('workspace', props.row)"
                >
                    <q-tooltip>工具工作台</q-tooltip>
                </q-btn>
                <q-btn
                    icon="open_in_new"
                    color="teal"
                    flat
                    round
                    size="sm"
                    @click="$parent.$emit('open_tool', props.row)"
                >
                    <q-tooltip>打开用户页面</q-tooltip>
                </q-btn>
                <q-btn
                    icon="content_copy"
                    color="grey-7"
                    flat
                    round
                    size="sm"
                    @click="$parent.$emit('copy_key', props.row)"
                >
                    <q-tooltip>复制项目.工具名</q-tooltip>
                </q-btn>
                <q-btn
                    icon="history"
                    color="primary"
                    flat
                    round
                    size="sm"
                    @click="$parent.$emit('history', props.row)"
                >
                    <q-tooltip>历史版本</q-tooltip>
                </q-btn>
                <q-btn
                    icon="delete"
                    color="negative"
                    flat
                    round
                    size="sm"
                    @click="$parent.$emit('delete_tool', props.row)"
                >
                    <q-tooltip>删除工具</q-tooltip>
                </q-btn>
                </div>
            </q-td>
        """),
        )

        table.on("workspace", self.show_tool_workspace)
        table.on("open_tool", self.open_tool_page)
        table.on("copy_key", self.copy_tool_key)
        table.on("history", self.show_versions_dialog)
        table.on("delete_tool", self.confirm_delete_tool)

    def _page_query(self):
        return partial(
            admin_tool_service.list_tool_page,
            search=self.search_query, project=self.project_filter, tags=list(self.selected_tags),
            page=self.pagination["page"], size=self.pagination["rowsPerPage"],
            sort=self.pagination["sortBy"], descending=self.pagination["descending"],
        )

    def _apply_page(self, data):
        rows, total, projects, published, page = data
        self.tools_data = rows
        self.totals = (total, projects, published)
        self.pagination.update(page=page, rowsNumber=total)

    def change_page(self, pagination):
        self.pagination.update(
            page=max(1, int(pagination["page"])),
            rowsPerPage=max(1, min(50, int(pagination["rowsPerPage"]))),
            sortBy=pagination.get("sortBy") or "updated_at",
            descending=bool(pagination.get("descending")),
        )
        self.refresh_data(reset_page=False)

    def refresh_data(self, silent: bool = False, *, reset_page=True):
        if reset_page:
            self.pagination["page"] = 1
        self.render_tool_table.refresh(reload_page=True)

    def on_search_change(self, e):
        self.search_draft = e.value or ""

    def submit_search(self):
        self.search_query = self.search_draft
        self.refresh_data(silent=True)

    def on_project_change(self, e):
        self.project_filter = e.value or "all"
        self.refresh_data(silent=True)

    def on_tags_change(self, e):
        self.selected_tags = e.value or []
        self.refresh_data(silent=True)

    def reset_filters(self):
        self.search_draft = ""
        self.search_query = ""
        self.project_filter = "all"
        self.selected_tags = []
        self.render_filters.refresh()
        self.refresh_data(silent=True)

    def open_tool_page(self, e):
        tool = e.args
        ui.navigate.to(f"/user/tools/{tool['project']}/{tool['name']}", new_tab=True)

    def show_tool_workspace(self, e):
        tool = e.args
        try:
            result = admin_tool_service.get_tool_workspace(tool["id"])
        except Exception as exc:
            self.logger.error(tr("加载工具工作台失败: {}").format(exc))
            ui.notify(tr("加载工具工作台失败: {}").format(exc), type="negative")
            return

        if not result.get("success"):
            ui.notify(result.get("error", tr("加载工具工作台失败")), type="negative")
            return

        data = result
        workspace_tool = data["tool"]
        with (
            ui.dialog().props("maximized") as dialog,
            ui.card().classes("tool-workspace-dialog w-full h-full rounded-none"),
        ):
            with ui.row().classes(
                "tool-workspace-header w-full items-center justify-between gap-3 px-4 py-3"
            ):
                with ui.column().classes("gap-0 min-w-0"):
                    ui.label(workspace_tool["display_name"]).classes(
                        "text-lg font-semibold app-text-primary"
                    )
                    ui.label(
                        f"{workspace_tool['project']} / {workspace_tool['filename']}"
                    ).classes("text-sm text-gray-500")
                ui.button(icon="close", on_click=dialog.close).props("flat round dense")

            with ui.scroll_area().classes("w-full h-[calc(100vh-72px)]"):
                with ui.column().classes("tool-workspace-body w-full gap-3 p-4"):
                    self._render_workspace_overview(data)
                    self._render_workspace_versions(
                        data["tool"],
                        data.get("versions", []),
                    )
                    self._render_workspace_events(data.get("events", []))

        dialog.open()

    async def copy_tool_key(self, e):
        tool = e.args
        value = f"{tool['project']}.{tool['name']}"
        try:
            await ui.run_javascript(
                f"await navigator.clipboard.writeText({json.dumps(value)})"
            )
            ui.notify(tr("已复制 {}").format(value), type="positive")
        except Exception:
            ui.notify(tr("复制失败，请手动复制"), type="negative")

    def show_versions_dialog(self, e):
        tool = e.args
        with ui.dialog() as dialog, ui.card().classes("w-full max-w-5xl"):
            with ui.row().classes("w-full justify-between items-start gap-3 mb-2"):
                with ui.column().classes("gap-0"):
                    ui.label(tr("历史版本 - {}").format(tool['display_name'])).classes(
                        "text-lg font-semibold app-text-primary"
                    )
                    ui.label(f"{tool['project']} / {tool['filename']}").classes(
                        "text-sm text-gray-500"
                    )
                ui.button(icon="close", on_click=dialog.close).props("flat round dense")

            @ui.refreshable
            def listing(pagination):
                def draw(data):
                    rows, state = data
                    if rows:
                        self._render_versions_table(tool, rows, dialog, state, listing.refresh)
                    else:
                        ui.label(tr("暂无历史版本")).classes("text-gray-500 mt-3")

                load_section(lambda: admin_tool_service.list_tool_versions_page(
                    tool["id"], pagination
                ), draw)

            listing({"page": 1, "rowsPerPage": 8})

        dialog.open()

    def confirm_delete_tool(self, e):
        tool = e.args
        with ui.dialog() as dialog, ui.card().classes("w-full max-w-md"):
            ui.label(tr("确认删除工具")).classes("text-lg font-semibold mb-2")
            ui.label(
                tr("将删除 {} ({} / {})。").format(tool['display_name'], tool['project'], tool['filename'])
            ).classes("text-gray-700")
            ui.label(
                tr("会删除运行缓存、正式版本记录和工具索引，此操作不可撤销。")
            ).classes("text-sm text-red-500 mt-1")

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button(tr("取消"), on_click=dialog.close).props("flat")
                ui.button(
                    tr("确认删除"),
                    icon="delete",
                    on_click=lambda: self.delete_tool(tool, dialog),
                ).props("color=negative")

        dialog.open()

    def delete_tool(self, tool: dict[str, Any], dialog):
        actor = system_actor("admin-manual-delete")
        result = tool_lifecycle_service.delete_tool(
            actor,
            tool["project"],
            tool["name"],
        )
        if not result.success:
            ui.notify(result.message or tr("删除工具失败"), type="negative")
            return

        ui.notify(tr("工具 '{}' 已删除").format(tool['display_name']), type="positive")
        dialog.close()
        self.refresh_data(silent=True)

    def _render_workspace_overview(self, data: dict[str, Any]):
        tool = data["tool"]
        state = data.get("state") or {}
        current = bool(state.get("current"))
        published = bool(state.get("published"))
        indexed = bool(state.get("indexed"))

        with ui.column().classes("tool-workspace-section w-full gap-2 border border-gray-100 rounded p-3"):
            with ui.row().classes("w-full items-center justify-between gap-2"):
                ui.label(tr("概览")).classes("text-sm font-semibold app-text-primary")
                ui.button(
                    icon="open_in_new",
                    on_click=lambda: ui.navigate.to(
                        f"/user/tools/{tool['project']}/{tool['name']}",
                        new_tab=True,
                    ),
                ).props("color=primary flat round dense")

            with ui.row().classes("w-full gap-2 items-center flex-wrap"):
                ui.badge(tr("版本 {}").format(tool.get('current_version') or tr('未发布'))).props(
                    "color=primary outline"
                )
                ui.badge(tr("{} 个历史版本").format(tool.get('versions_count', 0))).props(
                    "color=grey-6 outline"
                )
                ui.badge(tr("已索引") if indexed else tr("未索引")).props(
                    f"color={'positive' if indexed else 'warning'} outline"
                )
                ui.badge(tr("有正式内容") if current else tr("无正式内容")).props(
                    f"color={'positive' if current else 'warning'} outline"
                )
                ui.badge(tr("已发布") if published else tr("未发布")).props(
                    f"color={'positive' if published else 'grey-6'} outline"
                )

            with ui.row().classes("w-full gap-x-6 gap-y-1 flex-wrap text-sm"):
                ui.label(tr("创建人: {}").format(tool.get('creator') or '-')).classes(
                    "text-gray-600"
                )
                ui.label(tr("创建时间: {}").format(tool.get('created_at') or '-')).classes(
                    "text-gray-600"
                )
                ui.label(tr("更新时间: {}").format(tool.get('updated_at') or '-')).classes(
                    "text-gray-600"
                )
                ui.label(tr("发布时间: {}").format(tool.get('published_at') or '-')).classes(
                    "text-gray-600"
                )

    def _render_workspace_versions(
        self,
        tool: dict[str, Any],
        versions: list[dict[str, Any]],
    ):
        with ui.column().classes("tool-workspace-section w-full gap-2 border border-gray-100 rounded p-3"):
            ui.label(tr("版本")).classes("text-sm font-semibold app-text-primary")
            if not versions:
                ui.label(tr("暂无历史版本")).classes("text-sm text-gray-500")
                return

            columns = [
                {
                    "name": "version",
                    "label": tr("版本"),
                    "field": "version",
                    "align": "left",
                    "headerClasses": "w-28",
                    "classes": "w-28",
                },
                {
                    "name": "status",
                    "label": tr("状态"),
                    "field": "status",
                    "align": "center",
                    "headerClasses": "w-24",
                    "classes": "w-24",
                },
                {
                    "name": "created_by",
                    "label": tr("创建人"),
                    "field": "created_by",
                    "align": "center",
                    "headerClasses": "w-32",
                    "classes": "w-32",
                },
                {
                    "name": "published_at",
                    "label": tr("时间"),
                    "field": "published_at",
                    "align": "center",
                    "headerClasses": "w-44",
                    "classes": "w-44",
                },
                {
                    "name": "content_sha256",
                    "label": "SHA256",
                    "field": "content_sha256",
                    "align": "left",
                },
            ]
            table = (
                admin_table(
                    columns=columns,
                    rows=versions,
                    row_key="id",
                    pagination={"rowsPerPage": 5},
                )
                .props("flat dense color=primary")
                .classes("w-full")
            )
            table.add_slot(
                "body-cell-version",
                template("""
                <q-td :props="props">
                    <div class="row items-center q-gutter-xs no-wrap">
                        <q-badge
                            :color="props.row.is_current ? 'positive' : 'primary'"
                            :label="props.value"
                        />
                        <span v-if="props.row.is_current" class="text-caption text-positive">
                            当前
                        </span>
                    </div>
                </q-td>
            """),
            )
            table.add_slot(
                "body-cell-status",
                """
                <q-td :props="props">
                    <q-badge
                        :color="props.value === 'published' ? 'positive' : 'grey-5'"
                        :label="props.value || '-'"
                    />
                </q-td>
            """,
            )
            table.add_slot(
                "body-cell-published_at",
                """
                <q-td :props="props">
                    {{ props.value ? new Date(props.value).toLocaleString('zh-CN') : '-' }}
                </q-td>
            """,
            )
            table.add_slot(
                "body-cell-content_sha256",
                """
                <q-td :props="props">
                    <span class="text-caption text-grey-7">
                        {{ props.value ? props.value.slice(0, 16) : '-' }}
                    </span>
                    <q-tooltip v-if="props.value">{{ props.value }}</q-tooltip>
                </q-td>
            """,
            )

    def _render_workspace_events(self, events: list[dict[str, Any]]):
        with ui.column().classes("tool-workspace-section w-full gap-2 border border-gray-100 rounded p-3"):
            with ui.row().classes("w-full items-center justify-between gap-2"):
                ui.label(tr("生命周期事件")).classes(
                    "text-sm font-semibold app-text-primary"
                )
                filter_state = {"value": "all"}
                filter_options = {
                    "all": tr("全部"),
                    "publish": tr("发布"),
                    "rollback": tr("回滚"),
                    "failed": tr("失败"),
                    "system": tr("系统"),
                }

                event_filter = ui.toggle(
                    options=filter_options,
                    value=filter_state["value"],
                    on_change=lambda e: self._on_workspace_event_filter(
                        e,
                        filter_state,
                        render_events_table,
                    ),
                ).props("dense unelevated color=white text-color=grey-7 toggle-color=primary toggle-text-color=white")
                event_filter.classes("text-xs")

            @ui.refreshable
            def render_events_table():
                filtered_events = self._filter_workspace_events(
                    events,
                    filter_state["value"],
                )
                if not filtered_events:
                    ui.label(tr("暂无匹配的生命周期事件")).classes("text-sm text-gray-500")
                    return

                columns = [
                    {
                        "name": "action_label",
                        "label": tr("动作"),
                        "field": "action_label",
                        "align": "left",
                        "headerClasses": "w-36",
                        "classes": "w-36",
                    },
                    {
                        "name": "actor_name",
                        "label": tr("操作者"),
                        "field": "actor_name",
                        "align": "center",
                        "headerClasses": "w-32",
                        "classes": "w-32",
                    },
                    {
                        "name": "actor_type_label",
                        "label": tr("来源"),
                        "field": "actor_type_label",
                        "align": "center",
                        "headerClasses": "w-24",
                        "classes": "w-24",
                    },
                    {
                        "name": "version",
                        "label": tr("版本"),
                        "field": "version",
                        "align": "center",
                        "headerClasses": "w-24",
                        "classes": "w-24",
                    },
                    {
                        "name": "content_sha256_short",
                        "label": tr("指纹"),
                        "field": "content_sha256_short",
                        "align": "center",
                        "headerClasses": "w-32",
                        "classes": "w-32",
                    },
                    {
                        "name": "message",
                        "label": tr("说明"),
                        "field": "message",
                        "align": "left",
                    },
                    {
                        "name": "created_at",
                        "label": tr("时间"),
                        "field": "created_at",
                        "align": "center",
                        "headerClasses": "w-44",
                        "classes": "w-44",
                    },
                    {
                        "name": "details",
                        "label": tr("详情"),
                        "field": "details",
                        "align": "center",
                        "headerClasses": "w-20",
                        "classes": "w-20",
                    },
                ]
                table = (
                    admin_table(
                        columns=columns,
                        rows=filtered_events,
                        row_key="id",
                        pagination={"rowsPerPage": 8},
                    )
                    .props("flat dense color=primary")
                    .classes("w-full")
                )
                table.add_slot(
                    "body-cell-action_label",
                    """
                    <q-td :props="props">
                        <q-badge
                            :color="props.row.success_color"
                            outline
                            :label="props.value"
                        />
                    </q-td>
                """,
                )
                table.add_slot(
                    "body-cell-actor_type_label",
                    """
                    <q-td :props="props">
                        <q-badge color="blue-grey-1" text-color="blue-grey-8" :label="props.value || '-'" />
                    </q-td>
                """,
                )
                table.add_slot(
                    "body-cell-version",
                    """
                    <q-td :props="props">
                        <span class="text-caption text-grey-8">{{ props.value || '-' }}</span>
                    </q-td>
                """,
                )
                table.add_slot(
                    "body-cell-content_sha256_short",
                    """
                    <q-td :props="props">
                        <span class="text-caption text-grey-7">
                            {{ props.value || '-' }}
                        </span>
                        <q-tooltip v-if="props.row.content_sha256">
                            {{ props.row.content_sha256 }}
                        </q-tooltip>
                    </q-td>
                """,
                )
                table.add_slot(
                    "body-cell-message",
                    """
                    <q-td :props="props">
                        <span class="block max-w-[28rem] truncate">
                            {{ props.value || '-' }}
                        </span>
                        <q-tooltip v-if="props.value">{{ props.value }}</q-tooltip>
                    </q-td>
                """,
                )
                table.add_slot(
                    "body-cell-created_at",
                    """
                    <q-td :props="props">
                        {{ props.value ? new Date(props.value).toLocaleString('zh-CN') : '-' }}
                    </q-td>
                """,
                )
                table.add_slot(
                    "body-cell-details",
                    template("""
                    <q-td :props="props">
                        <q-btn
                            icon="info"
                            color="primary"
                            flat
                            round
                            size="sm"
                            @click="$parent.$emit('details', props.row)"
                        >
                            <q-tooltip>查看详情</q-tooltip>
                        </q-btn>
                    </q-td>
                """),
                )
                table.on("details", self.show_lifecycle_event_detail)

            render_events_table()

    def _on_workspace_event_filter(self, e, filter_state, render_events_table):
        filter_state["value"] = e.value or "all"
        render_events_table.refresh()

    def _filter_workspace_events(
        self,
        events: list[dict[str, Any]],
        event_filter: str,
    ) -> list[dict[str, Any]]:
        if event_filter == "failed":
            return [event for event in events if not event.get("success")]
        if event_filter == "system":
            return [event for event in events if event.get("actor_type") == "system"]
        if event_filter == "all":
            return events
        return [event for event in events if event.get("action_group") == event_filter]

    def show_lifecycle_event_detail(self, e):
        event = e.args
        details = event.get("details") or {}
        with ui.dialog() as dialog, ui.card().classes("w-full max-w-2xl"):
            with ui.row().classes("w-full items-center justify-between gap-3 mb-2"):
                with ui.column().classes("gap-0"):
                    ui.label(event.get("action_label") or event.get("action")).classes(
                        "text-lg font-semibold app-text-primary"
                    )
                    ui.label(event.get("created_at") or "-").classes(
                        "text-sm text-gray-500"
                    )
                ui.button(icon="close", on_click=dialog.close).props("flat round dense")

            rows = [
                (tr("动作"), details.get("action") or "-"),
                (tr("操作者"), event.get("actor_name") or "-"),
                (tr("操作者 ID"), details.get("actor_id") or "-"),
                (
                    tr("来源"),
                    event.get("actor_type_label") or event.get("actor_type") or "-",
                ),
                (tr("结果"), event.get("success_label") or "-"),
                (tr("版本"), details.get("version") or "-"),
                (tr("内容指纹"), details.get("content_sha256") or "-"),
                (tr("说明"), event.get("message") or "-"),
            ]
            with ui.column().classes("w-full gap-2"):
                for label, value in rows:
                    with ui.row().classes("w-full gap-3 items-start"):
                        ui.label(label).classes("w-24 text-sm text-gray-500")
                        ui.label(str(value)).classes(
                            "flex-1 text-sm app-text-primary break-all"
                        )

        dialog.open()

    def _render_versions_table(self, tool: dict[str, Any], versions, dialog, pagination, on_request):
        columns = [
            {"name": "version", "label": tr("版本"), "field": "version", "align": "left"},
            {"name": "status", "label": tr("状态"), "field": "status", "align": "center"},
            {
                "name": "content_size",
                "label": tr("大小"),
                "field": "content_size",
                "align": "center",
                "sortable": True,
            },
            {
                "name": "created_by",
                "label": tr("创建人"),
                "field": "created_by",
                "align": "center",
            },
            {
                "name": "published_at",
                "label": tr("发布时间"),
                "field": "published_at",
                "align": "center",
                "sortable": True,
            },
            {
                "name": "content_sha256",
                "label": "SHA256",
                "field": "content_sha256",
                "align": "left",
            },
            {"name": "actions", "label": tr("操作"), "field": "actions", "align": "center"},
        ]

        table = (
            admin_table(
                columns=columns,
                rows=versions,
                row_key="id",
                pagination=pagination, on_page_request=on_request,
            )
            .props("flat color=primary")
            .classes("w-full")
        )
        table.add_slot(
            "body-cell-version",
            template("""
            <q-td :props="props">
                <div class="row items-center q-gutter-xs">
                    <q-badge
                        :color="props.row.is_current ? 'positive' : 'primary'"
                        :label="props.value"
                    />
                    <span v-if="props.row.is_current" class="text-caption text-positive">
                        当前
                    </span>
                </div>
            </q-td>
        """),
        )
        table.add_slot(
            "body-cell-status",
            """
            <q-td :props="props">
                <q-badge
                    :color="props.value === 'published' ? 'positive' : 'grey-5'"
                    :label="props.value"
                />
            </q-td>
        """,
        )
        table.add_slot(
            "body-cell-content_size",
            """
            <q-td :props="props">
                {{ (props.value / 1024).toFixed(1) }} KB
            </q-td>
        """,
        )
        table.add_slot(
            "body-cell-published_at",
            """
            <q-td :props="props">
                {{ props.value ? new Date(props.value).toLocaleString('zh-CN') : '-' }}
            </q-td>
        """,
        )
        table.add_slot(
            "body-cell-content_sha256",
            """
            <q-td :props="props">
                <span class="text-caption text-grey-7">
                    {{ props.value ? props.value.slice(0, 12) : '-' }}
                </span>
            </q-td>
        """,
        )
        table.add_slot(
            "body-cell-actions",
            template("""
            <q-td :props="props">
                <q-btn
                    icon="code"
                    color="info"
                    flat
                    round
                    size="sm"
                    @click="$parent.$emit('code', props.row)"
                >
                    <q-tooltip>查看代码</q-tooltip>
                </q-btn>
                <q-btn
                    icon="compare_arrows"
                    color="secondary"
                    flat
                    round
                    size="sm"
                    :disable="!props.row.has_previous"
                    @click="$parent.$emit('compare', props.row)"
                >
                    <q-tooltip>与上一版本对比</q-tooltip>
                </q-btn>
                <q-btn
                    icon="settings_backup_restore"
                    color="warning"
                    flat
                    round
                    size="sm"
                    :disable="props.row.is_current || props.row.status !== 'published'"
                    @click="$parent.$emit('rollback', props.row)"
                >
                    <q-tooltip>回滚到此版本</q-tooltip>
                </q-btn>
            </q-td>
        """),
        )
        table.on("code", lambda e: self.show_version_code(tool, e.args))
        table.on("compare", lambda e: self.show_version_diff(tool, e.args))
        table.on("rollback", lambda e: self.confirm_rollback(tool, e.args, dialog))

    def show_version_code(self, tool: dict[str, Any], version: dict[str, Any]):
        self._show_version_dialog(tool, version, compare=False)

    def show_version_diff(self, tool: dict[str, Any], version: dict[str, Any]):
        self._show_version_dialog(tool, version, compare=True)

    def _show_version_dialog(self, tool, version, *, compare):
        loader = (
            admin_tool_service.diff_with_previous_version
            if compare else admin_tool_service.get_version_content
        )
        title = tr("版本对比") if compare else tr("代码详情")

        def draw(result):
            if not result.get("success"):
                ui.label(tr("{}加载失败，请刷新重试").format(title)).classes("text-negative")
                return
            caption = result["version"]
            if compare:
                caption = f"{result['previous_version']} -> {caption}"
            heading.set_text(f"{title} - {caption}")
            with ui.scroll_area().classes("w-full h-[70vh] border border-gray-100"):
                ui.code(
                    result["diff" if compare else "content"],
                    language="diff" if compare else "python",
                ).classes("w-full")

        with ui.dialog() as dialog, ui.card().classes("w-full max-w-6xl"):
            with ui.row().classes("w-full justify-between items-center mb-2"):
                with ui.column().classes("gap-0"):
                    heading = ui.label(title).classes("text-lg font-semibold app-text-primary")
                    ui.label(f"{tool['project']} / {tool['name']}").classes(
                        "text-sm text-gray-500"
                    )
                ui.button(icon="close", on_click=dialog.close).props("flat round dense")
            load_section(partial(loader, tool["id"], version["id"]), draw)

        dialog.on("hide", dialog.delete)
        dialog.open()

    def confirm_rollback(
        self, tool: dict[str, Any], version: dict[str, Any], parent_dialog
    ):
        with ui.dialog() as dialog, ui.card().classes("w-full max-w-md"):
            ui.label(tr("确认回滚")).classes("text-lg font-semibold mb-2")
            ui.label(
                tr("将 {} 回滚到 {}。").format(tool['display_name'], version['version'])
            ).classes("text-gray-700")
            ui.label(tr("系统会把该内容保存为新的当前版本。")).classes(
                "text-sm text-gray-500 mt-1"
            )

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button(tr("取消"), on_click=dialog.close).props("flat")
                ui.button(
                    tr("确认回滚"),
                    icon="settings_backup_restore",
                    on_click=lambda: self.rollback_version(
                        tool,
                        version,
                        dialog,
                        parent_dialog,
                    ),
                ).props("color=warning")

        dialog.open()

    async def rollback_version(
        self,
        tool: dict[str, Any],
        version: dict[str, Any],
        dialog,
        parent_dialog,
    ):
        result = await run.io_bound(
            admin_tool_service.rollback_tool_to_version, tool["id"], version["id"],
            expected_version=tool.get("current_version"),
        )
        if not result.get("success"):
            ui.notify(result.get("error", tr("回滚失败")), type="negative")
            return

        ui.notify(
            tr("已回滚到 {}，新版本 {}").format(result.get('source_version'), result.get('version')),
            type="positive",
        )
        dialog.close()
        parent_dialog.close()
        if result.get("cache_warning"):
            ui.notify(result["cache_warning"], type="warning")
        self.refresh_data(silent=True)


tool_management_controller = ToolManagementController()
