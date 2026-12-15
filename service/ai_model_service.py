"""Admin-only configuration and a server-owned OpenAI-compatible transport."""

import asyncio
import base64
import hashlib
import json
from datetime import datetime
from urllib.parse import urlsplit

import aiohttp
from cryptography.fernet import Fernet, InvalidToken

from core.database import db_manager
from core.settings import settings
from models.ai_model import AiModelConfig, AiModelUpdate


class ModelConfigError(ValueError):
    pass


def require_admin(user):
    if (
        not user
        or not user.is_active
        or user.must_change_password
        or user.role != "admin"
    ):
        raise PermissionError("需要管理员权限")


def cipher():
    secret = settings.storage_secret
    if not secret or len(secret.encode()) < 32:
        raise ModelConfigError("模型密钥加密需要至少 32 字节的 STORAGE_SECRET")
    return Fernet(
        base64.urlsafe_b64encode(
            hashlib.sha256(("nicetool-ai-model-v1:" + secret).encode()).digest()
        )
    )


def read_config():
    with db_manager.session_scope() as session:
        config = session.get(AiModelConfig, 1)
        if config:
            session.expunge(config)
            return config
        return AiModelConfig()


def summary(config):
    return {
        "provider": config.provider,
        "base_url": config.base_url,
        "model": config.model,
        "enabled": config.enabled,
        "key_configured": bool(config.encrypted_key),
    }


def get_config(user):
    require_admin(user)
    return summary(read_config())


def validate(body, *, require_model=True):
    url = urlsplit(body.base_url)
    if (
        body.provider not in {"deepseek", "openai-compatible"}
        or url.scheme != "https"
        or not url.hostname
        or url.username
        or url.password
        or url.query
        or url.fragment
        or any(c.isspace() for c in body.base_url)
    ):
        raise ModelConfigError(
            "请选择支持的供应商，并填写不含凭据和查询参数的 HTTPS API 地址"
        )
    if (
        (require_model and not body.model.strip())
        or len(body.model) > 200
        or any(ord(c) < 32 for c in body.model)
    ):
        raise ModelConfigError("模型名称无效")
    if body.api_key and any(
        ord(c) < 33 or ord(c) > 126 for c in body.api_key.get_secret_value()
    ):
        raise ModelConfigError("API Key 不能包含空格、换行或非 ASCII 字符")


def save_config(user, body: AiModelUpdate):
    require_admin(user)
    validate(body)
    with db_manager.session_scope() as session:
        config = session.get(AiModelConfig, 1)
        if config is None:
            config = AiModelConfig()
        config.provider, config.base_url, config.model = (
            body.provider,
            body.base_url.rstrip("/"),
            body.model.strip(),
        )
        key = body.api_key.get_secret_value() if body.api_key else ""
        if key:
            config.encrypted_key = cipher().encrypt(key.encode()).decode()
        if body.enabled and not config.encrypted_key:
            raise ModelConfigError("请先配置 API Key")
        config.enabled, config.updated_at = body.enabled, datetime.now()
        session.add(config)
        return summary(config)


def connection(config):
    if not config.enabled or not config.encrypted_key:
        raise ModelConfigError("管理员尚未启用共享 AI 模型")
    try:
        key = cipher().decrypt(config.encrypted_key.encode()).decode()
    except InvalidToken:
        raise ModelConfigError("模型密钥无法解密，请管理员重新配置") from None
    return config.base_url + "/chat/completions", key


def check_response(response):
    if response.status != 200:
        status = response.status
        response.close()
        reasons = {
            400: "请求参数或模型名称不被支持",
            401: "API Key 无效或已过期",
            403: "当前 Key 没有模型访问权限，或来源 IP 被限制",
            404: "接口路径或模型名称不存在",
            429: "请求限流或额度不足",
        }
        reason = reasons.get(
            status,
            "模型服务暂时不可用"
            if status >= 500
            else "模型服务拒绝请求，请检查接口配置",
        )
        raise ModelConfigError(f"模型服务返回 HTTP {status}：{reason}")


async def open_completion(config, payload):
    url, key = connection(config)
    payload = {**payload, "model": config.model}
    client = aiohttp.ClientSession(
        timeout=aiohttp.ClientTimeout(total=None, sock_connect=15, sock_read=180),
        trust_env=False,
    )
    try:
        response = await client.post(
            url,
            json=payload,
            headers={"Authorization": "Bearer " + key},
            allow_redirects=False,
        )
        if response.status == 400 and any(
            isinstance(message, dict)
            and isinstance(message.get("content"), list)
            and any(
                isinstance(part, dict) and part.get("type") == "image_url"
                for part in message["content"]
            )
            for message in payload.get("messages", [])
        ):
            response.close()
            raise ModelConfigError(
                "模型拒绝了图片请求（HTTP 400），请确认共享模型支持图片及所用图片格式"
            )
        check_response(response)
        return client, response, key
    except BaseException:
        await client.close()
        raise


