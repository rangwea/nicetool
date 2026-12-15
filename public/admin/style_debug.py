"""Admin style playground using local demonstration data only."""

from nicegui import ui

from component.admin_form import style_admin_form
from component.admin_table import admin_table
from core.i18n import template, tr
from core.uix.design import summary_bar
from public.admin.base_controller import BaseController, Menu


class StyleDebugController(BaseController):
    def menu(self) -> Menu:
        return Menu(icon="palette", label=tr("风格调试"), color="primary")

    def render(self):
        samples = [
            {
                "id": i,
                "name": f"{tr('演示项目 ')}{i:02d}",
                "description": tr("用于检查表格密度和控件样式"),
                "enabled": i % 3 != 0,
            }
            for i in range(1, 24)
        ]
        state = {"query": "", "status": "all"}
        columns = [
            {"name": "name", "label": tr("名称"), "field": "name", "align": "left"},
            {
                "name": "description",
                "label": tr("描述"),
                "field": "description",
                "align": "left",
            },
            {"name": "enabled", "label": tr("状态"), "field": "enabled", "align": "left"},
            {"name": "actions", "label": tr("操作"), "field": "actions", "align": "right"},
        ]

        def show_form(complex_form=False, row=None):
            with ui.dialog() as dialog, ui.card().classes("w-full"):
                ui.label(tr("分组表单示例") if complex_form else tr("单列表单示例")).classes(
                    "text-lg font-semibold"
                )
                with ui.column().classes("w-full gap-3"):
                    if complex_form:
                        ui.label(tr("基本信息")).classes("admin-form-section")
                    ui.input(tr("名称"), value=row["name"] if row else "").classes("w-full")
                    ui.select(
                        [tr("普通类型"), tr("高级类型")], label=tr("类型"), value=tr("普通类型")
                    ).classes("w-full")
                    ui.textarea(
                        tr("描述"), value=row["description"] if row else ""
                    ).classes("w-full")
                    if complex_form:
                        ui.label(tr("连接配置")).classes("admin-form-section")
                        with ui.row().classes("w-full gap-3"):
                            ui.input(tr("主机地址"), value="localhost").classes("flex-1")
                            ui.number(tr("端口"), value=3306).classes("flex-1")
                        with ui.row().classes("w-full gap-3"):
                            ui.input(tr("用户名")).classes("flex-1")
                            ui.input(
                                tr("密码"), password=True, password_toggle_button=True
                            ).classes("flex-1")
                    ui.switch(tr("启用"), value=True)
                with ui.row().classes("w-full justify-end gap-2"):
                    ui.button(tr("取消"), on_click=dialog.close).props(
                        "outline color=grey-7"
                    )
                    ui.button(tr("确定"), on_click=dialog.close)
            style_admin_form(dialog)
            dialog.open()

        @ui.refreshable
        def listing():
            rows = [
                row
                for row in samples
                if state["query"].casefold() in row["name"].casefold()
                and (
                    state["status"] == "all"
                    or row["enabled"] == (state["status"] == "enabled")
                )
            ]
            if not rows:
                empty_state(tr("暂无匹配数据"), tr("请调整搜索条件后重试"))
                return
            table = admin_table(
                columns=columns, rows=rows, row_key="id", pagination={"rowsPerPage": 5}
            ).classes("w-full")
            table.add_slot(
                "body-cell-enabled",
                template("""<q-td :props="props"><q-badge :color="props.row.enabled ? 'positive' : 'grey'" :label="props.row.enabled ? '启用' : '停用'" /></q-td>"""),
            )
            table.add_slot(
                "body-cell-actions",
                template("""<q-td :props="props"><q-btn flat dense color="primary" label="编辑" @click="$parent.$emit('edit', props.row)" /></q-td>"""),
            )
            table.on("edit", lambda event: show_form(row=event.args))

        def empty_state(title, description):
            with ui.column().classes(
                "admin-empty-state w-full items-center py-10 gap-1.5"
            ):
                ui.icon("inbox").classes("text-4xl text-gray-300")
                ui.label(title).classes("text-sm font-medium text-gray-700")
                ui.label(description).classes("text-xs text-gray-500")

        def search():
            state.update(query=(query.value or "").strip(), status=status.value)
            listing.refresh()

        def reset():
            query.value = ""
            status.value = "all"
            search()

        with ui.column().classes("admin-workspace w-full gap-3"):
            with (
                ui.row().classes("w-full justify-between items-center"),
                ui.column().classes("gap-1"),
            ):
                ui.label(tr("风格调试")).classes("text-lg font-semibold")
                ui.label(
                    tr("集中预览后台组件样式；所有内容均为演示，不保存业务数据。")
                ).classes("text-sm text-gray-500")

            summary_bar([(tr("演示数据"), "23"), (tr("启用"), "16"), (tr("停用"), "7")])
            with (
                ui.card().classes("admin-search-card w-full").props("flat"),
                ui.row().classes("w-full items-center gap-2"),
            ):
                query = (
                    ui.input(placeholder=tr("搜索演示名称"))
                    .classes("flex-1 min-w-0")
                    .props("clearable")
                )
                query.on("keydown.enter", search)
                status = ui.select(
                    {"all": tr("全部状态"), "enabled": tr("启用"), "disabled": tr("停用")},
                    value="all",
                ).classes("w-40")
                ui.button(tr("查询"), on_click=search)
                ui.button(tr("重置"), on_click=reset).props("outline color=grey-7")
            with ui.card().classes("admin-content-card w-full").props("flat"):
                with ui.row().classes("admin-content-actions w-full justify-end gap-2"):
                    ui.button(tr("单列表单"), on_click=lambda: show_form()).props(
                        "outline color=grey-7"
                    )
                    ui.button(tr("分组表单"), on_click=lambda: show_form(True))
                listing()
            with ui.card().classes("admin-content-card w-full").props("flat"):
                ui.label(tr("空数据样式")).classes("text-sm font-semibold")
                empty_state(tr("暂无数据"), tr("点击新增按钮开始创建"))


style_debug_controller = StyleDebugController()
