"""
枚举管理控制器
支持手动表单、JSON、Java enum 三种方式创建枚举，并管理 key-value-备注
"""

from typing import Any, Dict, List

from nicegui import ui

from component.admin_form import style_admin_form
from component.admin_table import admin_table
from core.i18n import template, tr
from models.enum_definition import EnumDefinitionCreate, EnumDefinitionUpdate
from public.admin.base_controller import BaseController, Menu
from service import enum_parser, enum_service

JAVA_EXAMPLE = """public enum ContentType {
    /**
     * 独立音乐人 垂类
     */
    YIN_YUE_REN(1, "垂类组"),
    /**
     * 内地
     */
    MAINLAND(2, "内地组");
}"""

JSON_EXAMPLE = """[
  {"key": "ACTIVE", "value": "1", "remark": "启用"},
  {"key": "INACTIVE", "value": "0", "remark": "禁用"}
]"""


class EnumManagementController(BaseController):
    """枚举管理"""

    def __init__(self):
        super().__init__()
        self.enums_data: List[Dict[str, Any]] = []
        self.search_query = ""

    def menu(self) -> Menu:
        return Menu(icon="list_alt", label=tr("枚举管理"), color="primary")

    def render(self):
        self.refresh_data(silent=True)

        with ui.column().classes("admin-workspace w-full gap-3"):
            with ui.row().classes("w-full justify-between items-start gap-3 flex-wrap"):
                with ui.column().classes("gap-0.5"):
                    ui.label(tr("枚举管理")).classes(
                        "text-lg font-semibold app-text-primary"
                    )
                    ui.label(tr("集中维护业务枚举及其键值映射")).classes(
                        "text-xs text-gray-500"
                    )
                with ui.row().classes("gap-2"):
                    ui.button(tr("刷新"), on_click=self.refresh_data).props(
                        "color=grey-7 outline dense"
                    )
                    ui.button(tr("新增枚举"), on_click=self.show_create_dialog).props(
                        "color=primary dense"
                    )

            with ui.card().classes("w-full").props("flat"):
                with ui.card_section().classes("w-full py-3 px-3 sm:px-4"):
                    ui.input(
                        placeholder=tr("搜索名称或描述..."),
                        on_change=self.on_search_change,
                    ).props("outlined dense color=primary clearable").classes("w-full")

            with ui.card().classes("w-full").props("flat"):
                self.render_enum_table()

    @ui.refreshable
    def render_enum_table(self):
        filtered = self.get_filtered_enums()

        if not filtered:
            with ui.column().classes("w-full items-center py-10 gap-1.5"):
                ui.icon("list_alt").classes("text-4xl text-gray-300")
                ui.label(tr("暂无枚举定义")).classes("text-sm font-medium text-gray-700")
                ui.label(tr("点击「新增枚举」开始创建")).classes("text-sm text-gray-400")
            return

        columns = [
            {
                "name": "id",
                "label": "ID",
                "field": "id",
                "align": "center",
                "sortable": True,
            },
            {
                "name": "name",
                "label": tr("名称"),
                "field": "name",
                "align": "left",
                "sortable": True,
            },
            {
                "name": "description",
                "label": tr("描述"),
                "field": "description",
                "align": "left",
            },
            {
                "name": "values_summary",
                "label": tr("枚举值"),
                "field": "values_summary",
                "align": "left",
            },
            {
                "name": "values_count",
                "label": tr("数量"),
                "field": "values_count",
                "align": "center",
                "sortable": True,
            },
            {"name": "actions", "label": tr("操作"), "field": "actions", "align": "center"},
        ]

        table = (
            admin_table(columns=columns, rows=filtered, row_key="id")
            .props("color=primary flat dense separator=horizontal")
            .classes("w-full")
        )

        table.add_slot(
            "body-cell-values_summary",
            """
            <q-td :props="props">
                <span class="text-grey-8 text-caption">{{ props.value }}</span>
            </q-td>
        """,
        )

        table.add_slot(
            "body-cell-actions",
            template("""
            <q-td :props="props">
                <div class="q-gutter-xs">
                    <q-btn icon="format_list_bulleted" color="teal" flat round size="sm"
                           @click="$parent.$emit('values', props.row)">
                        <q-tooltip>管理枚举值</q-tooltip>
                    </q-btn>
                    <q-btn icon="edit" color="primary" flat round size="sm"
                           @click="$parent.$emit('edit', props.row)">
                        <q-tooltip>编辑</q-tooltip>
                    </q-btn>
                    <q-btn icon="delete" color="negative" flat round size="sm"
                           @click="$parent.$emit('delete', props.row)">
                        <q-tooltip>删除</q-tooltip>
                    </q-btn>
                </div>
            </q-td>
        """),
        )

        table.on("values", self.show_values_dialog)
        table.on("edit", self.edit_enum)
        table.on("delete", self.delete_enum)

    def _format_row(self, item: Dict[str, Any]) -> Dict[str, Any]:
        values = item.get("values") or []
        preview_keys = [v.get("key", "") for v in values[:5]]
        summary = ", ".join(preview_keys)
        if len(values) > 5:
            summary += f" … (+{len(values) - 5})"
        row = dict(item)
        row["values_summary"] = summary or "—"
        row["values_count"] = len(values)
        return row

    def get_filtered_enums(self) -> List[Dict[str, Any]]:
        filtered = [self._format_row(item) for item in self.enums_data]
        if self.search_query:
            q = self.search_query.lower()
            filtered = [
                row
                for row in filtered
                if q in str(row.get("name", "")).lower()
                or q in str(row.get("description", "")).lower()
            ]
        return filtered

    def refresh_data(self, silent: bool = False):
        try:
            records = enum_service.list_enum_definitions()
            self.enums_data = [r.model_dump() for r in records]
            self.render_enum_table.refresh()
        except Exception as exc:
            self.logger.error(tr("刷新枚举数据失败: {}").format(exc))
            ui.notify(tr("刷新失败: {}").format(exc), type="negative")

    def on_search_change(self, e):
        self.search_query = e.value or ""
        self.render_enum_table.refresh()

    def _render_values_editor(
        self,
        values: List[Dict[str, str]],
        table_refresh: ui.refreshable,
    ):
        """可编辑的枚举值列表（就地修改 values 列表）"""

        @ui.refreshable
        def values_table():
            if not values:
                ui.label(tr("暂无枚举值，请在下方添加")).classes("text-grey-6 text-sm py-4")
                return

            cols = [
                {"name": "key", "label": "Key", "field": "key", "align": "left"},
                {"name": "value", "label": "Value", "field": "value", "align": "left"},
                {"name": "remark", "label": tr("备注"), "field": "remark", "align": "left"},
                {
                    "name": "actions",
                    "label": tr("操作"),
                    "field": "actions",
                    "align": "center",
                },
            ]
            rows = [{**v, "index": i} for i, v in enumerate(values)]
            tbl = (
                admin_table(columns=cols, rows=rows, row_key="index")
                .props("flat dense")
                .classes("w-full")
            )
            tbl.add_slot(
                "body-cell-actions",
                """
                <q-td :props="props">
                    <q-btn icon="edit" color="primary" flat round size="sm"
                           @click="$parent.$emit('edit_value', props.row)" />
                    <q-btn icon="delete" color="negative" flat round size="sm"
                           @click="$parent.$emit('delete_value', props.row)" />
                </q-td>
            """,
            )

            def on_edit_value(e):
                row = e.args
                self._show_value_form_dialog(
                    values,
                    row["index"],
                    values_table.refresh,
                    table_refresh,
                )

            def on_delete_value(e):
                idx = e.args["index"]
                if 0 <= idx < len(values):
                    values.pop(idx)
                    values_table.refresh()
                    table_refresh.refresh()

            tbl.on("edit_value", on_edit_value)
            tbl.on("delete_value", on_delete_value)

        values_table()

        with ui.row().classes("w-full gap-2 items-end mt-2"):
            key_input = ui.input("Key").props("outlined dense").classes("flex-1")
            value_input = ui.input("Value").props("outlined dense").classes("flex-1")
            remark_input = ui.input(tr("备注")).props("outlined dense").classes("flex-1")

            def add_value():
                key = (key_input.value or "").strip()
                if not key:
                    ui.notify(tr("Key 不能为空"), type="warning")
                    return
                if any(v["key"] == key for v in values):
                    ui.notify(tr("Key '{}' 已存在").format(key), type="warning")
                    return
                values.append(
                    {
                        "key": key,
                        "value": (value_input.value or key).strip(),
                        "remark": (remark_input.value or "").strip(),
                    }
                )
                key_input.value = ""
                value_input.value = ""
                remark_input.value = ""
                values_table.refresh()
                table_refresh.refresh()

            ui.button(tr("添加"), icon="add", on_click=add_value).props(
                "color=primary dense"
            )

    def _show_value_form_dialog(
        self,
        values: List[Dict[str, str]],
        index: int,
        values_refresh,
        outer_refresh,
    ):
        current = values[index]
        with ui.dialog() as dialog, ui.card().classes("w-full max-w-lg"):
            ui.label(tr("编辑枚举值")).classes("text-lg font-semibold mb-4")
            key_input = (
                ui.input("Key", value=current["key"])
                .props("outlined dense")
                .classes("w-full")
            )
            value_input = (
                ui.input("Value", value=current["value"])
                .props("outlined dense")
                .classes("w-full")
            )
            remark_input = (
                ui.input(tr("备注"), value=current["remark"])
                .props("outlined dense")
                .classes("w-full")
            )

            def save():
                key = (key_input.value or "").strip()
                if not key:
                    ui.notify(tr("Key 不能为空"), type="warning")
                    return
                if any(i != index and v["key"] == key for i, v in enumerate(values)):
                    ui.notify(tr("Key '{}' 已存在").format(key), type="warning")
                    return
                values[index] = {
                    "key": key,
                    "value": (value_input.value or key).strip(),
                    "remark": (remark_input.value or "").strip(),
                }
                dialog.close()
                values_refresh()
                outer_refresh()

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button(tr("取消"), on_click=dialog.close).props("flat")
                ui.button(tr("保存"), on_click=save).props("color=primary")
        style_admin_form(dialog)
        dialog.open()

    def show_create_dialog(self):
        draft_values: List[Dict[str, str]] = []

        with ui.dialog() as dialog, ui.card().classes("w-full max-w-3xl"):
            ui.label(tr("新增枚举")).classes("text-lg font-semibold mb-2")
            name_input = (
                ui.input(tr("枚举名称")).props("outlined dense required").classes("w-full")
            )
            desc_input = ui.textarea(tr("描述")).props("outlined dense").classes("w-full")

            @ui.refreshable
            def preview_label():
                ui.label(tr("当前共 {} 个枚举值").format(len(draft_values))).classes(
                    "text-sm text-grey-7 mb-2"
                )

            preview_label()

            with ui.tabs().classes("w-full") as tabs:
                manual_tab = ui.tab(tr("手动添加"))
                json_tab = ui.tab(tr("JSON 解析"))
                java_tab = ui.tab("Java Enum")

            with ui.tab_panels(tabs, value=manual_tab).classes("w-full"):
                with ui.tab_panel(manual_tab):
                    self._render_values_editor(draft_values, preview_label)

                with ui.tab_panel(json_tab):
                    ui.label(tr("粘贴 JSON（对象或数组）")).classes("text-sm text-grey-7")
                    json_area = (
                        ui.textarea(value=template(JSON_EXAMPLE))
                        .props("outlined rows=10")
                        .classes("w-full font-mono text-sm")
                    )

                    def apply_json():
                        try:
                            parsed = enum_parser.parse_json_values(
                                json_area.value or ""
                            )
                            draft_values.clear()
                            draft_values.extend(parsed)
                            preview_label.refresh()
                            ui.notify(tr("已解析 {} 个枚举值").format(len(parsed)), type="positive")
                        except Exception as exc:
                            ui.notify(tr(str(exc)), type="negative")

                    ui.button(tr("解析并预览"), icon="code", on_click=apply_json).props(
                        "color=primary outline dense"
                    )

                with ui.tab_panel(java_tab):
                    ui.label(tr("粘贴 Java enum 源码")).classes("text-sm text-grey-7")
                    java_area = (
                        ui.textarea(value=template(JAVA_EXAMPLE))
                        .props("outlined rows=10")
                        .classes("w-full font-mono text-sm")
                    )

                    def apply_java():
                        try:
                            parsed = enum_parser.parse_java_enum(java_area.value or "")
                            draft_values.clear()
                            draft_values.extend(parsed)
                            preview_label.refresh()
                            ui.notify(tr("已解析 {} 个枚举值").format(len(parsed)), type="positive")
                        except Exception as exc:
                            ui.notify(tr(str(exc)), type="negative")

                    ui.button(tr("解析并预览"), icon="coffee", on_click=apply_java).props(
                        "color=primary outline dense"
                    )

            def submit():
                name = (name_input.value or "").strip()
                if not name:
                    ui.notify(tr("请填写枚举名称"), type="warning")
                    return
                if not draft_values:
                    ui.notify(tr("请至少添加一个枚举值"), type="warning")
                    return
                try:
                    enum_service.create_enum_definition(
                        EnumDefinitionCreate(
                            name=name,
                            description=desc_input.value or "",
                            values=list(draft_values),
                        )
                    )
                    ui.notify(tr("枚举 '{}' 创建成功").format(name), type="positive")
                    dialog.close()
                    self.refresh_data(silent=True)
                except Exception as exc:
                    ui.notify(tr(str(exc)), type="negative")

            with ui.row().classes("w-full justify-end gap-2 mt-6"):
                ui.button(tr("取消"), on_click=dialog.close).props("flat")
                ui.button(tr("创建"), on_click=submit).props("color=primary")

        style_admin_form(dialog)
        dialog.open()

    def show_values_dialog(self, e):
        row = e.args
        enum_id = row["id"]
        detail = enum_service.get_enum_definition(enum_id)
        if not detail:
            ui.notify(tr("枚举不存在"), type="warning")
            return

        values: List[Dict[str, str]] = [dict(v) for v in (detail.values or [])]

        with ui.dialog() as dialog, ui.card().classes("w-full max-w-3xl"):
            ui.label(tr("管理枚举值 — {}").format(detail.name)).classes(
                "text-lg font-semibold mb-2"
            )

            @ui.refreshable
            def header_info():
                ui.label(tr("共 {} 项").format(len(values))).classes("text-sm text-grey-7 mb-2")

            header_info()
            self._render_values_editor(values, header_info)

            def save_values():
                try:
                    enum_service.update_enum_definition(
                        enum_id,
                        EnumDefinitionUpdate(values=list(values)),
                    )
                    ui.notify(tr("枚举值已保存"), type="positive")
                    dialog.close()
                    self.refresh_data(silent=True)
                except Exception as exc:
                    ui.notify(tr(str(exc)), type="negative")

            with ui.row().classes("w-full justify-end gap-2 mt-6"):
                ui.button(tr("取消"), on_click=dialog.close).props("flat")
                ui.button(tr("保存"), on_click=save_values).props("color=primary")

        style_admin_form(dialog)
        dialog.open()

    def edit_enum(self, e):
        row = e.args
        enum_id = row["id"]
        detail = enum_service.get_enum_definition(enum_id)
        if not detail:
            ui.notify(tr("枚举不存在"), type="warning")
            return

        with ui.dialog() as dialog, ui.card().classes("w-full max-w-lg"):
            ui.label(tr("编辑枚举")).classes("text-lg font-semibold mb-4")
            name_input = (
                ui.input(tr("名称"), value=detail.name)
                .props("outlined dense required")
                .classes("w-full")
            )
            desc_input = (
                ui.textarea(tr("描述"), value=detail.description or "")
                .props("outlined dense")
                .classes("w-full")
            )

            def save():
                name = (name_input.value or "").strip()
                if not name:
                    ui.notify(tr("名称不能为空"), type="warning")
                    return
                try:
                    result = enum_service.update_enum_definition(
                        enum_id,
                        EnumDefinitionUpdate(
                            name=name,
                            description=desc_input.value or "",
                        ),
                    )
                    if result:
                        ui.notify(tr("保存成功"), type="positive")
                        dialog.close()
                        self.refresh_data(silent=True)
                    else:
                        ui.notify(tr("枚举不存在"), type="warning")
                except Exception as exc:
                    ui.notify(tr(str(exc)), type="negative")

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button(tr("取消"), on_click=dialog.close).props("flat")
                ui.button(tr("保存"), on_click=save).props("color=primary")

        style_admin_form(dialog)
        dialog.open()

    def delete_enum(self, e):
        row = e.args

        with ui.dialog() as dialog, ui.card().classes("w-full max-w-md"):
            ui.label(tr("确认删除")).classes("text-lg font-semibold mb-4")
            ui.label(tr("确定删除枚举「{}」？此操作不可撤销。").format(row['name'])).classes(
                "text-grey-7 mb-6"
            )

            def confirm():
                try:
                    if enum_service.delete_enum_definition(row["id"]):
                        ui.notify(tr("删除成功"), type="positive")
                        dialog.close()
                        self.refresh_data(silent=True)
                    else:
                        ui.notify(tr("枚举不存在"), type="warning")
                except Exception as exc:
                    ui.notify(tr(str(exc)), type="negative")

            with ui.row().classes("w-full justify-end gap-2"):
                ui.button(tr("取消"), on_click=dialog.close).props("flat")
                ui.button(tr("删除"), on_click=confirm).props("color=negative")

        dialog.open()


enum_management_controller = EnumManagementController()
