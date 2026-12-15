"""
project: nicetool
name: crud_tool_template
description: 分类管理
creator: auto-generator
created_at: 2026-12-14
updated_at: 2026-12-14
tags: 分类,维护
"""

from nicegui import ui

from core.uix import paged_table
from core.uix.design import tool_dialog


def main():
    # 演示数据仅在当前实例保留。接入业务库时在事务内复核权限与版本。
    items = {i: f"分类 {i}" for i in range(1, 13)}
    next_id = 13
    selected = None

    async def load(page, size, filters):
        first = (page - 1) * size
        keys = list(reversed(items))
        return [{"id": i, "name": items[i]} for i in keys[first : first + size]], len(
            items
        )

    def edit(key=None):
        nonlocal selected
        if key is not None and key not in items:
            return
        selected = key
        name.set_value(items.get(key, ""))
        editor.open()

    async def save():
        nonlocal next_id
        value = (name.value or "").strip()
        if (
            not value
            or len(value) > 60
            or any(v == value and k != selected for k, v in items.items())
        ):
            ui.notify("请输入不重复的分类名，最长 60 字", type="warning")
            return
        if not editor.value or results.busy:
            return
        if selected is None:
            items[next_id] = value
            next_id += 1
        elif selected in items:
            items[selected] = value
        editor.close()
        await results.search({})

    def confirm(key):
        nonlocal selected
        if key in items:
            selected = key
            question.set_text(f"确定删除「{items[key]}」？")
            removal.open()

    async def remove():
        if removal.value and not results.busy:
            items.pop(selected, None)
            removal.close()
            await results.search({})

    with ui.card().classes("app-workspace w-full"):
        with ui.row().classes("w-full justify-end"):
            add = ui.button("新增分类", on_click=lambda: edit())
        results = paged_table(
            columns=[
                {"name": k, "field": k, "label": v, "align": "left"}
                for k, v in (("id", "编号"), ("name", "分类名称"), ("actions", "操作"))
            ],
            row_key="id",
            loader=load,
            controls=[add],
        )
        results.table.add_slot(
            "body-cell-actions",
            """
          <q-td :props="props">
            <q-btn flat dense color="primary" label="编辑" @click="$parent.$emit('edit',props.row.id)" />
            <q-btn flat dense color="negative" label="删除" @click="$parent.$emit('remove',props.row.id)" />
          </q-td>""",
        )
        results.table.on("edit", lambda e: edit(e.args))
        results.table.on("remove", lambda e: confirm(e.args))
    with tool_dialog("维护分类") as editor:
        name = ui.input("分类名称").props("maxlength=60").classes("w-full")
        with ui.row().classes("w-full justify-end"):
            ui.button("取消", on_click=editor.close)
            ui.button("保存", on_click=save)
    with tool_dialog("确认删除") as removal:
        question = ui.label()
        with ui.row().classes("w-full justify-end"):
            ui.button("取消", on_click=removal.close)
            ui.button("确认删除", color="negative", on_click=remove)
    ui.timer(0.01, lambda: results.search({}), once=True)


if __name__ in {"__main__", "__mp_main__"}:
    main()
    ui.run(title="分类管理", port=8080, show=True)
