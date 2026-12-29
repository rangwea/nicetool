"""工具正式版本的公共查询，不依赖市场或工作台导航。"""

from sqlmodel import select

from models.tool import Tool, ToolVersion


def published_tools_statement():
    return select(Tool).join(
        ToolVersion,
        (ToolVersion.tool_id == Tool.id)
        & (ToolVersion.version == Tool.current_version)
        & Tool.filename.endswith(".nt")
        & (ToolVersion.status == "published"),
    )
