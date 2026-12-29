"""name: Hello NiceTool
description: 输入名称并调用 Python 接口
tags: demo
"""
from fastapi import FastAPI, Query

app = FastAPI()


@app.get("/api/hello")
def hello(name: str = Query(max_length=64)):
    return {"message": f"Hello, {name}!"}
