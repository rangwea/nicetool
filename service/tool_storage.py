"""使用 MySQL 保存 Tool 内容，本地 tools/ 目录仅作为运行缓存。"""

import hashlib
import os
import re
from datetime import datetime
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any

from sqlalchemy.exc import IntegrityError, OperationalError
from sqlmodel import select

from core.database import db_manager
from core.logger import get_logger
from core.settings import settings
from models.auth import AuthUserResource
from models.tool import Tool, ToolVersion
from models.workspace import MarketTool
from service.tool_metadata import parse_tool_metadata

logger = get_logger(__name__)


class ToolStorageError(RuntimeError):
    """The active version could not be read from the authoritative store."""


class VersionConflict(Exception):
    """提交时工具版本已变化。"""


def _conflict():
    return {
        "success": False,
        "code": "version_conflict",
        "error": "工具版本已变化，请保留修改并重新读取最新版本后再发布",
    }


def refresh_published_cache(storage, project, name, result):
    """仅在数据库提交后刷新缓存，失败不应导致重复发布。"""
    if result.get("success"):
        try:
            path = storage.restore_current_to_local(project, name)
            if path:
                result["local_path"] = path
        except Exception:
            logger.exception("正式版本已发布，本地缓存恢复失败")
            result["cache_warning"] = "本地缓存未更新，工具仍使用数据库正式版本运行"
    return result


class ToolStorage:
    """使用 MySQL LONGTEXT 保存工具源码版本。"""

    def save_current(
        self,
        project: str,
        tool_name: str,
        content: str,
        created_by: str = "system",
        *,
        expected_version: str | None = None,
        market_owner_id: int | None = None,
        expected_tool_id: int | None = None,
    ) -> dict[str, Any]:
        if not db_manager:
            return {"success": False, "error": "数据库连接不可用"}

        filename = _filename_for(tool_name)
        content_sha256 = _sha256(content)
        try:
            with db_manager.session_scope() as session:
                # Lock before allocating a version, even for clients without a base version.
                tool = session.exec(
                    select(Tool)
                    .where(Tool.project == project, Tool.filename == filename)
                    .with_for_update()
                ).first()
                if expected_tool_id is not None and (
                    not tool or tool.id != expected_tool_id
                ):
                    raise VersionConflict
                if market_owner_id is not None:
                    if project != f"user_{market_owner_id}":
                        raise PermissionError
                    if tool:
                        owner = session.get(MarketTool, tool.id, with_for_update=True)
                        if not owner or owner.owner_id != market_owner_id:
                            raise PermissionError
                if expected_version == "":
                    if tool is not None:
                        raise VersionConflict
                elif expected_version is not None or expected_tool_id is not None:
                    if not tool or tool.current_version != expected_version:
                        raise VersionConflict
                now = datetime.now()
                is_new = tool is None
                tool = _ensure_tool_record(
                    session, project, filename, content, now, tool
                )
                if market_owner_id is not None:
                    if is_new:
                        tool.creator = tool.creator or created_by
                        session.add(
                            MarketTool(tool_id=tool.id, owner_id=market_owner_id)
                        )
                    grant = session.exec(
                        select(AuthUserResource.id).where(
                            AuthUserResource.user_id == market_owner_id,
                            AuthUserResource.resource_type == "project",
                            AuthUserResource.resource_name == project,
                        )
                    ).first()
                    if grant is None:
                        session.add(
                            AuthUserResource(
                                user_id=market_owner_id,
                                resource_type="project",
                                resource_name=project,
                            )
                        )
                version = _next_version(session, tool.id)
                tool_version = ToolVersion(
                    tool_id=tool.id,
                    version=version,
                    content=content,
                    content_sha256=content_sha256,
                    content_size=len(content.encode("utf-8")),
                    status="published",
                    created_by=created_by,
                    created_at=now,
                    published_at=now,
                )
                session.add(tool_version)
                tool.current_version = version
                tool.published_at = now
                tool.updated_at = now
                session.add(tool)

                result = {
                    "success": True,
                    "tool_id": tool.id,
                    "version": version,
                    "content_sha256": content_sha256,
                    "content_size": tool_version.content_size,
                }
            logger.info(f"工具版本已保存到 MySQL: {project}/{filename}@{version}")
            return result
        except PermissionError:
            return {
                "success": False,
                "code": "permission_denied",
                "error": "不能覆盖其他用户或平台工具",
            }
        except VersionConflict:
            return _conflict()
        except (IntegrityError, OperationalError) as exc:
            # Duplicate key, lock timeout or concurrent first-insert deadlock.
            if exc.orig.args[:1] in (
                (1062,),
                (1205,),
                (1213,),
            ) or "UNIQUE constraint failed" in str(exc.orig):
                return _conflict()
            logger.exception("保存工具版本失败")
        except Exception:
            logger.exception("保存工具版本失败")
        return {
            "success": False,
            "code": "storage_error",
            "error": "工具保存失败，请稍后重试",
        }

    def load_current(self, project: str, tool_name: str) -> str | None:
        row = self.load_snapshot(project, tool_name)
        return row[0] if row else None

    def load_snapshot(self, project: str, tool_name: str):
        if not db_manager:
            raise ToolStorageError("数据库连接不可用")
        try:
            with db_manager.session_scope() as session:
                return session.exec(
                    select(ToolVersion.content, Tool.display_name)
                    .select_from(Tool)
                    .join(
                        ToolVersion,
                        (ToolVersion.tool_id == Tool.id)
                        & (ToolVersion.version == Tool.current_version),
                    )
                    .where(
                        Tool.project == project,
                        Tool.filename == _filename_for(tool_name),
                        ToolVersion.status == "published",
                    )
                ).first()
        except Exception as exc:
            raise ToolStorageError("工具版本读取失败") from exc

    def restore_current_to_local(self, project: str, tool_name: str) -> str | None:
        content = self.load_current(project, tool_name)
        if content is None:
            return None

        filepath = _local_tool_path(project, tool_name)
        _write_cache(filepath, content)
        return filepath

    def restore_all_current_to_local(self) -> dict[str, Any]:
        if not db_manager:
            return {"success": False, "restored": 0, "errors": ["数据库连接不可用"]}

        restored = 0
        errors: list[str] = []
        # Preserve local-file compatibility without re-querying every tool.
        try:
            with db_manager.session_scope() as session:
                statement = (
                    select(Tool.project, Tool.filename, ToolVersion.content)
                    .join(
                        ToolVersion,
                        (ToolVersion.tool_id == Tool.id)
                        & (ToolVersion.version == Tool.current_version),
                    )
                    .where(ToolVersion.status == "published", Tool.filename.endswith(".nt"))
                    .execution_options(yield_per=16)
                )
                for project, filename, content in session.exec(statement):
                    try:
                        _write_cache(_local_tool_path(project, filename), content)
                        restored += 1
                    except (OSError, ValueError) as exc:
                        errors.append(f"{project}/{filename}: {exc}")
        except Exception as exc:
            logger.exception("恢复工具缓存失败")
            errors.append(str(exc))

        return {"success": not errors, "restored": restored, "errors": errors}

    def delete_tool(self, project: str, tool_name: str) -> bool:
        if not db_manager:
            return False

        filename = _filename_for(tool_name)
        now = datetime.now()
        try:
            with db_manager.session_scope() as session:
                tool_statement = select(Tool).where(
                    Tool.project == project,
                    Tool.filename == filename,
                )
                tool = session.exec(tool_statement).first()
                if not tool:
                    return False
                statement = (
                    select(ToolVersion)
                    .where(ToolVersion.tool_id == tool.id)
                    .where(ToolVersion.status == "published")
                )
                for version in session.exec(statement).all():
                    version.status = "deleted"
                    version.deleted_at = now
                    session.add(version)

                tool.current_version = None
                tool.updated_at = now
                session.add(tool)

            logger.info(f"工具存储已标记删除: {project}/{filename}")
            return True
        except Exception as e:
            logger.error(f"删除工具存储失败 {project}/{filename}: {e}")
            return False


