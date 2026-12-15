"""No endpoint returns the model key or encrypted value."""

from fastapi import APIRouter, HTTPException, Request

from core.auth.dependencies import require_admin
from models.ai_model import AiModelProbe, AiModelUpdate
from service import ai_model_service as service

router = APIRouter(prefix="/api/admin/ai-model", tags=["ai-model"])


@router.get("")
def get_model(request: Request):
    return service.get_config(require_admin(request))


@router.put("")
def save_model(body: AiModelUpdate, request: Request):
    try:
        return service.save_config(require_admin(request), body)
    except service.ModelConfigError as exc:
        raise HTTPException(400, str(exc)) from None


@router.post("/test")
async def test_model(request: Request, body: AiModelUpdate | None = None):
    try:
        return await service.test_connection(require_admin(request), body)
    except service.ModelConfigError as exc:
        raise HTTPException(400, str(exc)) from None


@router.post("/models")
async def list_models(body: AiModelProbe, request: Request):
    try:
        return await service.available_models(require_admin(request), body)
    except service.ModelConfigError as exc:
        raise HTTPException(400, str(exc)) from None
