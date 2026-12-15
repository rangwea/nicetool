import importlib.util
import os
import sys
import tempfile
from io import BytesIO
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from urllib.error import HTTPError
from zipfile import ZipFile

from fastapi import HTTPException

from public.skill_download import download_readonly_skill

BASE = Path(__file__).resolve().parents[1] / "plugins/nicetool/skills"


def load_client(skill):
    spec = importlib.util.spec_from_file_location(
        "production_client_test", BASE / skill / "scripts/production_client.py"
    )
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {}):
        # Each downloadable skill bundles its own configuration module.
        # Do not reuse the writable CLI module loaded by another test.
        sys.modules.pop("nicetool_config", None)
        sys.path.insert(0, str(BASE / skill / "scripts"))
        try:
            spec.loader.exec_module(module)
        finally:
            sys.path.pop(0)
    return module


class ReadonlySkillsTest(TestCase):
    def test_bundles_are_self_contained_without_writable_original_cli(self):
        for name in ("nicetool-search", "nicetool-analysis"):
            response = download_readonly_skill(name)
            with ZipFile(BytesIO(response.body)) as archive:
                names = set(archive.namelist())
                for relative in (
                    "SKILL.md",
                    "agents/openai.yaml",
                    "scripts/client.py",
                    "scripts/production_client.py",
                ):
                    self.assertIn(f"{name}/{relative}", names)
                self.assertFalse(
                    any("tool-cli" in file or "__pycache__" in file for file in names)
                )
        with self.assertRaises(HTTPException):
            download_readonly_skill("../../nicetool")

    def test_independent_addresses_override_environment_selection(self):
        for name, section in (
            ("nicetool-search", "nicetool_search"),
            ("nicetool-analysis", "nicetool_analysis"),
        ):
            client = load_client(name)
            with (
                tempfile.TemporaryDirectory() as directory,
                patch.dict(
                    os.environ,
                    {
                        "XDG_CONFIG_HOME": directory,
                        "NICETOOL_ENV": "test",
                        "SEARCH_KEY": "search-secret",
                        "ANALYSIS_KEY": "analysis-secret",
                    },
                    clear=True,
                ),
            ):
                with self.assertRaises(ValueError):
                    client.resolve_connection()
                config = Path(directory) / "nicetool/config.toml"
                config.parent.mkdir()
                config.write_text(
                    '[environments.prod]\nurl="https://ignored.example"\nproduction=true\n[nicetool_search]\nurl="https://search.example/app"\ntoken_env="SEARCH_KEY"\n[nicetool_analysis]\nurl="https://analysis.example/app"\ntoken_env="ANALYSIS_KEY"\n'
                )
                expected = (
                    ("https://search.example/app", "search-secret")
                    if section == "nicetool_search"
                    else ("https://analysis.example/app", "analysis-secret")
                )
                self.assertEqual(client.resolve_connection(), expected)
                with patch.object(client, "build_opener") as opener:
                    opener.return_value.open.return_value.__enter__.return_value.read.return_value = b"{}"
                    client.request("/api/ping")
                    request = opener.return_value.open.call_args.args[0]
                    self.assertEqual(request.full_url, expected[0] + "/api/ping")
                    self.assertEqual(
                        request.get_header("Authorization"), "Bearer " + expected[1]
                    )
                config.write_text(
                    f'[{section}]\nurl="https://user:secret@bad.example"\ntoken_env="SEARCH_KEY"\n'
                )
                with self.assertRaises(ValueError):
                    client.resolve_connection()

    def test_redirects_are_blocked_and_error_bodies_not_exposed(self):
        client = load_client("nicetool-search")
        self.assertIsNone(
            client.NoRedirect().redirect_request(
                None, None, 302, "", {}, "https://evil.example"
            )
        )
        with (
            patch.object(
                client,
                "resolve_connection",
                return_value=("https://configured.example/app", "SECRET"),
            ),
            patch.object(client, "build_opener") as opener,
        ):
            opener.return_value.open.side_effect = HTTPError(
                "https://configured.example/app",
                302,
                "redirect",
                {},
                BytesIO(b"SECRET"),
            )
            with self.assertRaises(ValueError) as error:
                client.request("/api/tool-discovery/search?q=test")
            self.assertNotIn("SECRET", str(error.exception))
            request = opener.return_value.open.call_args.args[0]
            self.assertTrue(
                request.full_url.startswith(
                    "https://configured.example/app" + "/api/tool-discovery/"
                )
            )
            self.assertEqual(request.get_method(), "GET")
