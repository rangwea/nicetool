"""
project: nicetool
name: batch_tool_template
description: 批量校验订单编号
creator: auto-generator
created_at: 2026-12-14
updated_at: 2026-12-14
tags: Excel,批处理
"""

import asyncio
import logging
from io import BytesIO
from zipfile import ZipFile

from nicegui import run, ui
from openpyxl import load_workbook

from core.uix import paged_table


def read_orders(data):
    with ZipFile(BytesIO(data)) as archive:
        if sum(info.file_size for info in archive.infolist()) > 8_000_000:
            raise ValueError("工作簿过大")
    book = load_workbook(
        BytesIO(data), read_only=True, data_only=True, keep_links=False
    )
    try:
        sheet = book.worksheets[0]
        sheet.reset_dimensions()
        values = []
        for row, (value,) in enumerate(
            sheet.iter_rows(min_col=1, max_col=1, values_only=True), 1
        ):
            if row > 501:
                raise ValueError("最多 500 行")
            if row == 1:
                if value != "订单号":
                    raise ValueError("表头错误")
            elif value is not None:
                values.append((row, str(value).strip()))
        if not values:
            raise ValueError("没有订单")
        return values
    finally:
        book.close()


def check_order(code, seen):
    if not code.isascii() or not code.isdigit() or len(code) > 20:
        return "格式错误"
    if code in seen:
        return "重复"
    seen.add(code)
    return "通过"


def main():
    output = []
    busy = False

    async def load(page, size, filters):
        start = (page - 1) * size
        return output[start : start + size], len(output)

    async def process(event):
        nonlocal busy
        if busy:
            return
        busy = True
        upload.disable()
        output.clear()
        result.table.visible = False
        message.set_text("正在读取文件")
        progress.set_value(0)
        try:
            records = await run.io_bound(read_orders, await event.file.read())
            seen = set()
            for start in range(0, len(records), 25):
                if progress.is_deleted:
                    return
                for row, code in records[start : start + 25]:
                    output.append(
                        {
                            "row": row,
                            "code": code[:40],
                            "status": check_order(code, seen),
                        }
                    )
                progress.set_value(len(output) / len(records))
                await asyncio.sleep(0)
            if not message.is_deleted:
                message.set_text(f"共 {len(output)} 条，通过 {len(seen)} 条")
                await result.search({})
        except Exception:
            logging.getLogger(__name__).exception("批量校验失败")
            if not message.is_deleted:
                message.set_text("读取失败，请检查 Excel 表头、格式和行数")
        finally:
            busy = False
            if not upload.is_deleted:
                upload.reset()
                upload.enable()

    with ui.card().classes("app-workspace w-full"):
        ui.label("首列标题为「订单号」，最多 500 行，文件不超过 1 MB。仅校验，不写入。")
        upload = (
            ui.upload(
                label="导入 Excel",
                auto_upload=True,
                max_file_size=1_000_000,
                on_upload=process,
                on_rejected=lambda: ui.notify(
                    "请选择 1 MB 以内的 xlsx 文件", type="warning"
                ),
            )
            .props("accept=.xlsx")
            .classes("w-full")
        )
        progress = ui.linear_progress(value=0).classes("w-full")
        message = ui.label("等待上传")
        result = paged_table(
            columns=[
                {"name": k, "label": v, "field": k, "align": "left"}
                for k, v in (
                    ("row", "行号"),
                    ("code", "订单号"),
                    ("status", "校验结果"),
                )
            ],
            row_key="row",
            loader=load,
        )


if __name__ in {"__main__", "__mp_main__"}:
    main()
    ui.run(title="批量校验订单编号", port=8080, show=True)
