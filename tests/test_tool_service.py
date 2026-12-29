import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from web_fixture import bundle

from public import web


class Gateway(unittest.TestCase):
    def setUp(self):
        app = FastAPI()
        app.include_router(web.router)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.base = "/api/web/run/tool/demo/orders"
        for name in ("require_user", "can_access_project", "get_tool_storage"):
            mock = patch.object(web, name)
            setattr(self, name, mock.start())
            self.addCleanup(mock.stop)
        self.storage = self.get_tool_storage.return_value
        self.storage.load_current.return_value = bundle()

    def test_database_only_and_revision_guard(self):
        result = self.client.get(self.base).json()
        self.assertEqual(result["html"], "<html></html>")
        self.storage.load_current.assert_called_once_with("demo", "orders")
        self.storage.load_current.return_value = bundle(html="<html>new</html>")
        self.assertEqual(
            self.client.get(
                self.base + "/" + result["revision"] + "/api/orders"
            ).status_code,
            409,
        )
        self.storage.load_current.return_value = None
        self.assertEqual(self.client.get(self.base).status_code, 404)

    def test_checks_before_load(self):
        self.can_access_project.return_value = False
        self.assertEqual(self.client.get(self.base).status_code, 403)
        self.assertEqual(self.client.get(self.base + ".bad").status_code, 404)
        self.storage.load_current.assert_not_called()

    def test_unauthenticated(self):
        from fastapi import HTTPException

        self.require_user.side_effect = HTTPException(401)
        self.assertEqual(self.client.get(self.base).status_code, 401)
