from web_fixture import bundle
import tempfile
import unittest
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import patch

import aiohttp
from sqlalchemy.dialects.mysql import LONGTEXT
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, create_engine

from core.auth.service import auth_service
from core.dsh_search_bridge import SearchBridge, revoke_login
from core.dsh_service import DshService
from core.settings import settings
from models.tool import Tool, ToolVersion
from models.tool_discovery import ToolCapability
from service import tool_discovery_service as discovery


@compiles(LONGTEXT, "sqlite")
def compile_longtext(*args, **kwargs):
    return "TEXT"


class BridgeTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.engine = create_engine(
            "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
        )
        for model in (Tool, ToolVersion, ToolCapability):
            model.__table__.create(self.engine)
        with Session(self.engine) as session:
            for project in ("one", "two"):
                tool = Tool(project=project, filename="lookup.nt", current_version="v1")
                session.add(tool)
                session.flush()
                session.add(
                    ToolVersion(
                        tool_id=tool.id,
                        version="v1",
                        status="published",
                        content=bundle(),
                        content_sha256="a" * 64,
                    )
                )
            session.commit()
        self.users = {
            i: SimpleNamespace(
                id=i,
                role="user",
                username=str(i),
                is_active=True,
                must_change_password=False,
            )
            for i in (1, 2)
        }
        self.patches = [
            patch.object(settings, "auth_enabled", True),
            patch.object(settings, "auth_jwt_secret", "bridge-test-" * 5),
            patch.object(auth_service, "get_user", side_effect=self.users.get),
            patch.object(
                discovery,
                "allowed_projects",
                side_effect=lambda user: {"one" if user.id == 1 else "two"},
            ),
            patch.object(discovery, "db_manager", self),
        ]
        for p in self.patches:
            p.start()
        self.bridges = []
        self.client = aiohttp.ClientSession()
        for uid in (1, 2):
            cfg = SimpleNamespace(
                public_url="http://localhost:8000",
                path_for=lambda p: p,
                dsh_port=3088,
                dsh_home=self.temp.name,
            )
            service = DshService(cfg)
            service.tenant_id = uid
            token = auth_service.issue_web_token(self.users[uid])
            scope = {
                "type": "http",
                "headers": [
                    (b"cookie", f"{settings.auth_cookie_name}={token}".encode())
                ],
            }
            bridge = SearchBridge(service, scope)
            service.search_bridge = bridge
            await bridge.start()
            self.bridges.append(bridge)

    @contextmanager
    def session_scope(self):
        with Session(self.engine) as session:
            yield session

    async def asyncTearDown(self):
        await self.client.close()
        for bridge in self.bridges:
            await bridge.stop()
        for p in reversed(self.patches):
            p.stop()
        self.engine.dispose()
        self.temp.cleanup()

    async def get(self, index, path="/api/tool-discovery/search", token=None):
        bridge = self.bridges[index]
        return await self.client.get(
            bridge.url + path,
            headers={"Authorization": "Bearer " + (token or bridge.token)},
        )

    async def test_two_users_search_and_capability_respect_projects(self):
        for index, own, foreign in ((0, "one", "two"), (1, "two", "one")):
            async with await self.get(index) as response:
                self.assertEqual(response.status, 200)
                self.assertEqual(
                    [t["tool"] for t in (await response.json())["tools"]],
                    [own + "/lookup"],
                )
            async with await self.get(
                index, f"/api/tool-discovery/{foreign}/lookup/capability"
            ) as response:
                self.assertEqual(response.status, 404)
            async with await self.get(
                index, f"/api/tool-discovery/{own}/lookup/capability"
            ) as response:
                self.assertEqual(response.status, 200)
        async with await self.get(1, token=self.bridges[0].token) as response:
            self.assertEqual(response.status, 401)

    async def test_logout_disable_expiry_and_account_switch(self):
        first, second = self.bridges
        old = first.scope
        revoke_login(old["headers"])
        first.refresh(
            old
        )  # an existing WebSocket must not resurrect logged-out credentials
        async with await self.get(0) as response:
            self.assertEqual(response.status, 401)
        self.users[2].is_active = False
        async with await self.get(1) as response:
            self.assertEqual(response.status, 403)
        self.users[2].is_active = True
        with patch.object(settings, "auth_jwt_expires_minutes", -1):
            expired = auth_service.issue_web_token(self.users[2])
        second.scope = {
            "type": "http",
            "headers": [(b"cookie", f"{settings.auth_cookie_name}={expired}".encode())],
        }
        async with await self.get(1) as response:
            self.assertEqual(response.status, 401)
        second.scope = old
        async with await self.get(1) as response:
            self.assertEqual(response.status, 403)

    async def test_internal_configuration_needs_no_platform_token(self):
        bridge = self.bridges[0]
        env = {}
        bridge.service._configure_api(env)
        self.assertEqual(env["NICETOOL_SEARCH_URL"], bridge.url)
        self.assertEqual(env["NICETOOL_SEARCH_TOKEN"], bridge.token)
        self.assertEqual(env["NICETOOL_SEARCH_PUBLIC_URL"], "http://localhost:8000")
        config = (bridge.service.home / "home/.config/nicetool/config.toml").read_text()
        self.assertNotIn(bridge.token, config)
        self.assertNotIn("cookie", config.lower())

    async def test_read_only_surface_and_query_validation(self):
        bridge = self.bridges[0]
        async with self.client.post(
            bridge.url + "/api/tool-discovery/search",
            headers={"Authorization": "Bearer " + bridge.token},
        ) as response:
            self.assertEqual(response.status, 405)
        async with await self.get(
            0, "/api/tool-discovery/search?offset=-1"
        ) as response:
            self.assertEqual(response.status, 400)
