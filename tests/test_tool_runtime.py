import tempfile
import unittest
from pathlib import Path

from service.preview_service import save_preview
from service.tool_runtime import (
    ToolEntryPointError,
    compile_tool,
    load_tool_entrypoint,
    load_tool_source,
    validate_tool_entrypoint,
)


class ToolRuntimeTest(unittest.TestCase):
    def test_cache_isolates_modules_and_invalidates_source(self):
        code = "items=[]\ndef main(): return items"
        first, _ = load_tool_source("a", code, "a.py")
        first().append(1)
        hits = compile_tool.cache_info().hits
        second, _ = load_tool_source("a", code, "a.py")
        self.assertEqual(second(), [])
        self.assertEqual(compile_tool.cache_info().hits, hits + 1)
        third, _ = load_tool_source("a", code.replace("[]", "[2]"), "a.py")
        self.assertEqual(third(), [2])

    def test_validation_and_runtime_enforce_same_entrypoint_contract(self):
        for source in (
            "def main(x): pass",
            "def main(*, y): pass",
            "def main(): yield 1",
            "@wrap\ndef main(): pass",
            "def main(): pass\ndef main(): pass",
            "def main(): pass\nui.run()",
        ):
            with self.subTest(source=source), self.assertRaises(ToolEntryPointError):
                validate_tool_entrypoint(source)
            with self.subTest(runtime=source), self.assertRaises(ToolEntryPointError):
                load_tool_source("invalid", source, "invalid.py")
        validate_tool_entrypoint(
            "def main(x=1): pass\nif __name__ == '__main__': ui.run()"
        )

    def test_validates_sync_and_async_main(self):
        self.assertFalse(validate_tool_entrypoint("def main():\n    pass\n"))
        self.assertTrue(validate_tool_entrypoint("async def main():\n    pass\n"))

    def test_rejects_nested_or_missing_main(self):
        with self.assertRaises(ToolEntryPointError):
            validate_tool_entrypoint("if True:\n    def main():\n        pass\n")

    def test_loads_callable_main(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "tool.py"
            path.write_text("def main():\n    return 42\n", encoding="utf-8")

            main, is_async = load_tool_entrypoint("runtime_test_tool", str(path))

            self.assertFalse(is_async)
            self.assertEqual(main(), 42)

    def test_preview_rejects_content_without_main(self):
        result = save_preview(
            preview_key="missing-main-test",
            content="print('legacy')\n",
            preview_type="temporary",
            url="/client/tool/missing-main-test",
        )

        self.assertFalse(result["success"])
        self.assertEqual(result["code"], "missing_main")
        self.assertEqual(result["next_action"], "add_main")


if __name__ == "__main__":
    unittest.main()
