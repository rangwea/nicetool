"""
project: demo
name: 商品订单查询
description: 商品订单查询示例 - 筛选、稳定分页、完整状态和详情
creator: auto-generator
created_at: 2026-12-14
updated_at: 2026-12-14
tags: 查询, 分页, 详情
"""

import sqlite3
from contextlib import closing
from typing import Any

from fastapi import FastAPI, Query
from pydantic import BaseModel

app = FastAPI()


class QueryResult(BaseModel):
    """一页查询结果。"""

    rows: list[dict[str, Any]]
    total: int


@app.get("/api/orders")
def query_business_data(
    keyword: str = "",
    status: str = "",
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    lang: str = "zh-CN",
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
    labels = (
        ("Product order", "Normal", "Flagged")
        if lang == "en-US"
        else ("商品订单", "正常", "异常")
    )
    params = (*labels, keyword, status or None, status or None)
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
        return QueryResult(rows=[dict(row) for row in rows], total=total)
