"""One NiceTool web login authenticates the search surface and same-origin tool page."""

from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.testclient import TestClient

from core.auth.dependencies import current_user
from core.auth.middleware import AuthMiddleware
from core.auth.service import auth_service
from core.dsh_service import DshService
from core.settings import settings
from public.api.auth_api import _set_web_cookie
from service.access_control_service import can_access_project


class ToolViewerLoginTests(TestCase):
    def setUp(self):
        self.user = SimpleNamespace(
            id=17, role="user", is_active=True, must_change_password=False
        )
        self.allowed = {"demo"}
        patches = [
            patch.object(settings, "auth_enabled", True),
            patch.object(settings, "project_path", "/portal"),
            patch.object(settings, "public_url", "https://nicetool.example.com"),
            patch.object(settings, "auth_jwt_secret", "isolated-cookie-test-" * 4),
            patch.object(
                auth_service,
                "get_user",
                side_effect=lambda uid: self.user if uid == self.user.id else None,
            ),
            patch(
                "service.access_control_service.allowed_projects",
                side_effect=lambda _: self.allowed,
            ),
        ]
        for item in patches:
            item.start()
            self.addCleanup(item.stop)
        gate = DshService(settings, path="/tool-search")
        app = FastAPI()
        app.add_middleware(AuthMiddleware)

        @app.get("/fixture-login")
        def login():
            response = JSONResponse({"ok": True})
            _set_web_cookie(response, self.user)
            return response

        @app.get("/portal/tool-search/")
        async def search(request: Request):
            status, detail = await gate._identity(request.scope)
            if status != 200:
                raise HTTPException(status, detail)
            return HTMLResponse(
                '<iframe src="/portal/user/tools/demo/order_query"></iframe>'
            )

        @app.get("/portal/user/tools/{project}/{name}")
        def tool(request: Request, project: str, name: str):
            user = current_user(request)
            if not can_access_project(user, project):
                raise HTTPException(403, "没有该项目的访问权限")
            return {"user_id": user.id, "project": project, "tool": name}

        self.client = TestClient(
            app, base_url="https://nicetool.example.com", follow_redirects=False
        )
        self.addCleanup(self.client.close)

    def test_one_existing_httponly_cookie_opens_search_and_tool_without_bearer_or_relogin(
        self,
    ):
        login = self.client.get("/fixture-login")
        self.assertIn("HttpOnly", login.headers["set-cookie"])
        self.assertIn("Path=/portal", login.headers["set-cookie"])
        cookie = self.client.cookies.get(settings.auth_cookie_name)
        search = self.client.get("/portal/tool-search/")
        self.assertEqual(search.status_code, 200)
        self.assertIn('<iframe src="/portal/user/tools/', search.text)
        tool = self.client.get(
            "/portal/user/tools/demo/order_query"
        )
        self.assertEqual(tool.status_code, 200)
        self.assertEqual(tool.json()["user_id"], 17)
        self.assertNotIn("authorization", tool.request.headers)
        self.assertEqual(self.client.cookies.get(settings.auth_cookie_name), cookie)
        self.assertNotIn("set-cookie", tool.headers)

    def test_no_login_is_still_denied(self):
        self.assertEqual(
            self.client.get(
                "/portal/tool-search/", headers={"accept": "application/json"}
            ).status_code,
            401,
        )
        self.assertEqual(
            self.client.get(
                "/portal/user/tools/demo/order_query",
                headers={"accept": "application/json"},
            ).status_code,
            401,
        )

    def test_login_reuse_does_not_grant_another_project(self):
        self.client.get("/fixture-login")
        response = self.client.get("/portal/user/tools/other-project/tool")
        self.assertEqual(response.status_code, 403)

    def test_disabled_account_cannot_open_tool(self):
        self.client.get("/fixture-login")
        self.user.is_active = False
        self.assertEqual(
            self.client.get("/portal/tool-search/").status_code, 403
        )
        self.assertEqual(
            self.client.get(
                "/portal/user/tools/demo/order_query",
                headers={"accept": "application/json"},
            ).status_code,
            403,
        )
