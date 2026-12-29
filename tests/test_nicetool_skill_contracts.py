"""Regression checks for distributed skill scripts and query state behavior."""

import importlib.util
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

SKILL = Path(__file__).resolve().parents[1] / "plugins/nicetool/skills/nicetool"


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ValidationTest(unittest.TestCase):
    def test_validator_matches_server(self):
        from service import tool_runtime
        source = Path(tool_runtime.__file__).read_text()
        self.assertTrue((SKILL/"scripts/validate-tool.py").read_text().startswith(source))

    def test_both_tools_validate_in_isolated_python(self):
        for path in [SKILL/"references/web", SKILL.parents[3]/"examples/vue-orders"]:
            subprocess.run([sys.executable, "-I", str(SKILL/"scripts/validate-tool.py"), str(path)], check=True)


class InstalledCliTest(unittest.TestCase):
    def test_preview_validates_before_single_upload(self):
        cli = load_module("preview_cli", SKILL / "scripts/tool-cli.py")
        args = SimpleNamespace(project="demo", name="hello", file=None, stdin=True)
        content = cli.pack(SKILL / "references/web")
        with patch.object(cli, "upload_preview") as upload:
            with patch.object(sys, "stdin", io.StringIO("{}")), self.assertRaises(cli.ApiError):
                cli.cmd_preview(args)
            upload.assert_not_called()
            with patch.object(sys, "stdin", io.StringIO(content)):
                cli.cmd_preview(args)
            upload.assert_called_once_with(args, content)


    def test_create_from_arbitrary_installation_and_working_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            for location in ("plugin cache/nicetool", "home/.agents/skills/nicetool"):
                installed = base / location
                shutil.copytree(
                    SKILL / "scripts",
                    installed / "scripts",
                    ignore=shutil.ignore_patterns("__pycache__"),
                )
                workspace = base / ("workspace-" + str(len(location)))
                workspace.mkdir()
                source = SKILL/"references/web"
                result = subprocess.run(
                    [
                        sys.executable,
                        str(installed / "scripts/tool-cli.py"),
                        "--json",
                        "create",
                        "demo",
                        "example",
                        "--file",
                        str(source),
                    ],
                    cwd=workspace,
                    check=False,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertTrue(json.loads(result.stdout)["success"])
                self.assertEqual(
                    (workspace / "tools/demo/example/server.py").read_text(),
                    (source/"server.py").read_text(),
                )
                self.assertFalse((installed / "tools").exists())


class PreviewLogSnapshotTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.clients = [
            load_module("log_cli_" + str(index), SKILL / "scripts" / filename)
            for index, filename in enumerate(("tool-cli.py", "tool-cli-py2.py"))
        ]

    def invoke(self, client, status=200, content="", **overrides):
        values = {
            "server": "https://example.invalid/app",
            "target": "demo",
            "name": "orders",
            "lines": 3,
            "max_chars": 20,
            "grep": None,
            "follow": False,
            "json": True,
        }
        values.update(overrides)
        output = io.StringIO()
        with (
            patch.object(
                client, "make_raw_request", return_value=(status, content)
            ) as raw,
            patch.object(client, "make_request", return_value={"tools": []}) as request,
            redirect_stdout(output),
        ):
            try:
                client.cmd_prelog(SimpleNamespace(**values))
                exit_code = 0
            except SystemExit as exc:
                exit_code = exc.code
        return json.loads(output.getvalue()), exit_code, raw, request

    def test_fixed_snapshot_is_bounded_and_retains_latest_error(self):
        for client in self.clients:
            with self.subTest(client=client.__name__):
                payload, code, raw, request = self.invoke(
                    client, content="old\n" + "a" * 100 + "\nlatest error\n"
                )
                self.assertEqual(code, 0)
                self.assertTrue(payload["truncated"])
                self.assertLessEqual(len(payload["content"]), 20)
                self.assertTrue(payload["content"].endswith("latest error\n"))
                raw.assert_called_once_with(
                    "https://example.invalid/app/api/tools/preview/log/fixed/demo/orders?lines=3"
                )
                request.assert_not_called()

    def test_token_empty_log_and_literal_filter(self):
        for client in self.clients:
            payload, code, raw, _ = self.invoke(client, name=None, target="token")
            self.assertEqual(code, 0)
            self.assertEqual(payload["content"], "")
            self.assertFalse(payload["truncated"])
            raw.assert_called_once_with(
                "https://example.invalid/app/api/tools/preview/log/token?lines=3"
            )
            payload, _, _, _ = self.invoke(
                client, content="old\nERROR bad\ninfo\n", grep="error"
            )
            self.assertEqual(payload["content"], "ERROR bad\n")

    def test_failures_are_structured_without_raw_error_body(self):
        for client in self.clients:
            for status in (0, 401, 403, 404, 500):
                with self.subTest(client=client.__name__, status=status):
                    payload, code, raw, _ = self.invoke(
                        client, status=status, content="private connection details"
                    )
                    self.assertEqual(code, 1)
                    self.assertFalse(payload["success"])
                    self.assertEqual(payload["status"], status)
                    self.assertNotIn("private", json.dumps(payload))
                    raw.assert_called_once()

    def test_invalid_or_follow_requests_do_not_contact_server(self):
        for client in self.clients:
            for options in (
                {"follow": True},
                {"lines": 0},
                {"lines": 10001},
                {"max_chars": 0},
                {"target": None},
            ):
                payload, code, raw, request = self.invoke(client, **options)
                self.assertEqual(code, 1)
                self.assertEqual(payload["code"], "invalid_arguments")
                raw.assert_not_called()
                request.assert_not_called()

    def test_preview_listing_is_json(self):
        for client in self.clients:
            payload, code, raw, request = self.invoke(client, target=None, name=None)
            self.assertEqual(code, 0)
            self.assertEqual(payload, {"success": True, "tools": []})
            request.assert_called_once_with(
                "https://example.invalid/app/api/tools/preview/list"
            )
            raw.assert_not_called()
