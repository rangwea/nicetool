import json
import unittest
from unittest.mock import patch

from core.settings import WorkerGrant, settings
from models.datasource import DataSource
from service.worker_resources import resolve


class WorkerResources(unittest.TestCase):
    def test_preview_and_other_projects_do_not_inherit_grants(self):
        with patch.object(
            settings,
            "worker_resources",
            {"demo/orders": WorkerGrant(variables=["REGION"])},
        ):
            with patch(
                "service.variable_service.get_variable_value", return_value="east"
            ) as lookup:
                self.assertEqual(json.loads(resolve("preview:" + "0" * 64)), {})
                self.assertEqual(json.loads(resolve("team/orders")), {})
                lookup.assert_not_called()
                self.assertEqual(
                    json.loads(resolve("demo/orders"))["variables"], {"REGION": "east"}
                )
                lookup.assert_called_once_with("REGION")

    def test_only_exact_enabled_sources_reach_worker(self):
        grant = WorkerGrant(datasources=["sales"])
        with patch.object(settings, "worker_resources", {"demo/orders": grant}):
            with patch("service.datasource_service.get_datasource_by_name") as lookup:
                for name, enabled in [
                    ("sales", False),
                    ("Sales", True),
                    ("sales", True),
                ]:
                    lookup.return_value = DataSource(
                        name=name,
                        is_active=enabled,
                        type="mysql",
                        host="fixture.invalid",
                        port=3306,
                        username="readonly",
                        password="fixture",
                        database="sales",
                    )
                    result = json.loads(resolve("demo/orders"))["datasources"]
                    self.assertEqual("sales" in result, enabled and name == "sales")
