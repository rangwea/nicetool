"""Stale idle connections recover before checkout; outages never become bad passwords."""

import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from core.database import DatabaseManager
from public.api import auth_api


class StaleConnectionTest(TestCase):
    def test_closed_idle_connection_is_replaced_before_next_query(self):
        with tempfile.TemporaryDirectory() as directory:
            config = {
                "url": "sqlite:///" + str(Path(directory) / "db.sqlite"),
                "pool_size": 1,
                "max_overflow": 0,
                "pool_timeout": 1,
                "pool_recycle": 3600,
            }
            with patch(
                "core.database.settings",
                SimpleNamespace(get_mysql_config=lambda: config, debug=False),
            ):
                manager = DatabaseManager()
            try:
                with manager.engine.begin() as connection:
                    connection.execute(text("CREATE TABLE example (value INTEGER)"))
                    connection.execute(text("INSERT INTO example VALUES (7)"))
                with manager.engine.connect() as connection:
                    idle_connection = connection.connection.driver_connection
                # Simulate a MySQL idle timeout while the connection sits in the pool.
                idle_connection.close()
                with manager.session_scope() as session:
                    self.assertEqual(
                        session.exec(text("SELECT value FROM example")).scalar_one(), 7
                    )
            finally:
                manager.close()


class LoginOutageTest(TestCase):
    def setUp(self):
        app = FastAPI()
        app.include_router(auth_api.router)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.failure = OperationalError(
            "SELECT", {}, RuntimeError("private-driver-details")
        )

    def test_get_login_returns_retry_page_and_recovers_after_database_returns(self):
        with patch.object(
            auth_api.auth_service, "has_local_password_users", side_effect=self.failure
        ):
            response = self.client.get("/auth/login?return_to=/tool-search/")
        self.assertEqual(response.status_code, 503)
        self.assertIn("重试登录", response.text)
        self.assertIn("return_to=%2Ftool-search%2F", response.text)
        self.assertNotIn("private-driver-details", response.text)
        self.assertEqual(response.headers["retry-after"], "5")
        with patch.object(
            auth_api.auth_service, "has_local_password_users", return_value=True
        ):
            response = self.client.get("/auth/login")
        self.assertEqual(response.status_code, 200)
        self.assertIn("登录 NiceTool", response.text)

    def test_post_outage_is_not_retried_or_counted_as_wrong_password(self):
        with (
            patch.object(
                auth_api.auth_service, "login_rate_limited", return_value=False
            ),
            patch.object(
                auth_api.auth_service, "authenticate_local", side_effect=self.failure
            ) as authenticate,
            patch.object(auth_api.auth_service, "record_login_failure") as record,
        ):
            response = self.client.post(
                "/auth/login",
                data={
                    "login": "tester",
                    "password": "private-password",
                    "return_to": "/tool-search/",
                },
            )
        self.assertEqual(response.status_code, 503)
        authenticate.assert_called_once()
        record.assert_not_called()
        self.assertNotIn("private-password", response.text)
        self.assertNotIn("set-cookie", response.headers)

    def test_wrong_password_remains_unauthorized(self):
        with (
            patch.object(
                auth_api.auth_service, "login_rate_limited", return_value=False
            ),
            patch.object(
                auth_api.auth_service, "authenticate_local", return_value=None
            ),
            patch.object(
                auth_api.auth_service, "has_local_password_users", return_value=True
            ),
            patch.object(auth_api.auth_service, "record_login_failure") as record,
        ):
            response = self.client.post(
                "/auth/login", data={"login": "tester", "password": "wrong-password"}
            )
        self.assertEqual(response.status_code, 401)
        record.assert_called_once()
