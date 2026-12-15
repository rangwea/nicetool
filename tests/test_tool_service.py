import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from service.tool_service import load_and_execute_project_tool


class ToolPathValidationTest(unittest.TestCase):
    def test_rejects_project_path_traversal(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            tools_dir = root / "tools"
            tools_dir.mkdir()
            (root / "escape.py").write_text("VALUE = 1\n", encoding="utf-8")

            with (
                patch("service.tool_service.settings.tools_dir", str(tools_dir)),
                self.assertRaisesRegex(ValueError, "项目名称不合法"),
            ):
                load_and_execute_project_tool("..", "escape")

    def test_rejects_invalid_tool_name_before_log_path_creation(self):
        with self.assertRaisesRegex(ValueError, "工具名称不合法"):
            load_and_execute_project_tool("demo", "../escape")

    def test_rejects_legacy_top_level_tool_without_main(self):
        with tempfile.TemporaryDirectory() as directory:
            tools_dir = Path(directory) / "tools"
            project_dir = tools_dir / "demo"
            project_dir.mkdir(parents=True)
            (project_dir / "legacy.py").write_text(
                "print('legacy')\n", encoding="utf-8"
            )

            with (
                patch("service.tool_service.settings.tools_dir", str(tools_dir)),
                patch("service.tool_service.get_tool_storage") as storage,
                self.assertRaisesRegex(Exception, r"必须定义顶层 main\(\)"),
            ):
                storage.return_value.load_current.return_value = "print('legacy')\n"
                load_and_execute_project_tool("demo", "legacy")

    def test_runs_database_version_instead_of_stale_local_source(self):
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory) / "demo"
            project.mkdir()
            (project / "tool.py").write_text("def main(): return 'old'\n")
            with (
                patch("service.tool_service.settings.tools_dir", directory),
                patch("service.tool_service.get_tool_storage") as storage,
            ):
                storage.return_value.load_current.return_value = (
                    "def main(): return 'current'\n"
                )
                main, _ = load_and_execute_project_tool("demo", "tool")
                self.assertEqual(main(), "current")

    def test_local_only_tool_cannot_bypass_publication(self):
        with patch("service.tool_service.get_tool_storage") as storage:
            storage.return_value.load_current.return_value = None
            with self.assertRaisesRegex(Exception, "未发布"):
                load_and_execute_project_tool("demo", "tool")

    def test_published_tool_runs_without_local_cache(self):
        with tempfile.TemporaryDirectory() as directory:
            with (
                patch("service.tool_service.settings.tools_dir", directory),
                patch("service.tool_service.get_tool_storage") as storage,
            ):
                storage.return_value.load_current.return_value = (
                    "def main(): return 7\n"
                )
                main, _ = load_and_execute_project_tool("demo", "missing")
                self.assertEqual(main(), 7)


if __name__ == "__main__":
    unittest.main()
