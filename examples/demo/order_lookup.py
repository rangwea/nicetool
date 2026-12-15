"""
project: demo
name: order_lookup
description: 商品订单查询示例 - 筛选、稳定分页、完整状态和详情
creator: auto-generator
created_at: 2026-12-14
updated_at: 2026-12-14
tags: 查询, 分页, 详情
"""

import asyncio
import sqlite3
from contextlib import closing
from typing import Any, NamedTuple

from nicegui import ui

from core.i18n import template, tr
from core.uix import paged_table
from core.uix.design import tool_dialog


class QueryResult(NamedTuple):
    """一页查询结果。"""

    rows: list[dict[str, Any]]
    total: int


def query_business_data(
    keyword: str,
    status: str | None,
    page: int,
    page_size: int,
) -> QueryResult:
    """查询一页业务数据；生成真实工具时替换此函数体。

    BUSINESS REPLACEMENT POINT:
    1. 使用参数化查询分别获取 total 和当前页 rows。
    2. 在服务/数据层执行权限、租户和排序字段校验。
    3. 保持结果有稳定唯一的 row key。
    """
    # 自包含演示：真实工具改用业务数据库或上游分页接口。
    query = """
        WITH RECURSIVE numbers(id) AS (
            SELECT 1 UNION ALL SELECT id + 1 FROM numbers WHERE id < 47
        ), demo AS (
            SELECT id, ? || ' ' || id AS name,
                   CASE WHEN id % 2 = 0 THEN ? ELSE ? END AS status,
                   datetime('now') AS created_at
            FROM numbers
        )
    """
    conditions = " FROM demo WHERE instr(lower(name), lower(?)) > 0 AND (? IS NULL OR status = ?)"
    params = (tr("商品订单"), tr("正常"), tr("异常"), keyword, status, status)
    count_sql = query + "SELECT count(*)" + conditions
    page_sql = (
        query
        + "SELECT id, name, status, created_at"
        + conditions
        + " ORDER BY id LIMIT ? OFFSET ?"
    )
    with closing(sqlite3.connect(":memory:")) as conn:
        conn.row_factory = sqlite3.Row
        total = conn.execute(count_sql, params).fetchone()[0]
        rows = conn.execute(page_sql, (*params, page_size, (page - 1) * page_size))
        return QueryResult([dict(row) for row in rows], total)


async def load_page(page: int, size: int, filters: dict) -> QueryResult:
    return await asyncio.to_thread(
        query_business_data, filters["keyword"], filters["status"], page, size
    )


def main() -> None:
    async def search():
        await results.search(
            {"keyword": (keyword.value or "").strip(), "status": status.value}
        )

    async def reset():
        keyword.set_value("")
        status.set_value(None)
        await search()

    def show_detail(event):
        # Only display data from the current server result.
        row = next(
            (item for item in results.table.rows if item["id"] == event.args), None
        )
        if row is None:
            return
        body.clear()
        with body:
            for column in columns[:-1]:
                ui.label(f"{column['label']}：{row[column['field']]}")
        dialog.open()

    columns = [
        {"name": key, "label": title, "field": key, "align": "left"}
        for key, title in (
            ("id", "ID"),
            ("name", tr("订单名称")),
            ("status", tr("状态")),
            ("created_at", tr("时间")),
            ("actions", tr("操作")),
        )
    ]
    with ui.column().classes("app-workspace w-full gap-3"):
        with ui.card().classes("w-full"), ui.row().classes("w-full items-center gap-2"):
            keyword = (
                ui.input(tr("关键词"))
                .props("outlined dense clearable")
                .classes("min-w-48 flex-1")
                .mark("keyword-input")
            )
            keyword.on("keydown.enter", search)
            status = (
                ui.select([tr("正常"), tr("异常")], label=tr("状态"))
                .props("outlined dense clearable")
                .classes("w-40")
            )
            submit = ui.button(tr("查询"), on_click=search).mark("search-button")
            clear = ui.button(tr("重置"), on_click=reset).props("outline color=grey-7")
        with ui.card().classes("w-full"):
            results = paged_table(
                columns=columns,
                row_key="id",
                loader=load_page,
                controls=(submit, clear),
            )
            results.table.mark("result-table").add_slot(
                "body-cell-actions",
                template("""
                <q-td :props="props">
                    <q-btn flat dense color="primary" label="详情"
                        @click="$parent.$emit('detail', props.row.id)" />
                </q-td>
            """),
            )
            results.table.on("detail", show_detail)
        with tool_dialog(tr("详情")) as dialog:
            body = ui.column().classes("w-full gap-2")
            with ui.row().classes("w-full justify-end"):
                ui.button(tr("关闭"), on_click=dialog.close)
        ui.timer(0.01, search, once=True)


if __name__ in {"__main__", "__mp_main__"}:
    main()
    ui.run(title="商品订单查询", port=8080, show=True)
