"""Environment-local read-only datasource API, restricted to administrators."""

from fastapi import APIRouter, HTTPException, Request

from core.auth.actor import TOOL_ADMIN
from core.auth.dependencies import actor_from_request, require_admin
from core.logger import get_logger
from models.data_query import DataQuery
from service import data_query_service as service

router = APIRouter(prefix="/api/data-readonly", tags=["data-readonly"])
logger = get_logger(__name__)


def _call(request, operation, *args):
    require_admin(request)
    actor = actor_from_request(request)
    if not actor.has_scope(TOOL_ADMIN) and "*" not in actor.scopes:
        raise HTTPException(403, "数据查询需要 tool:admin 权限")
    try:
        return operation(*args)
    except service.QueryError as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:  # noqa: BLE001 - redact arbitrary driver errors at the API boundary
        # Driver exceptions may contain SQL, connection URLs, credentials or row values.
        logger.warning(f"只读数据查询失败，异常类型: {type(exc).__name__}")
        raise HTTPException(503, "数据查询失败，请检查数据源或缩小查询范围") from None


@router.get("/sources")
def sources(request: Request):
    return _call(request, service.sources)


@router.get("/{source}/resources")
def resources(request: Request, source: str):
    return _call(request, service.resources, source)


@router.get("/{source}/schema/{resource}")
def schema(request: Request, source: str, resource: str):
    return _call(request, service.schema, source, resource)


@router.post("/{source}/query")
def query(request: Request, source: str, body: DataQuery):
    return _call(request, service.query, source, body)
