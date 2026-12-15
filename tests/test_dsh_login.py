"""Real NiceTool JWT verification at the attached-service boundary (no business DB)."""

import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import test_dsh_service as proxy_tests

from core.auth.service import auth_service
from core.settings import settings


class LoginTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        await proxy_tests.ProxyTests.asyncSetUp(self)
        del self.service._identity
        self.service._ensure_cookie = AsyncMock()
        self.user = SimpleNamespace(
            id=1, role="user", is_active=True, must_change_password=False
        )
        self.patches = [
            patch.object(settings, "auth_enabled", True),
            patch.object(settings, "auth_jwt_secret", "local-test-only-" * 5),
            patch.object(
                auth_service,
                "get_user",
                side_effect=lambda uid: self.user if uid == 1 else None,
            ),
        ]
        for item in self.patches:
            item.start()
        self.token = auth_service.issue_web_token(self.user)

    async def asyncTearDown(self):
        for item in reversed(self.patches):
            item.stop()
        await proxy_tests.ProxyTests.asyncTearDown(self)

    async def request(self, headers=()):
        return await proxy_tests.ProxyTests.request(
            self, "/portal/ai/api/ping", headers
        )

    def headers(self):
        return [(b"cookie", f"{settings.auth_cookie_name}={self.token}".encode())]

    async def test_valid_login_cannot_switch_an_existing_user_instance(self):
        self.service.tenant_id = 2
        result = await self.request(self.headers())
        self.assertEqual(result[0]["status"], 403)
        self.assertFalse(self.seen)

    async def test_no_login_and_old_dsh_cookie_cannot_bypass(self):
        result = await self.request(
            [(b"cookie", ("dsh-auth-" + "a" * 43 + "=old").encode())]
        )
        self.assertEqual(result[0]["status"], 401)
        self.assertFalse(self.seen)
        self.service._ensure_cookie.assert_not_awaited()

    async def test_auth_disabled_does_not_open_private_workbench(self):
        with patch.object(settings, "auth_enabled", False):
            self.assertEqual((await self.request(self.headers()))[0]["status"], 503)
        self.assertFalse(self.seen)

    async def test_browser_launch_token_cannot_be_exchanged(self):
        output = []

        async def send(event):
            output.append(event)

        await self.service(
            {
                "type": "http",
                "method": "GET",
                "path": "/portal/ai/",
                "headers": self.headers(),
                "query_string": b"token=legacy-token",
            },
            AsyncMock(),
            send,
        )
        self.assertEqual(output[0]["status"], 403)
        self.assertFalse(self.seen)

    async def test_personal_token_is_not_a_web_login(self):
        with patch.object(
            auth_service,
            "authenticate_bearer_token_context",
            return_value=(self.user, {"tool:read"}),
        ):
            result = await self.request(
                [(b"authorization", b"Bearer limited-personal-token")]
            )
        self.assertEqual(result[0]["status"], 401)
        self.assertFalse(self.seen)

    async def test_nicetool_login_admitted_without_browser_dsh_cookie(self):
        self.assertEqual((await self.request(self.headers()))[0]["status"], 303)
        self.assertEqual(self.seen[0][1]["Cookie"], "internal-cookie=private")
        self.assertNotIn(self.token, str(self.seen))

    async def test_disabled_password_change_and_expired_token_rejected(self):
        self.user.is_active = False
        self.assertEqual((await self.request(self.headers()))[0]["status"], 403)
        self.user.is_active = True
        self.user.must_change_password = True
        self.assertEqual((await self.request(self.headers()))[0]["status"], 403)
        self.user.must_change_password = False
        with patch.object(settings, "auth_jwt_expires_minutes", -1):
            self.token = auth_service.issue_web_token(self.user)
        self.assertEqual((await self.request(self.headers()))[0]["status"], 401)
        self.assertFalse(self.seen)

    async def test_websocket_requires_login_before_upstream(self):
        output = []

        async def send(event):
            output.append(event)

        await self.service(
            {
                "type": "websocket",
                "path": "/portal/ai/socket",
                "headers": [],
                "query_string": b"",
            },
            AsyncMock(),
            send,
        )
        self.assertEqual(output, [{"type": "websocket.close", "code": 4401}])
        self.assertFalse(self.seen)

    async def test_websocket_rechecks_idle_login(self):
        incoming = asyncio.Queue()
        await incoming.put({"type": "websocket.connect"})
        output = []

        async def send(event):
            output.append(event)
            if event["type"] == "websocket.accept":
                self.user.is_active = False

        await asyncio.wait_for(
            self.service(
                {
                    "type": "websocket",
                    "path": "/portal/ai/socket",
                    "headers": self.headers(),
                    "query_string": b"",
                    "subprotocols": [],
                },
                incoming.get,
                send,
            ),
            3,
        )
        self.assertTrue(any(event["type"] == "websocket.accept" for event in output))
        self.assertTrue(any(event["type"] == "websocket.close" for event in output))
