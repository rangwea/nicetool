"""
project: demo
name: ai_chat
description: AI 多轮对话与销售统计测试
creator: auto-generator
created_at: 2026-12-14
updated_at: 2026-12-14
tags: 销售, AI 对话, 数据分析
"""

from nicegui import ui

from core.capabilities import ai
from core.i18n import tr
from core.uix.design import page_header, summary_bar


def main():
    MONTHS = {
        tr("10 月"): {tr("星河传媒"): 120000, tr("远山文化"): 85000, tr("云帆音乐"): 45000},
        tr("11 月"): {tr("星河传媒"): 138000, tr("远山文化"): 80000, tr("云帆音乐"): 62000},
        tr("12 月"): {tr("星河传媒"): 156000, tr("远山文化"): 96000, tr("云帆音乐"): 68000},
    }

    with ui.column().classes("app-workspace w-full max-w-5xl mx-auto p-4 gap-3"):
        page_header(
            tr("销售分析助手"), tr("2026 年第四季度 · 模拟销售数据，金额单位为人民币元")
        )
        with ui.row().classes("w-full items-center"):
            month = ui.toggle(list(MONTHS), value=tr("12 月"))
            ui.space()
            ui.label(tr("切换月份后可继续追问")).classes("text-sm text-gray-500")

        def context():
            return {tr("月份"): month.value, tr("门店销售额（元）"): MONTHS[month.value]}

        @ui.refreshable
        def summary():
            amounts = MONTHS[month.value]
            summary_bar([(name, f"¥{amount:,}") for name, amount in amounts.items()])

        month.on_value_change(lambda: summary.refresh())
        summary()
        ai.chat_panel(
            title=tr("销售问答"),
            instructions=tr("用中文回答。只依据提供的模拟数据和对话中确认的数据分析，注明月份和金额单位。缺少数据时请用户切换月份，不要猜测。"),
            context_provider=context,
            suggestions=[
                tr("本月销售总额是多少？"),
                tr("列出各门店的销售占比"),
                tr("销售金额最高的是哪家？"),
            ],
        )


if __name__ in {"__main__", "__mp_main__"}:
    main()
    ui.run(title="销售分析助手", port=8080, show=True)
