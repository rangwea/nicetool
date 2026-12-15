import asyncio
import unittest

from nicegui import core, ui
from nicegui.client import Client
from nicegui.page import page

from component.workspace_tool_panel import WorkspaceToolPanel


class WorkspaceNativeTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.client = Client(page("/native-test"), request=None)
        self.old_loop = core.loop
        core.loop = asyncio.get_running_loop()

    async def asyncTearDown(self):
        self.client.delete()
        core.loop = self.old_loop

    async def test_switch_keeps_values_close_cancels_only_owned_resources(self):
        with self.client, ui.column() as host:
            first = WorkspaceToolPanel()
            second = WorkspaceToolPanel()
            with first:
                field = ui.input(value="保留查询条件")
                timer = ui.timer(60, lambda: None)
                task = asyncio.create_task(asyncio.sleep(60))
            with second:
                other_task = asyncio.create_task(asyncio.sleep(60))
            first.set_visibility(False)
            second.set_visibility(True)
            first.set_visibility(True)
            self.assertEqual(field.value, "保留查询条件")
            self.assertFalse(task.done())
            first.delete()
            await asyncio.sleep(0)
            self.assertTrue(timer.is_deleted)
            self.assertTrue(timer._is_canceled)
            self.assertTrue(task.cancelled())
            self.assertFalse(other_task.done())
            second.delete()
            await asyncio.sleep(0)
            self.assertTrue(other_task.cancelled())
        host.delete()

    async def test_descendant_tasks_are_owned_and_disposed_with_panel(self):
        ready = asyncio.Event()
        descendants = []

        async def worker():
            descendants.append(asyncio.create_task(asyncio.sleep(60)))
            ready.set()
            await asyncio.sleep(60)

        with self.client, ui.column() as host:
            panel = WorkspaceToolPanel()
            with panel:
                task = asyncio.create_task(worker())
            await ready.wait()
            panel.delete()
            await asyncio.sleep(0)
            self.assertTrue(task.cancelled())
            self.assertTrue(descendants[0].cancelled())
        host.delete()
