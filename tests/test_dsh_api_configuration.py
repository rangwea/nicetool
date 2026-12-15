import tempfile
import tomllib
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase

from core.dsh_service import DshService


class DshApiConfigurationTest(TestCase):
    def config(self, root, **values):
        return SimpleNamespace(
            public_url="http://localhost:8000",
            path_for=lambda path: "/app" + path,
            dsh_port=3088,
            dsh_home=root,
            **values,
        )

    def test_web_defaults_to_current_service_and_writes_independent_skill_sections(
        self,
    ):
        with tempfile.TemporaryDirectory() as directory:
            service = DshService(
                self.config(
                    directory,
                    nicetool_search_token="search-secret",
                    nicetool_analysis_token="analysis-secret",
                )
            )
            service.tenant_id = 3
            env = {"NICETOOL_PROD_URL": "https://ignored.example"}
            service._configure_api(env)
            self.assertEqual(env["NICETOOL_SEARCH_URL"], "http://localhost:8000/app")
            self.assertEqual(env["NICETOOL_ANALYSIS_URL"], "http://localhost:8000/app")
            config = Path(env["NICETOOL_CONFIG"])
            parsed = tomllib.loads(config.read_text())
            self.assertEqual(
                parsed["nicetool_search"]["url"], "http://localhost:8000/app"
            )
            self.assertEqual(
                parsed["nicetool_analysis"]["token_env"], "NICETOOL_ANALYSIS_TOKEN"
            )
            self.assertNotIn("secret", config.read_text())
            self.assertEqual(config.stat().st_mode & 0o777, 0o600)

    def test_two_target_services_can_be_configured_independently(self):
        with tempfile.TemporaryDirectory() as directory:
            service = DshService(
                self.config(
                    directory,
                    nicetool_search_url="https://search.test/app",
                    nicetool_analysis_url="https://data.test/app",
                    nicetool_search_token="s",
                    nicetool_analysis_token="a",
                )
            )
            env = {}
            service._configure_api(env)
            self.assertEqual(env["NICETOOL_SEARCH_URL"], "https://search.test/app")
            self.assertEqual(env["NICETOOL_ANALYSIS_URL"], "https://data.test/app")
            self.assertEqual(env["NICETOOL_SEARCH_TOKEN"], "s")
            self.assertEqual(env["NICETOOL_ANALYSIS_TOKEN"], "a")
