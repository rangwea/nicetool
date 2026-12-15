"""Two real JWT identities, shared configuration and real local model transport."""

import json
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from aiohttp import web
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlmodel import Session
from test_dsh_search_bridge import BridgeTests

from core.auth.middleware import AuthMiddleware
from core.auth.service import auth_service
from core.dsh_model_runtime import configure
from core.settings import settings
from models.ai_model import AiModelConfig, AiModelProbe, AiModelUpdate
from public.api.ai_model_api import router
from service import ai_model_service as models


class SharedModelTests(BridgeTests):
    @contextmanager
    def session_scope(self):
        with Session(self.engine) as session:
            try:
                yield session
                session.commit()
            except BaseException:
                session.rollback()
                raise

    async def asyncSetUp(self):
        await super().asyncSetUp()
        AiModelConfig.__table__.create(self.engine)
        for p in (
            patch.object(models, "db_manager", self),
            patch.object(settings, "storage_secret", "local-shared-model-secret-" * 3),
        ):
            p.start()
            self.patches.append(p)
        self.admin = SimpleNamespace(
            id=3, role="admin", is_active=True, must_change_password=False
        )
        self.users[3] = self.admin
        self.key = "sk-unit-only-private-key-123456789"
        self.body = AiModelUpdate(
            base_url="https://api.example.test/v1",
            model="configured-model",
            api_key=self.key,
        )
        models.save_config(self.admin, self.body)
        self.calls = []
        self.upstream_status = 200

        async def upstream(request):
            self.calls.append(
                (request.headers.get("Authorization"), await request.json())
            )
            if self.upstream_status != 200:
                return web.json_response(
                    {"error": self.key}, status=self.upstream_status
                )
            payload = self.calls[-1][1]
            if payload.get("stream"):
                response = web.StreamResponse(
                    headers={"Content-Type": "text/event-stream"}
                )
                await response.prepare(request)
                await response.write(
                    ('data: {"choices":[{"delta":{"content":"' + self.key[:10]).encode()
                )
                await response.write(
                    (self.key[10:] + '"}}]}\n\ndata: [DONE]\n\n').encode()
                )
                await response.write_eof()
                return response
            return web.json_response({"choices": [{"message": {"content": "OK"}}]})

        async def catalog(request):
            self.assertEqual(request.headers.get("Authorization"), "Bearer " + self.key)
            if self.upstream_status != 200:
                return web.json_response(
                    {"error": self.key}, status=self.upstream_status
                )
            return web.json_response(
                {
                    "data": [
                        {"id": "hy-2"},
                        {"id": "hy"},
                        {"id": "hy"},
                        {"id": self.key},
                        {"id": "bad\nmodel"},
                    ],
                    "private": self.key,
                }
            )

        app = web.Application(client_max_size=20 * 1024 * 1024)
        app.router.add_get("/models", catalog)
        app.router.add_post("/chat/completions", upstream)
        self.runner = web.AppRunner(app, access_log=None)
        await self.runner.setup()
        site = web.TCPSite(self.runner, "127.0.0.1", 0)
        await site.start()
        port = site._server.sockets[0].getsockname()[1]
        original = models.connection

        def local_connection(config):
            _, key = original(config)
            return f"http://127.0.0.1:{port}/chat/completions", key

        p = patch.object(models, "connection", side_effect=local_connection)
        p.start()
        self.patches.append(p)

    async def asyncTearDown(self):
        await self.runner.cleanup()
        await super().asyncTearDown()

    def test_admin_permissions_encryption_and_no_key_readback(self):
        result = models.get_config(self.admin)
        self.assertTrue(result["key_configured"])
        self.assertNotIn(self.key, json.dumps(result))
        stored = models.read_config()
        self.assertNotIn(self.key, stored.encrypted_key)
        for uid in (1, 2):
            with self.assertRaises(PermissionError):
                models.get_config(self.users[uid])
            with self.assertRaises(PermissionError):
                models.save_config(self.users[uid], self.body)
        models.save_config(self.admin, self.body.model_copy(update={"api_key": None}))
        self.assertEqual(models.connection(models.read_config())[1], self.key)
        app = FastAPI()
        app.add_middleware(AuthMiddleware)
        app.include_router(router)
        with TestClient(app) as client:
            for uid in (1, 2, 3):
                cookie = {
                    settings.auth_cookie_name: auth_service.issue_web_token(
                        self.users[uid]
                    )
                }
                response = client.get("/api/admin/ai-model", cookies=cookie)
                self.assertEqual(response.status_code, 200 if uid == 3 else 403)
                self.assertNotIn(self.key, response.text)
                response = client.put(
                    "/api/admin/ai-model",
                    cookies=cookie,
                    json={
                        "provider": "deepseek",
                        "base_url": "https://api.example.test/v1",
                        "model": "new-model",
                        "enabled": True,
                    },
                )
                self.assertEqual(response.status_code, 200 if uid == 3 else 403)
                self.assertNotIn(self.key, response.text)
            self.assertEqual(client.get("/api/admin/ai-model").status_code, 401)

    async def test_two_users_use_live_shared_config_and_stream_never_echoes_key(self):
        for bridge in self.bridges:
            async with self.client.post(
                bridge.url + "/v1/chat/completions",
                headers={"Authorization": "Bearer " + bridge.token},
                json={
                    "model": "untrusted-model",
                    "messages": [{"role": "user", "content": "hello"}],
                    "stream": True,
                },
            ) as response:
                self.assertEqual(response.status, 200)
                output = await response.text()
                self.assertIn("[DONE]", output)
                self.assertIn("[REDACTED]", output)
                self.assertNotIn(self.key, output)
        self.assertEqual(
            [call[1]["model"] for call in self.calls], ["configured-model"] * 2
        )
        self.assertTrue(all(call[0] == "Bearer " + self.key for call in self.calls))
        models.save_config(
            self.admin,
            self.body.model_copy(update={"api_key": None, "model": "updated-model"}),
        )
        bridge = self.bridges[0]
        async with self.client.post(
            bridge.url + "/v1/chat/completions",
            headers={"Authorization": "Bearer " + bridge.token},
            json={"messages": [], "stream": False},
        ) as response:
            self.assertEqual(response.status, 200)
        self.assertEqual(self.calls[-1][1]["model"], "updated-model")
        self.users[1].is_active = False
        async with self.client.post(
            bridge.url + "/v1/chat/completions",
            headers={"Authorization": "Bearer " + bridge.token},
            json={"messages": []},
        ) as response:
            self.assertEqual(response.status, 403)
        for bridge in self.bridges:
            bridge.service.settings.dsh_template_home = self.temp.name + "/template"
            configure(bridge.service, {})
            content = (
                bridge.service.home / "profiles/web/cordis.patch.yml"
            ).read_text()
            self.assertNotIn(self.key, content)
            self.assertIn("nicetool-managed", content)
            self.assertIn("ui-settings-models", content)
        self.assertEqual((await models.test_connection(self.admin))["ok"], True)

    async def test_connection_failure_keeps_safe_specific_reason(self):
        for status in (400, 401, 403, 404, 429, 500):
            self.upstream_status = status
            with self.assertRaises(models.ModelConfigError) as error:
                await models.test_connection(self.admin)
            self.assertIn(f"HTTP {status}", str(error.exception))
            self.assertNotIn(self.key, str(error.exception))
        models.save_config(
            self.admin, self.body.model_copy(update={"api_key": None, "enabled": False})
        )
        with self.assertRaises(models.ModelConfigError) as error:
            await models.test_connection(self.admin)
        self.assertIn("尚未启用", str(error.exception))

    async def test_catalog_and_draft_test_do_not_save_or_expose_key(self):
        before = models.read_config().model_dump()
        draft = AiModelProbe(base_url=self.body.base_url, api_key=self.key)
        result = await models.available_models(self.admin, draft)
        self.assertEqual(result["models"], ["hy", "hy-2"])
        self.assertNotIn(self.key, json.dumps(result))
        draft.model = "manual-unlisted"
        draft.enabled = False
        self.assertTrue((await models.test_connection(self.admin, draft))["ok"])
        self.assertEqual(self.calls[-1][1]["model"], "manual-unlisted")
        self.assertEqual(models.read_config().model_dump(), before)
        draft.api_key = None
        self.assertEqual(
            (await models.available_models(self.admin, draft))["models"], ["hy", "hy-2"]
        )
        draft.base_url = "https://other.example/v1"
        with self.assertRaisesRegex(models.ModelConfigError, "重新输入"):
            await models.available_models(self.admin, draft)
        for status in (404, 405, 501):
            self.upstream_status = status
            with self.assertRaisesRegex(models.ModelConfigError, "手动填写"):
                await models.available_models(self.admin, self.body)

    async def test_draft_admin_api_permissions_and_no_implicit_save(self):
        before = models.read_config().model_dump()
        app = FastAPI()
        app.add_middleware(AuthMiddleware)
        app.include_router(router)
        catalog = {"models": ["hy"], "message": "OK"}
        with (
            patch.object(
                models, "available_models", new=AsyncMock(return_value=catalog)
            ) as listing,
            patch.object(
                models, "test_connection", new=AsyncMock(return_value={"ok": True})
            ) as testing,
        ):
            with TestClient(app) as client:
                for uid in (1, 2, 3):
                    cookie = {
                        settings.auth_cookie_name: auth_service.issue_web_token(
                            self.users[uid]
                        )
                    }
                    for endpoint in ("models", "test"):
                        response = client.post(
                            "/api/admin/ai-model/" + endpoint,
                            cookies=cookie,
                            json={
                                "base_url": self.body.base_url,
                                "model": "manual-model",
                                "api_key": self.key,
                                "enabled": False,
                            },
                        )
                        self.assertEqual(response.status_code, 200 if uid == 3 else 403)
                        self.assertNotIn(self.key, response.text)
                self.assertEqual(
                    client.post(
                        "/api/admin/ai-model/models",
                        json={"base_url": self.body.base_url},
                    ).status_code,
                    401,
                )
            self.assertEqual(listing.await_count, 1)
            self.assertEqual(testing.await_count, 1)
        self.assertEqual(models.read_config().model_dump(), before)
        for uid in (1, 2):
            with self.assertRaises(PermissionError):
                await models.available_models(self.users[uid], self.body)
            with self.assertRaises(PermissionError):
                await models.test_connection(self.users[uid], self.body)

    async def test_image_request_passes_bridge_and_reports_unsupported_model_safely(
        self,
    ):
        messages = [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "x" * (1024 * 1024 + 1)},
                    {
                        "type": "image_url",
                        "image_url": {"url": "data:image/png;base64,fixture"},
                    },
                ],
            }
        ]
        bridge = self.bridges[0]
        async with self.client.post(
            bridge.url + "/v1/chat/completions",
            headers={"Authorization": "Bearer " + bridge.token},
            json={"messages": messages, "stream": False},
        ) as response:
            self.assertEqual(response.status, 200)
        self.assertEqual(self.calls[-1][1]["messages"], messages)
        self.upstream_status = 400
        async with self.client.post(
            bridge.url + "/v1/chat/completions",
            headers={"Authorization": "Bearer " + bridge.token},
            json={"messages": messages, "stream": False},
        ) as response:
            self.assertEqual(response.status, 503)
            text = json.dumps(await response.json(), ensure_ascii=False)
            self.assertIn("HTTP 400", text)
            self.assertIn("图片", text)
            self.assertNotIn(self.key, text)