def get_tool_storage() -> ToolStorage:
    """获取 MySQL 工具存储。"""
    return ToolStorage()


def restore_all_current_tools() -> dict[str, Any]:
    """恢复所有当前工具到本地运行缓存。"""
    return get_tool_storage().restore_all_current_to_local()


def delete_tool_from_db(project: str, filename: str) -> bool:
    """从 Tool 表删除单个工具索引记录。"""
    if not db_manager:
        logger.warning("数据库连接不可用，跳过 DB 删除")
        return False

    try:
        with db_manager.session_scope() as session:
            statement = select(Tool).where(
                Tool.project == project,
                Tool.filename == filename,
            )
            tool = session.exec(statement).first()
            if tool:
                session.delete(tool)
                logger.info(f"工具 DB 记录已删除: {project}/{filename}")
            else:
                logger.debug(
                    f"delete_tool_from_db: Tool 记录不存在，跳过: {project}/{filename}"
                )
        return True
    except Exception as e:
        logger.error(f"delete_tool_from_db 失败 {project}/{filename}: {e}")
        return False


def _ensure_tool_record(
    session,
    project: str,
    filename: str,
    content: str,
    now: datetime,
    tool: Tool | None,
) -> Tool:
    try:
        metadata = parse_tool_metadata(content)
    except (SyntaxError, ValueError, TypeError):
        metadata = {}

    if not tool:
        tool = Tool(
            project=project,
            filename=filename,
            display_name=metadata.get("name", filename[:-3]),
            description=metadata.get("description") or None,
            creator=metadata.get("creator") or None,
            tags=metadata.get("tags") or None,
            created_at=now,
            updated_at=now,
        )
    else:
        tool.display_name = metadata.get("name", tool.display_name)
        tool.description = metadata.get("description") or tool.description
        tool.creator = metadata.get("creator") or tool.creator
        tool.tags = metadata.get("tags") or tool.tags
        tool.updated_at = now

    session.add(tool)
    session.flush()
    return tool


def _next_version(session, tool_id: int) -> str:
    statement = select(ToolVersion.version).where(ToolVersion.tool_id == tool_id)
    max_version = 0
    for version in session.exec(statement).all():
        match = re.fullmatch(r"v(\d+)", version or "")
        if match:
            max_version = max(max_version, int(match.group(1)))
    return f"v{max_version + 1}"


def _filename_for(tool_name: str) -> str:
    return tool_name if tool_name.endswith(".nt") else f"{tool_name}.nt"


def _write_cache(filepath: str, content: str):
    path = Path(filepath)
    data = content.encode("utf-8")
    try:
        if path.stat().st_size == len(data) and path.read_bytes() == data:
            return
    except FileNotFoundError:
        path.parent.mkdir(parents=True, exist_ok=True)
    # Readers should never see a partially written source file.
    with NamedTemporaryFile(dir=path.parent, delete_on_close=False) as stream:
        stream.write(data)
        stream.close()
        os.replace(stream.name, path)


def _local_tool_path(project: str, tool_name: str) -> str:
    return os.path.join(
        os.path.abspath(settings.get_tools_dir()),
        project,
        _filename_for(tool_name),
    )


def _sha256(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()
