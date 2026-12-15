"""Tool 发布与回滚服务。"""

import os
from typing import Any

from sqlmodel import select

from core.database import db_manager
from core.logger import get_logger
from core.settings import settings
from models.tool import Tool, ToolVersion
from service.tool_runtime import ToolEntryPointError, validate_tool_entrypoint
from service.tool_storage import get_tool_storage, refresh_published_cache

logger = get_logger(__name__)


def publish_tool(tool_id: int) -> dict[str, Any]:
    """将当前内容保存为新的已发布版本。"""
    if not db_manager:
        return {"success": False, "error": "数据库连接不可用"}
    try:
        tool = _get_tool(tool_id)
        if not tool:
            return {"success": False, "error": f"Tool 不存在: ID={tool_id}"}
        tool_name = _tool_name(tool.filename)
        storage = get_tool_storage()
        content = storage.load_current(tool.project, tool_name)
        if content is None:
            content = _read_local_tool_content(tool.project, tool.filename)
        if content is None:
            return {"success": False, "error": "当前工具内容不存在，无法发布"}
        try:
            validate_tool_entrypoint(content)
        except (SyntaxError, ToolEntryPointError) as exc:
            return {"success": False, "error": str(exc)}
        result = storage.save_current(
            tool.project, tool_name, content, created_by="publish",
            expected_version=tool.current_version, expected_tool_id=tool_id,
        )
        refresh_published_cache(storage, tool.project, tool_name, result)
        if result.get("success"):
            result["tag"] = f"{tool.filename}/{result['version']}"
            logger.info(
                f"发布 Tool 成功: {tool.project}/{tool.filename} -> {result['version']}"
            )
        return result
    except Exception as exc:
        logger.error(f"发布 Tool 失败: {exc}")
        return {"success": False, "error": str(exc)}


def rollback_tool(tool_id: int, version: str) -> dict[str, Any]:
    """将 Tool 回滚到指定版本。"""
    if not db_manager:
        return {"success": False, "error": "数据库连接不可用"}
    try:
        with db_manager.session_scope() as session:
            statement = (
                select(ToolVersion)
                .where(ToolVersion.tool_id == tool_id)
                .where(ToolVersion.version == version)
                .where(ToolVersion.status == "published")
                .order_by(ToolVersion.published_at.desc(), ToolVersion.id.desc())
            )
            version_row = session.exec(statement).first()
            if not version_row:
                return {"success": False, "error": f"版本不存在: {version}"}
            version_id = version_row.id

        from service.admin_tool_service import rollback_tool_to_version

        result = rollback_tool_to_version(tool_id, version_id)
        if result.get("success"):
            logger.info(f"回滚 Tool 成功: ID={tool_id} -> {version}")
        return result
    except Exception as exc:
        logger.error(f"回滚 Tool 失败: {exc}")
        return {"success": False, "error": str(exc)}


def _get_tool(tool_id: int) -> Tool | None:
    with db_manager.session_scope() as session:
        tool = session.get(Tool, tool_id)
        if not tool:
            return None
        session.expunge(tool)
        return tool


def _tool_name(filename: str) -> str:
    return filename[:-3] if filename.endswith(".py") else filename


def _read_local_tool_content(project: str, filename: str) -> str | None:
    filepath = os.path.join(
        os.path.abspath(settings.get_tools_dir()), project, filename
    )
    if not os.path.exists(filepath):
        return None
    with open(filepath, encoding="utf-8") as file:
        return file.read()
