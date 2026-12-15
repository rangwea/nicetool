import os
import re
from collections.abc import Callable
from typing import Any

from core.logger import get_logger
from core.settings import settings
from service.tool_runtime import compile_tool, load_tool_source
from service.tool_storage import get_tool_storage

# 获取日志器
logger = get_logger(__name__)

_TOOL_IDENTITY_PATTERN = re.compile(r"^[a-z0-9_-]+$")


def _validate_tool_identity(project_name: str, tool_name: str) -> None:
    """拒绝可能逃逸工具根目录的项目名和工具名。"""
    if not _TOOL_IDENTITY_PATTERN.fullmatch(project_name or ""):
        raise ValueError(f"项目名称不合法: {project_name!r}")
    if not _TOOL_IDENTITY_PATTERN.fullmatch(tool_name or ""):
        raise ValueError(f"工具名称不合法: {tool_name!r}")


class ToolNotFoundError(FileNotFoundError):
    pass


class ToolLoadError(RuntimeError):
    pass


def prepare_tool(project_name: str, tool_name: str, *, include_title=False):
    """I/O and compilation only. Module execution needs the NiceGUI context."""
    _validate_tool_identity(project_name, tool_name)
    title = tool_name
    if include_title:
        row = get_tool_storage().load_snapshot(project_name, tool_name)
        if not row:
            raise ToolNotFoundError("工具不存在或未发布")
        content, title = row
    else:
        content = get_tool_storage().load_current(project_name, tool_name)
    if content is None:
        raise ToolNotFoundError(f"工具不存在或未发布: {project_name}/{tool_name}")
    path = os.path.join(os.path.abspath(settings.get_tools_dir()), project_name, tool_name + ".py")
    try:
        compile_tool(content, path)
    except (ValueError, SyntaxError) as exc:
        raise ToolLoadError(f"工具加载失败: {exc}") from exc
    return (f"tools_{project_name}_{tool_name}", content, path), title or tool_name


def execute_prepared_tool(snapshot):
    try:
        return load_tool_source(*snapshot)
    except Exception as exc:
        raise ToolLoadError("工具加载失败") from exc


def load_and_execute_project_tool(
    project_name: str, tool_name: str
) -> tuple[Callable[..., Any], bool]:
    return execute_prepared_tool(prepare_tool(project_name, tool_name)[0])


def get_tool_by_name(
    tool_name: str, project_name: str | None = None
) -> dict[str, Any] | None:
    """根据名称获取工具信息"""
    try:
        from service.tool_manage_service import list_tools

        tools = list_tools(project=project_name)

        for tool in tools:
            if tool.get("name") == tool_name:
                if project_name is None or tool.get("project") == project_name:
                    return tool

        return None

    except Exception as e:
        logger.error(f"获取工具信息失败: {e}")
        return None
