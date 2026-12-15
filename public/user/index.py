"""工具市场的兼容入口。"""

from fastapi import Request
from nicegui import ui

from core.error_handler import handle_service_errors
from core.i18n import LocalizedPage, tr
from core.logger import get_logger

logger = get_logger(__name__)


@LocalizedPage("/user/index")
@handle_service_errors("用户页面加载失败")
def user_dashboard(request: Request):
    from public.market import render_market

    render_market(request)


def _tool_display_name(tool: dict) -> str:
    return tool.get("title") or tool.get("name") or tr("未命名工具")


def use_tool(tool: dict) -> None:
    try:
        logger.info(f"用户使用工具: {tool.get('name')}")
        project_name = tool.get("project", "")
        tool_name = tool.get("name", "")
        if not project_name or not tool_name:
            raise ValueError(tr("工具项目或文件标识为空"))
        ui.navigate.to(f"/user/tools/{project_name}/{tool_name}")
    except Exception as e:
        logger.error(f"打开工具失败: {e}")
        ui.notify(tr("打开工具失败: {}").format(e), type="negative")
