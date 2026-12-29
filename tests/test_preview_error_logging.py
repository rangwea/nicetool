import json
import unittest
from unittest.mock import MagicMock, patch

from service import preview_service


class PreviewErrorLoggingTest(unittest.TestCase):
    def test_syntax_error_during_upload_is_written_to_preview_log(self):
        preview_logger = MagicMock()

        with patch.object(
            preview_service, "get_preview_logger", return_value=preview_logger
        ):
            result = preview_service.save_preview(
                preview_key="fixed.demo.broken",
                content=json.dumps({"index.html":"<html>", "server.py":"def broken(:"}),
                preview_type="fixed",
                url="/client/tool/demo/broken",
                username="demo",
                tool_name="broken",
            )

        self.assertFalse(result["success"])
        self.assertEqual(result["code"], "invalid_syntax")
        preview_logger.error.assert_called_once_with(
            "预览代码校验失败: Python 语法错误: 第 1 行 - invalid syntax"
        )


if __name__ == "__main__":
    unittest.main()
