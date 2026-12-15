"""
工具相关API接口和页面路由
"""

from contextlib import nullcontext
from uuid import uuid4

from fastapi import HTTPException, Request, status
from nicegui import run, ui

from component.content_loading import render_content_loading
from component.tool_shell import render_tool_shell
from core.auth.dependencies import current_user
from core.i18n import LocalizedPage, tr
from core.logger import get_logger, setup_tool_logging, tool_log_context
from core.settings import settings
from service.access_control_service import can_access_project
from service.tool_service import (
    ToolLoadError,
    ToolNotFoundError,
    execute_prepared_tool,
    prepare_tool,
)
from service.tool_storage import ToolStorageError

logger = get_logger(__name__)


@LocalizedPage("/user/tools/{project_name}/{tool_name}")
async def tools_handler(request: Request, project_name: str, tool_name: str):
    await render_project_tool(request, project_name, tool_name)


async def render_project_tool(
    request: Request,
    project_name: str,
    tool_name: str,
    *,
    show_header: bool = True,
    embedded: bool = False,
):
    """项目工具路由处理器"""
    logger.info(f"Loading project tool: {project_name}/{tool_name}")

    host = ui.context.slot.parent
    loading = None
    try:
        user = current_user(request)
        if not await run.io_bound(can_access_project, user, project_name):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail=tr("没有该项目的访问权限")
            )
        if not embedded:
            loading = render_content_loading(tr("正在打开工具"))
            await ui.context.client.connected()
        try:
            snapshot, title = await run.io_bound(
                prepare_tool, project_name, tool_name, include_title=True
            )
        finally:
            if loading is not None and not loading.is_deleted:
                loading.delete()
        if host.is_deleted:
            return
        tool_func, is_async = execute_prepared_tool(snapshot)
        for module_name in (snapshot[0], f"tools.{project_name}.{tool_name}"):
            setup_tool_logging(project_name, tool_name, module_name)
        with (
            nullcontext()
            if embedded
            else render_tool_shell(
                title=title, subtitle=project_name, mode="tool", show_header=show_header
            ),
            tool_log_context(project_name, tool_name),
        ):
            if is_async:
                await tool_func()
            else:
                tool_func()
    except HTTPException:
        raise
    except Exception as exc:
        if host.is_deleted:
            return
        reference = uuid4().hex[:12]
        logger.exception(f"工具渲染失败 [{reference}] {project_name}/{tool_name}")
        if isinstance(exc, ToolNotFoundError):
            message = tr("工具不存在或未发布")
        elif isinstance(exc, ToolStorageError):
            message = tr("工具服务暂时不可用，请稍后重试")
        elif isinstance(exc, ToolLoadError):
            message = tr("工具加载失败，请联系作者")
        else:
            message = tr("工具执行失败，请联系作者")
        with ui.column().classes("w-full items-center py-10 gap-3"):
            ui.icon("error_outline", size="3rem", color="negative")
            ui.label(message).classes("text-lg font-semibold")
            ui.label(tr("错误编号 {}").format(reference)).classes("text-xs text-gray-500")
            if not embedded:
                ui.button(
                    tr("返回工具市场"),
                    on_click=lambda: ui.navigate.to(settings.path_for("/user/index")),
                )
