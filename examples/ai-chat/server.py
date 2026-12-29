"""name: 销售分析助手
description: AI 多轮对话与销售统计测试
tags: 销售,AI 对话,数据分析
"""

from fastapi import FastAPI

app = FastAPI()


@app.get("/api/sales")
def sales():
    return {
        "10": [120000, 85000, 45000],
        "11": [138000, 80000, 62000],
        "12": [156000, 96000, 68000],
    }
