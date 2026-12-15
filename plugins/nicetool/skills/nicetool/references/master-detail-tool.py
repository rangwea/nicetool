"""
project: nicetool
name: master_detail_tool_template
description: 订单及关联明细
creator: auto-generator
created_at: 2026-12-14
updated_at: 2026-12-14
tags: 订单,明细
"""

import logging

from nicegui import ui

from core.uix import paged_table
from core.uix.design import styled_table


async def orders(page, size, filters):
    # 替换为有权限过滤的分页查询
    start = (page - 1) * size + 1
    return [
        {"id": i, "name": f"商品订单 {i}"} for i in range(start, min(start + size, 24))
    ], 23


async def details(key):
    # 每个订单的固定摘要。实际明细无上限时为各 Tab 单独分页。
    return [{"item": f"物料 {key}", "count": key * 2}], f"订单 {key} 已创建"


def main():
    revision = 0

    def clear():
        nonlocal revision
        revision += 1
        heading.set_text("请选择订单")
        lines.rows = []
        history.set_text("")
        panel.visible = False

    async def load(page, size, filters):
        clear()
        return await orders(page, size, filters)

    async def select(event):
        key = event.args
        if not any(row["id"] == key for row in master.table.rows):
            return
        clear()
        current = revision
        heading.set_text(f"订单 {key} · 加载中")
        try:
            rows, log = await details(key)
        except Exception:
            logging.getLogger(__name__).exception("订单明细读取失败")
            if current == revision and not panel.is_deleted:
                heading.set_text("读取失败，请重新选择订单")
            return
        if current != revision or panel.is_deleted:
            return
        heading.set_text(f"订单 {key} · 关联明细")
        lines.rows = rows
        lines.update()
        history.set_text(log)
        panel.visible = True

    with ui.column().classes("app-workspace w-full gap-3"):
        with ui.card().classes("w-full"):
            master = paged_table(
                columns=[
                    {"name": k, "field": k, "label": v, "align": "left"}
                    for k, v in (("name", "订单"), ("actions", "操作"))
                ],
                row_key="id",
                loader=load,
                page_size=5,
            )
            master.table.add_slot(
                "body-cell-actions",
                """<q-td :props="props"><q-btn flat dense color="primary" label="查看明细" @click="$parent.$emit('select-order',props.row.id)" /></q-td>""",
            )
            master.table.on("select-order", select)
        with ui.card().classes("w-full"):
            heading = ui.label("请选择订单").classes("font-semibold")
            with ui.column().classes("w-full") as panel:
                with ui.tabs() as tabs:
                    items = ui.tab("明细")
                    events = ui.tab("流程")
                with ui.tab_panels(tabs, value=items).classes("w-full"):
                    with ui.tab_panel(items):
                        lines = styled_table(
                            columns=[
                                {"name": k, "field": k, "label": v}
                                for k, v in (("item", "物料"), ("count", "数量"))
                            ],
                            rows=[],
                            row_key="item",
                        ).classes("w-full")
                    with ui.tab_panel(events):
                        history = ui.label()
            panel.visible = False
        ui.timer(0.01, lambda: master.search({}), once=True)


if __name__ in {"__main__", "__mp_main__"}:
    main()
    ui.run(title="订单及关联明细", port=8080, show=True)
