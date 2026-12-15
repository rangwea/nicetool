"""
project: nicetool
name: api_tool_template
description: 订单状态接口查询
creator: auto-generator
created_at: 2026-12-14
updated_at: 2026-12-14
tags: 接口,订单
"""

import logging

import httpx
from nicegui import ui

from core.uix.design import loading_state


def demo_response(request):
    code = request.url.params["id"]
    if code == "404":
        return httpx.Response(404)
    return httpx.Response(200, json={"status": "已完成", "id": code})


async def lookup(code):
    # 正式接入时移除 MockTransport，服务地址与凭证从平台变量获取。
    async with httpx.AsyncClient(
        base_url="https://orders.invalid",
        transport=httpx.MockTransport(demo_response),
        timeout=8.0,
    ) as client:
        response = await client.get("/orders", params={"id": code})
        response.raise_for_status()
        data = response.json()
        if (
            not isinstance(data, dict)
            or data.get("id") != code
            or not isinstance(data.get("status"), str)
        ):
            raise ValueError("响应结构不符")
        return data["status"]


def main():
    busy = False

    async def submit():
        nonlocal busy
        if busy:
            return
        code = (field.value or "").strip()
        if not code.isascii() or not code.isdigit() or len(code) > 20:
            result.set_text("请输入 1 至 20 位数字")
            return
        busy = True
        button.disable()
        loading.visible = True
        result.set_text("")
        try:
            status = await lookup(code)
            text = f"订单 {code} · {status}"
        except httpx.TimeoutException:
            text = "请求超时，请稍后重试"
        except httpx.HTTPStatusError as exc:
            text = "未找到订单" if exc.response.status_code == 404 else "接口暂不可用"
        except (httpx.HTTPError, ValueError) as exc:
            logging.getLogger(__name__).error("订单状态查询失败 %s", type(exc).__name__)
            text = "查询失败，请稍后重试"
        finally:
            busy = False
            if not button.is_deleted:
                loading.visible = False
                button.enable()
        if not result.is_deleted:
            result.set_text(text)

    with ui.card().classes("app-workspace w-full"):
        with ui.row().classes("w-full items-center gap-2"):
            field = ui.input("订单号").classes("flex-1").props("maxlength=20")
            field.on("keydown.enter", submit)
            button = ui.button("查询", on_click=submit)
        loading = loading_state()
        loading.visible = False
        result = ui.label("输入 404 可演示未找到订单")


if __name__ in {"__main__", "__mp_main__"}:
    main()
    ui.run(title="订单状态接口查询", port=8080, show=True)
