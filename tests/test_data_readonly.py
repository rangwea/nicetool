"""Read-only API contracts and real parameterized queries against disposable SQLite."""

from contextlib import contextmanager
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import MagicMock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import create_engine, text
from sqlalchemy.pool import StaticPool

from core.auth.actor import Actor
from models.data_query import DataQuery
from public.api import data_query_api as api
from service import data_query_service as service


class QuerySafetyTest(TestCase):
    def test_closed_vocabulary_rejects_mutations_and_mongo_code(self):
        for payload in (
            {"resource": "orders", "sql": "DELETE FROM orders"},
            {"resource": "orders", "operation": "delete"},
            {"resource": "orders", "pipeline": [{"$out": "orders"}]},
            {
                "resource": "orders",
                "filters": [{"field": "id", "value": {"$where": "evil()"}}],
            },
            {"resource": "orders", "limit": 501},
            {"resource": "orders", "offset": 10001},
        ):
            with self.subTest(payload=payload), self.assertRaises(ValidationError):
                DataQuery.model_validate(payload)
        for resource in (
            "orders; DROP TABLE orders",
            "other.orders",
            "orders`",
            "$cmd",
        ):
            with self.subTest(resource=resource), self.assertRaises(service.QueryError):
                service.validate_query(DataQuery(resource=resource))
        for value in ([], list(range(101))):
            with self.assertRaises(service.QueryError):
                service.validate_query(
                    DataQuery(
                        resource="orders",
                        filters=[{"field": "id", "op": "in", "value": value}],
                    )
                )

    def test_mysql_values_are_bound_and_count_is_not_page_length(self):
        engine = create_engine("sqlite://")
        with engine.begin() as conn:
            conn.execute(text("CREATE TABLE orders (id INTEGER, status TEXT)"))
            conn.execute(text("INSERT INTO orders VALUES (1, 'open'), (2, 'closed')"))

        @contextmanager
        def connection(_):
            with engine.connect() as conn:
                yield conn

        with patch.object(service, "readonly_connection", connection):
            rows = service.mysql_query(
                None,
                DataQuery(
                    resource="orders",
                    fields=["id"],
                    filters=[{"field": "status", "value": "open' OR 1=1 --"}],
                ),
            )
            self.assertEqual(rows, [])
            rows = service.mysql_query(
                None,
                DataQuery(
                    resource="orders", fields=["id"], order_by="id", limit=1, offset=1
                ),
            )
            self.assertEqual(rows, [{"id": 2}])
            rows = service.mysql_query(
                None, DataQuery(resource="orders", operation="count", limit=1)
            )
            self.assertEqual(rows, [{"count": 2}])
            with self.assertRaises(service.QueryError):
                service.mysql_query(
                    None, DataQuery(resource="orders", fields=["secret"])
                )
        engine.dispose()

    def test_mysql_transaction_is_readonly_and_always_rolled_back(self):
        source = MagicMock()
        connection = (
            source.get_client.return_value.connect.return_value.__enter__.return_value
        )
        with self.assertRaises(RuntimeError), service.readonly_connection(source):
            raise RuntimeError("query failed")
        self.assertEqual(
            str(connection.execute.call_args.args[0]), "START TRANSACTION READ ONLY"
        )
        connection.rollback.assert_called_once()
        connection.commit.assert_not_called()

    def test_mongo_only_uses_find_and_count_with_deadline(self):
        source = MagicMock()
        collection = source.get_database.return_value.__getitem__.return_value
        cursor = collection.find.return_value.skip.return_value.limit.return_value.max_time_ms.return_value
        cursor.__iter__.return_value = iter([{"id": 3}])
        result = service.mongo_query(
            source,
            DataQuery(
                resource="orders",
                fields=["id"],
                filters=[{"field": "id", "op": "gte", "value": 3}],
            ),
        )
        self.assertEqual(result, [{"id": 3}])
        collection.find.assert_called_once_with(
            {"$and": [{"id": {"$gte": 3}}]}, {"id": 1}
        )
        collection.count_documents.return_value = 7
        self.assertEqual(
            service.mongo_query(
                source, DataQuery(resource="orders", operation="count")
            ),
            [{"count": 7}],
        )
        collection.count_documents.assert_called_once_with({}, maxTimeMS=5000)
        collection.aggregate.assert_not_called()

    def test_result_size_cap(self):
        with self.assertRaises(service.QueryError):
            service.bounded_rows([{"blob": "x" * (service.MAX_RESPONSE_BYTES + 1)}])


