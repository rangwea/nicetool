"""Infrastructure probes keep working when the application uses a subpath."""

import importlib.util
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.auth.middleware import AuthMiddleware
from core.auth.service import auth_service
from core.settings import settings

# Loading this leaf module avoids initializing UI pages and business datasources.
spec = importlib.util.spec_from_file_location(
    "health_probe_routes", Path(__file__).parents[1] / "public/api/health_api.py"
)
health_api = importlib.util.module_from_spec(spec)
spec.loader.exec_module(health_api)


class HealthProbeTests(unittest.TestCase):
    def test_root_and_mounted_probes_are_anonymous_and_do_not_redirect(self):
        for project_path in ("", "/portal"):
            with self.subTest(project_path=project_path):
                app = FastAPI()
                with patch.object(app, "include_router", wraps=app.include_router) as include:
                    health_api.register_health_routes(app, project_path)
                # FastAPI 0.165 stores lazy included routers, not flattened routes.
                self.assertEqual(
                    sum(call.kwargs.get("prefix", "") == "" for call in include.call_args_list),
                    1,
                )
                app.add_middleware(AuthMiddleware)
                with (
                    patch.object(settings, "project_path", project_path),
                    patch.object(settings, "auth_public_paths", "/health"),
                    patch.object(auth_service, "is_enabled", return_value=True),
                    patch.object(
                        AuthMiddleware,
                        "_authenticate",
                        side_effect=AssertionError("A probe must not require login"),
                    ),
                    TestClient(app) as client,
                ):
                    for path in {"/health", project_path + "/health"}:
                        response = client.get(path, follow_redirects=False)
                        self.assertEqual(response.status_code, 200)
                        self.assertEqual(response.text, "OK")
                        self.assertNotIn("location", response.headers)
                        self.assertNotIn("set-cookie", response.headers)
