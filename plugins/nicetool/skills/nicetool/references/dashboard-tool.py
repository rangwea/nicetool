"""
project: nicetool
name: dashboard_tool_template
description: 渠道订单趋势
creator: auto-generator
created_at: 2026-12-14
updated_at: 2026-12-14
tags: 看板,统计
"""

import logging

from nicegui import ui

from core.uix.design import loading_state, summary_bar


async def aggregate(channel):
    # 实际看板由数据源按月份聚合，只返回展示区间。
    values = {"线上": [12, 16, 18, 15, 21, 26], "门店": [8, 9, 12, 13, 14, 17]}
    return (
        [sum(month) for month in zip(*values.values(), strict=True)]
        if channel == "全部"
        else values[channel]
    )


def main():
    busy = False

    async def refresh():
        nonlocal busy
        if busy:
            return
        busy = True
        channel.disable()
        loading.visible = True
        summary.clear()
        chart.visible = False
        try:
            counts = await aggregate(channel.value)
            if chart.is_deleted:
                return
            if not counts:
                with summary:
                    ui.label("暂无数据")
                return
            with summary:
                summary_bar(
                    [
                        ("订单总数", sum(counts)),
                        ("本月订单", counts[-1]),
                        ("月度峰值", max(counts)),
                    ]
                )
            chart.options["series"][0]["data"] = counts
            chart.visible = True
            chart.update()
        except Exception:
            logging.getLogger(__name__).exception("汇总失败")
            if not summary.is_deleted:
                with summary:
                    ui.label("汇总失败，请重新查询")
        finally:
            busy = False
            if not channel.is_deleted:
                channel.enable()
                loading.visible = False

    with ui.column().classes("app-workspace w-full gap-3"):
        with ui.card().classes("w-full"), ui.row().classes("items-center gap-2"):
            channel = ui.select(
                ["全部", "线上", "门店"], value="全部", label="销售渠道"
            ).classes("w-48")
            ui.button("查询", on_click=refresh)
        loading = loading_state()
        summary = ui.column().classes("w-full")
        with ui.card().classes("w-full"):
            ui.label("上半年订单趋势").classes("font-semibold")
            chart = ui.echart(
                {
                    "tooltip": {"trigger": "axis"},
                    "xAxis": {
                        "type": "category",
                        "data": [f"{m}月" for m in range(1, 7)],
                    },
                    "yAxis": {"type": "value"},
                    "series": [{"type": "bar", "name": "订单量", "data": []}],
                }
            ).classes("w-full h-72")
        ui.timer(0.01, refresh, once=True)


if __name__ in {"__main__", "__mp_main__"}:
    main()
    ui.run(title="渠道订单趋势", port=8080, show=True)
