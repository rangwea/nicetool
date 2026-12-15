"""Small, shared loading feedback for page content areas."""

import asyncio
from contextlib import asynccontextmanager, suppress

from nicegui import run, ui

from core.i18n import tr
from core.logger import get_logger


def render_content_loading(message=None):
    if message is None:
        message = tr("正在加载页面")
    with ui.column().classes(
        "app-content-loading w-full flex-1 items-center justify-center gap-3"
    ) as loading:
        ui.spinner(size="30px", color="primary")
        ui.label(message).classes("text-sm text-gray-500")
    return loading


@asynccontextmanager
async def delayed_loading(show):
    """Show feedback only while work is still pending after 150ms."""

    async def reveal():
        await asyncio.sleep(0.15)
        show()

    task = asyncio.create_task(reveal())
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


def load_section(loader, render):
    """只在原容器仍存在时渲染，避免旧查询覆盖新页面。"""
    with ui.column().classes("w-full gap-0") as host:
        loading = render_content_loading()
        loading.set_visibility(False)

        async def populate():
            try:
                async with delayed_loading(
                    lambda: not host.is_deleted and loading.set_visibility(True)
                ):
                    data = await run.io_bound(loader)
                if host.is_deleted:
                    return
                loading.delete()
                with host:
                    render(data)
            except Exception:
                get_logger(__name__).exception("加载列表失败")
                if not host.is_deleted:
                    host.clear()
                    with host:
                        ui.label(tr("加载失败，请刷新重试")).classes("text-negative")

        ui.timer(0.01, populate, once=True)
