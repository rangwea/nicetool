"""Discovery endpoints expose descriptions, never source code or model calls."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from core.auth.dependencies import actor_from_request, current_user
from core.logger import get_logger
from models.tool_discovery import CapabilityPayload, ContributionPayload, ReviewPayload
from service import tool_discovery_service as discovery

router = APIRouter(prefix="/api/tool-discovery", tags=["tool-discovery"])
logger = get_logger(__name__)


def _call(operation, request, *args, **kwargs):
    try:
        return operation(
            current_user(request), actor_from_request(request), *args, **kwargs
        )
    except discovery.DiscoveryError as exc:
        raise HTTPException(exc.status_code, str(exc)) from exc
    except IntegrityError as exc:
        raise HTTPException(409, "记录发生并发更新，请重新读取后重试") from exc
    except SQLAlchemyError as exc:
        logger.exception("工具检索数据库操作失败")
        raise HTTPException(503, "工具检索数据库暂时不可用") from exc


@router.get("/search")
def search(
    request: Request,
    q: Annotated[str, Query(max_length=1000)] = "",
    project: Annotated[str | None, Query(max_length=100)] = None,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
):
    return _call(
        discovery.search_tools,
        request,
        query=q,
        project=project,
        offset=offset,
        limit=limit,
    )


@router.get("/{project}/{name}/capability")
def capability(request: Request, project: str, name: str):
    return _call(discovery.get_capability, request, project, name)


@router.put("/{project}/{name}/capability")
def update_capability(
    request: Request, project: str, name: str, body: CapabilityPayload
):
    return _call(discovery.save_capability, request, project, name, body)


@router.post("/{project}/{name}/feedback")
def retired_feedback(project: str, name: str):
    raise HTTPException(410, "个人案例已停用，请使用公共档案 contributions 接口")


@router.post("/{project}/{name}/contributions")
def contribute(request: Request, project: str, name: str, body: ContributionPayload):
    return _call(discovery.submit_contribution, request, project, name, body)


@router.get("/{project}/{name}/contributions")
def contributions(
    request: Request,
    project: str,
    name: str,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
):
    return _call(
        discovery.list_contributions, request, project, name, offset=offset, limit=limit
    )


@router.post("/{project}/{name}/contributions/{contribution_id}/review")
def review(
    request: Request, project: str, name: str, contribution_id: int, body: ReviewPayload
):
    return _call(
        discovery.review_contribution, request, project, name, contribution_id, body
    )


@router.get("/{project}/{name}/revisions")
def revisions(
    request: Request,
    project: str,
    name: str,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
):
    return _call(
        discovery.list_revisions, request, project, name, offset=offset, limit=limit
    )