def draft_config(user, body, *, require_model=True):
    """Resolve a temporary configuration without saving or moving a saved key."""
    require_admin(user)
    validate(body, require_model=require_model)
    if body.api_key and body.api_key.get_secret_value():
        encrypted = cipher().encrypt(body.api_key.get_secret_value().encode()).decode()
    else:
        saved = read_config()
        if (saved.base_url.rstrip("/"), saved.provider) != (
            body.base_url.rstrip("/"),
            body.provider,
        ):
            raise ModelConfigError("修改供应商或 API 地址后，请重新输入对应的 API Key")
        if not saved.encrypted_key:
            raise ModelConfigError("请先输入 API Key")
        encrypted = saved.encrypted_key
    return AiModelConfig(
        provider=body.provider,
        base_url=body.base_url.rstrip("/"),
        model=body.model.strip(),
        encrypted_key=encrypted,
        enabled=True,
    )


async def available_models(user, body):
    config = await asyncio.to_thread(draft_config, user, body, require_model=False)
    completion_url, key = connection(config)
    try:
        async with (
            aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=30), trust_env=False
            ) as client,
            client.get(
                completion_url.removesuffix("/chat/completions") + "/models",
                headers={"Authorization": "Bearer " + key},
                allow_redirects=False,
            ) as response,
        ):
            if response.status in {404, 405, 501}:
                raise ModelConfigError(
                    "该服务不支持获取模型列表，请手动填写模型 ID 后测试"
                )
            check_response(response)
            raw = bytearray()
            async for chunk in response.content.iter_chunked(8192):
                raw.extend(chunk)
                if len(raw) > 2 * 1024 * 1024:
                    raise ModelConfigError("模型列表响应过大")
            data = json.loads(raw)
            if not isinstance(data, dict) or not isinstance(data.get("data"), list):
                raise ModelConfigError("模型列表格式无效，请手动填写模型 ID")
            ids = sorted(
                {
                    row["id"]
                    for row in data["data"]
                    if isinstance(row, dict)
                    and isinstance(row.get("id"), str)
                    and row["id"].strip()
                    and len(row["id"]) <= 200
                    and key not in row["id"]
                    and not any(ord(c) < 32 for c in row["id"])
                }
            )
            return {
                "models": ids,
                "message": "已获取模型列表，仍需测试实际调用"
                if ids
                else "未返回可用模型，可手动填写模型 ID",
            }
    except ModelConfigError:
        raise
    except (aiohttp.ClientError, TimeoutError, ValueError) as exc:
        raise probe_error(exc) from None


async def test_connection(user, body=None):
    require_admin(user)
    config = (
        await asyncio.to_thread(draft_config, user, body)
        if body is not None
        else await asyncio.to_thread(read_config)
    )
    client = None
    try:
        client, response, _ = await open_completion(
            config,
            {
                "messages": [{"role": "user", "content": "Reply OK"}],
                "max_tokens": 8,
                "stream": False,
            },
        )
        async with response:
            body = await response.json()
            if not isinstance(body, dict) or not body.get("choices"):
                raise ModelConfigError("模型返回格式无效")
        return {"ok": True, "message": "模型连接成功"}
    except ModelConfigError:
        raise
    except (aiohttp.ClientError, TimeoutError, ValueError) as exc:
        raise probe_error(exc) from None
    finally:
        if client:
            await client.close()


def probe_error(exc):
    if isinstance(exc, aiohttp.ClientConnectorCertificateError):
        return ModelConfigError("模型服务 TLS 证书校验失败，请检查容器证书配置")
    if isinstance(exc, aiohttp.ClientConnectorError):
        return ModelConfigError("无法连接模型服务，请检查容器 DNS、出站网络和接口端口")
    if isinstance(exc, TimeoutError):
        return ModelConfigError("模型服务连接或响应超时")
    if isinstance(exc, (aiohttp.ContentTypeError, ValueError)):
        return ModelConfigError("模型服务未返回有效 JSON，请检查 API 基础地址")
    return ModelConfigError("模型服务连接中断或协议错误")