class ReadonlyAPITest(TestCase):
    def setUp(self):
        app = FastAPI()
        app.include_router(api.router)
        self.client = TestClient(app)

    def test_anonymous_and_non_admin_are_denied(self):
        with (
            patch("core.auth.dependencies.current_user", return_value=None),
            patch.object(service, "sources") as operation,
        ):
            self.assertEqual(
                self.client.get("/api/data-readonly/sources").status_code, 401
            )
            operation.assert_not_called()
        with patch(
            "core.auth.dependencies.current_user",
            return_value=SimpleNamespace(role="user"),
        ):
            self.assertEqual(
                self.client.get("/api/data-readonly/sources").status_code, 403
            )

    def test_read_scoped_admin_pat_is_denied(self):
        with (
            patch.object(api, "require_admin"),
            patch.object(
                api,
                "actor_from_request",
                return_value=Actor("token", "1", "admin", {"tool:read"}),
            ),
        ):
            self.assertEqual(
                self.client.get("/api/data-readonly/sources").status_code, 403
            )

    def test_discovery_schema_and_query_full_http_flow(self):
        engine = create_engine(
            "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
        )
        self.addCleanup(engine.dispose)
        with engine.begin() as connection:
            connection.execute(text("CREATE TABLE orders (id INTEGER, status TEXT)"))
            connection.execute(
                text("INSERT INTO orders VALUES (1, 'open'), (2, 'closed')")
            )
        source = SimpleNamespace(config=SimpleNamespace(type="mysql"))

        @contextmanager
        def connection(_):
            with engine.connect() as conn:
                yield conn

        with (
            patch.object(api, "require_admin"),
            patch.object(
                api,
                "actor_from_request",
                return_value=Actor("token", "1", "admin", {"tool:admin"}),
            ),
            patch.object(service, "wrapper", return_value=source),
            patch.object(service, "readonly_connection", connection),
        ):
            resources = self.client.get("/api/data-readonly/demo/resources")
            self.assertEqual(resources.json(), {"resources": ["orders"]})
            schema = self.client.get("/api/data-readonly/demo/schema/orders")
            self.assertEqual(
                [f["name"] for f in schema.json()["fields"]], ["id", "status"]
            )
            result = self.client.post(
                "/api/data-readonly/demo/query",
                json={
                    "resource": "orders",
                    "fields": ["id"],
                    "filters": [{"field": "status", "value": "open"}],
                },
            )
            self.assertEqual(result.status_code, 200)
            self.assertEqual(result.json()["rows"], [{"id": 1}])
            self.assertFalse(result.json()["possibly_more"])
            mutation = self.client.post(
                "/api/data-readonly/demo/query",
                json={"resource": "orders", "operation": "delete"},
            )
            self.assertEqual(mutation.status_code, 422)

    def test_admin_web_session_wildcard_is_supported(self):
        with (
            patch.object(api, "require_admin"),
            patch.object(
                api,
                "actor_from_request",
                return_value=Actor("token", "1", "admin", {"*"}),
            ),
            patch.object(service, "sources", return_value=[]),
        ):
            self.assertEqual(
                self.client.get("/api/data-readonly/sources").status_code, 200
            )

    def test_authorized_read_and_driver_error_redaction(self):
        actor = Actor("token", "1", "admin", {"tool:admin"})
        with (
            patch.object(api, "require_admin"),
            patch.object(api, "actor_from_request", return_value=actor),
        ):
            with patch.object(service, "query", return_value={"rows": [{"count": 2}]}):
                response = self.client.post(
                    "/api/data-readonly/orders/query",
                    json={"resource": "orders", "operation": "count"},
                )
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()["rows"], [{"count": 2}])
            with patch.object(
                service, "sources", side_effect=RuntimeError("password=DO_NOT_EXPOSE")
            ):
                response = self.client.get("/api/data-readonly/sources")
                self.assertEqual(response.status_code, 503)
                self.assertNotIn("DO_NOT_EXPOSE", response.text)
