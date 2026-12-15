"""Per-instance, loopback-only read adapter; browser credentials stay in Python."""

import asyncio
import json
import secrets
import weakref

from aiohttp import ClientError, web
from sqlalchemy.exc import SQLAlchemyError
from starlette.requests import HTTPConnection

from core.auth.actor import TOOL_READ, actor_from_user
from core.settings import settings

_bridges = weakref.WeakSet()


def revoke_login(headers):
    """Invalidate captured login contexts on an explicit browser logout."""
    credential = login_key({"type": "http", "headers": headers})
    for bridge in list(_bridges):
        if credential and login_key(bridge.scope) == credential:
            bridge.revoked.add(credential)
            bridge.scope = {}


def login_key(scope):
    if not scope:
        return ""
    connection = HTTPConnection(scope)
    return connection.cookies.get(
        settings.auth_cookie_name, ""
    )


class SearchBridge:
    def __init__(self, service, scope):
        self.service = service
        self.scope = self.snapshot(scope)
        self.token = secrets.token_urlsafe(32)
        self.runner = None
        self.revoked = set()
        _bridges.add(self)

    def refresh(self, scope):
        if login_key(scope) in self.revoked:
            return
        self.scope = self.snapshot(scope)

    @staticmethod
    def snapshot(scope):
        return {**scope, "state": {}, "headers": list(scope["headers"])}

    async def start(self):
        app = web.Application(client_max_size=20 * 1024 * 1024)
        app.router.add_post("/v1/chat/completions", self.completion)
        app.router.add_get("/api/tool-discovery/search", self.search)
        app.router.add_get(
            "/api/tool-discovery/{project}/{name}/capability", self.capability
        )
        self.runner = web.AppRunner(app, access_log=None)
        await self.runner.setup()
        site = web.TCPSite(self.runner, "127.0.0.1", 0)
        await site.start()
        self.url = "http://127.0.0.1:" + str(site._server.sockets[0].getsockname()[1])

    async def stop(self):
        self.scope = {}
        if self.runner:
            await self.runner.cleanup()

    async def user(self, request):
        expected = "Bearer " + self.token
        if not secrets.compare_digest(
            request.headers.get("Authorization", ""), expected
        ):
            raise web.HTTPUnauthorized()
        if not self.scope:
            raise web.HTTPUnauthorized()
        scope = self.snapshot(self.scope)
        status, _ = await self.service._identity(scope)
        if status == 503:
            raise web.HTTPServiceUnavailable()
        if status != 200:
            raise web.HTTPUnauthorized() if status == 401 else web.HTTPForbidden()
        return scope["state"]["user"]

    async def call(self, request, operation, **kwargs):
        from service.tool_discovery_service import DiscoveryError

        user = await self.user(request)
        actor = actor_from_user(user, token_scopes={TOOL_READ})
        try:
            data = await asyncio.to_thread(operation, user, actor, **kwargs)
            return web.json_response(data, headers={"Cache-Control": "no-store"})
        except DiscoveryError as exc:
            return web.json_response({"detail": str(exc)}, status=exc.status_code)
        except SQLAlchemyError:
            raise web.HTTPServiceUnavailable() from None

    async def search(self, request):
        from service.tool_discovery_service import search_tools

        try:
            offset = int(request.query.get("offset", "0"))
            limit = int(request.query.get("limit", "20"))
            query = request.query.get("q", "")
            project = request.query.get("project")
            if (
                offset < 0
                or not 1 <= limit <= 50
                or len(query) > 1000
                or (project and len(project) > 100)
            ):
                raise ValueError
        except ValueError:
            raise web.HTTPBadRequest() from None
        return await self.call(
            request,
            search_tools,
            query=query,
            project=project,
            offset=offset,
            limit=limit,
        )

    async def capability(self, request):
        from service.tool_discovery_service import get_capability

        return await self.call(request, get_capability, **request.match_info)

    async def completion(self, request):
        """Only server-owned configuration can select an upstream or real key."""
        from service import ai_model_service as models

        await self.user(request)
        client = None
        response = None
        try:
            payload = await request.json()
            if not isinstance(payload, dict) or not isinstance(
                payload.get("messages"), list
            ):
                raise web.HTTPBadRequest()
            config = await asyncio.to_thread(models.read_config)
            client, upstream, key = await models.open_completion(config, payload)
            response = web.StreamResponse(
                headers={
                    "Content-Type": "text/event-stream"
                    if payload.get("stream")
                    else "application/json",
                    "Cache-Control": "no-store",
                }
            )
            await response.prepare(request)
            # Retain a key-sized suffix so even a split upstream echo is redacted.
            needles = {key.encode(), json.dumps(key)[1:-1].encode()}
            retained = max(map(len, needles)) - 1
            pending = b""
            async for chunk in upstream.content.iter_any():
                pending += chunk
                for needle in sorted(needles, key=len, reverse=True):
                    pending = pending.replace(needle, b"[REDACTED]")
                count = max(0, len(pending) - retained)
                if count:
                    await response.write(pending[:count])
                    pending = pending[count:]
            for needle in sorted(needles, key=len, reverse=True):
                pending = pending.replace(needle, b"[REDACTED]")
            await response.write(pending)
            await response.write_eof()
            return response
        except models.ModelConfigError as exc:
            return web.json_response({"error": {"message": str(exc)}}, status=503)
        except ValueError:
            return web.json_response(
                {"error": {"message": "共享模型未配置或暂时不可用，请联系管理员"}},
                status=503,
            )
        except (TimeoutError, ClientError):
            if response is not None and response.prepared:
                # Headers already went out: terminate this stream, never send a
                # second response or expose transport exception details.
                return response
            return web.json_response(
                {"error": {"message": "模型服务连接失败"}}, status=502
            )
        finally:
            if client:
                await client.close()
