"""日志弹框不在 show 期间新增监听，且每个弹框独立清理 PTY。"""

import asyncio
from unittest import TestCase
from unittest.mock import AsyncMock, MagicMock, patch

from public.admin.preview_log import PreviewLogController


class PreviewTerminalTests(TestCase):
    def build(self):
        self.handlers = {}
        self.dialog = MagicMock()
        self.dialog.props.return_value = self.dialog
        self.dialog.__enter__.return_value = self.dialog
        self.dialog.on.side_effect = lambda name, handler: self.handlers.update(
            {name: handler}
        )
        self.client = MagicMock()
        self.client.connected = AsyncMock()
        self.stack = []
        for target, value in (
            ("public.admin.preview_log.ui.dialog", MagicMock(return_value=self.dialog)),
            ("public.admin.preview_log.ui.card", MagicMock()),
            ("public.admin.preview_log.ui.row", MagicMock()),
            ("public.admin.preview_log.ui.icon", MagicMock()),
            ("public.admin.preview_log.ui.label", MagicMock()),
            ("public.admin.preview_log.ui.button", MagicMock()),
            ("public.admin.preview_log.ui.xterm", MagicMock()),
            ("public.admin.preview_log.ui.context", MagicMock(client=self.client)),
            ("public.admin.preview_log.os.path.exists", MagicMock(return_value=True)),
            ("public.admin.preview_log.core.loop", MagicMock()),
        ):
            item = patch(target, value)
            item.start()
            self.addCleanup(item.stop)
        PreviewLogController()._open_log_terminal({"token": "qa-preview"})

    def test_show_is_idempotent_and_does_not_change_listeners(self):
        self.build()
        initial_calls = self.dialog.on.call_count
        with (
            patch("public.admin.preview_log.pty.fork", return_value=(123, 45)) as fork,
            patch("public.admin.preview_log.os.close") as close,
            patch("public.admin.preview_log.os.kill") as kill,
            patch("public.admin.preview_log.os.waitpid"),
        ):
            asyncio.run(self.handlers["show"]())
            asyncio.run(self.handlers["show"]())
            fork.assert_called_once()
            self.assertEqual(self.dialog.on.call_count, initial_calls)
            self.handlers["hide"]()
            self.handlers["hide"]()
            close.assert_called_once_with(45)
            kill.assert_called_once()

    def test_close_before_show_does_not_start_a_process(self):
        self.build()
        self.handlers["hide"]()
        with patch("public.admin.preview_log.pty.fork") as fork:
            asyncio.run(self.handlers["show"]())
            fork.assert_not_called()
