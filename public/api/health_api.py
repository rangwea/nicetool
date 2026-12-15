"""健康检查 API。"""

from fastapi import APIRouter, FastAPI
from fastapi.responses import PlainTextResponse

router = APIRouter(prefix="/health", tags=["health"])


@router.get("", response_class=PlainTextResponse)
async def health():
    """健康检查。"""
    return "OK"


def register_health_routes(app: FastAPI, project_path: str) -> None:
    """Keep the infrastructure probe URL stable when the UI mount changes."""
    if project_path:
        app.include_router(router, include_in_schema=False)
    app.include_router(router, prefix=project_path)
