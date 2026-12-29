"""
NiceTool 主应用
提供工具管理和Web界面
"""

from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI
from starlette.middleware.sessions import SessionMiddleware
from starlette.responses import RedirectResponse

from core.auth.middleware import AuthMiddleware
from core.database import db_manager
from core.datasource_manager import datasource_manager
from core.i18n import LocaleMiddleware
from core.logger import get_logger
from core.settings import settings
from public.api.ai_model_api import router as ai_model_api_router
from public.api.auth_api import api_router as device_auth_api_router
from public.api.auth_api import router as auth_api_router
from public.api.data_query_api import router as data_query_api_router
from public.api.datasource_api import router as datasource_api_router
from public.api.health_api import register_health_routes

# 导入 FastAPI 路由
from public.api.tool_api import router as tool_api_router
from public.api.tool_discovery_api import router as tool_discovery_api_router
from public.api.variable_api import router as variable_api_router
from public.api.web_admin import router as admin_router
from public.api.workspace_api import router as workspace_api_router
from public.init_script import router as init_script_router
from public.skill_download import router as skill_download_router
from public.web import router as web_router
from service.worker import workers

logger = get_logger(__name__)


if __name__ in {"__main__", "__mp_main__"}:
    try:
        if (
            "storage_secret" not in settings.model_fields_set
            or len(settings.storage_secret.encode()) < 32
        ):
            raise RuntimeError(
                "请在 .env 中配置至少 32 字节的随机 STORAGE_SECRET，详见 README.md"
            )
        env_config = settings.get_env_config_selection()
        logger.info(
            "加载环境配置: "
            f"ENV_TYPE={env_config.env_type}, "
            f"source={env_config.source}, "
            f"env_files={','.join(env_config.env_files)}"
        )

        # 初始化数据库表
        if db_manager:
            logger.info("创建数据库表")
            db_manager.create_tables()
            from service.operations_service import migrate_legacy_groups

            migrate_legacy_groups()
            from service.workspace_service import migrate_legacy_workspaces

            migrate_legacy_workspaces()
            from service.tool_storage import (
                restore_all_current_tools,
            )

            restore_result = restore_all_current_tools()
            if restore_result.get("success"):
                logger.info(
                    f"工具运行缓存恢复完成: {restore_result.get('restored', 0)} 个"
                )
            else:
                logger.warning(f"工具运行缓存恢复存在异常: {restore_result}")

        # 创建FastAPI应用
        project_path = settings.get_project_path()
        from core.dsh_pool import DshPool

        dsh_service = DshPool(settings) if settings.dsh_enabled else None
        search_service = (
            DshPool(settings, search_only=True) if settings.dsh_enabled else None
        )

        @asynccontextmanager
        async def lifespan(app):
            if dsh_service:
                await dsh_service.start()
                await search_service.start()
            try:
                yield
            finally:
                await workers.close()
                if dsh_service:
                    await dsh_service.stop()
                    await search_service.stop()

        fapp = FastAPI(
            lifespan=lifespan,
            title="小工具管理平台",
            description="Web 工具管理平台",
            version="1.0.0",
            docs_url=settings.path_for("/docs"),
            redoc_url=settings.path_for("/redoc"),
            openapi_url=settings.path_for("/openapi.json"),
        )

        fapp.add_middleware(AuthMiddleware)
        fapp.add_middleware(
            SessionMiddleware,
            secret_key=settings.storage_secret,
            session_cookie=settings.auth_flow_cookie_name,
            max_age=600,
            https_only=settings.auth_require_https_cookie,
            same_site="lax",
        )

        fapp.add_middleware(LocaleMiddleware)

        # 注册 FastAPI 路由
        register_health_routes(fapp, project_path)
        fapp.include_router(auth_api_router, prefix=project_path)
        fapp.include_router(device_auth_api_router, prefix=project_path)
        fapp.include_router(tool_api_router, prefix=project_path)
        fapp.include_router(tool_discovery_api_router, prefix=project_path)
        fapp.include_router(datasource_api_router, prefix=project_path)
        fapp.include_router(data_query_api_router, prefix=project_path)
        fapp.include_router(variable_api_router, prefix=project_path)
        fapp.include_router(ai_model_api_router, prefix=project_path)
        fapp.include_router(workspace_api_router, prefix=project_path)
        fapp.include_router(init_script_router, prefix=project_path)
        fapp.include_router(skill_download_router, prefix=project_path)

        if dsh_service:

            @fapp.get(settings.path_for("/ai"), include_in_schema=False)
            async def ai_directory():
                return RedirectResponse(
                    settings.get_ai_workbench_url(), status_code=307
                )

            fapp.mount(settings.path_for("/ai"), dsh_service)

            @fapp.get(settings.path_for("/tool-search"), include_in_schema=False)
            async def search_directory():
                return RedirectResponse(
                    settings.public_url.rstrip("/")
                    + settings.path_for("/tool-search")
                    + "/",
                    status_code=307,
                )

            fapp.mount(settings.path_for("/tool-search"), search_service)

        fapp.include_router(web_router, prefix=project_path)
        fapp.include_router(admin_router, prefix=project_path)

        logger.info("应用设置完成")

        # 获取配置
        host = settings.host
        port = settings.port

        logger.info(f"启动应用服务器 http://{host}:{port}{settings.path_for()}")

        # 使用uvicorn启动FastAPI应用
        uvicorn.run(
            fapp,
            host=host,
            port=port,
            log_config=None,  # 禁用uvicorn默认日志配置，使用我们的日志配置
            timeout_graceful_shutdown=10,
            access_log=False,  # 禁用默认访问日志，使用我们的中间件
        )

    except Exception as e:
        logger.error(f"启动应用失败: {e!s}")
        raise
    finally:
        # 清理资源
        if db_manager:
            db_manager.close()
        if datasource_manager:
            datasource_manager.close_all()
        logger.info("应用已关闭")
