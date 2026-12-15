"""Native tool containers and their per-tab asyncio resource lifetime."""

import asyncio
import weakref

from nicegui.element import Element
from nicegui.slot import Slot

_panels = weakref.WeakValueDictionary()
_task_owners = weakref.WeakKeyDictionary()
_installed_loops = weakref.WeakSet()


def _current_panel():
    for slot in reversed(Slot.get_stack()):
        element = slot.parent
        while element is not None:
            panel = _panels.get(element)
            if panel is not None:
                return panel
            element = element.parent_slot.parent if element.parent_slot else None
    try:
        task = asyncio.current_task()
    except RuntimeError:
        return None
    return _task_owners.get(task) if task is not None else None


def _track_tool_tasks():
    """Preserve any existing factory; scope tasks by UI ancestry or parent task."""
    loop = asyncio.get_running_loop()
    if loop in _installed_loops:
        return
    previous = loop.get_task_factory()

    def factory(loop, coro, **kwargs):
        panel = _current_panel()
        task = (
            previous(loop, coro, **kwargs)
            if previous
            else asyncio.Task(coro, loop=loop, **kwargs)
        )
        if panel is not None:
            _task_owners[task] = panel
            panel.tasks.add(task)
            task.add_done_callback(panel.tasks.discard)
            if panel.is_deleted:
                task.cancel()
        return task

    loop.set_task_factory(factory)
    _installed_loops.add(loop)


class WorkspaceToolPanel(Element):
    """Deleting the subtree stops NiceGUI timers and owned background tasks."""

    def __init__(self):
        super().__init__("div")
        self.tasks = set()
        _panels[self] = self
        _track_tool_tasks()
        self.classes(
            "app-workspace corporate-page w-full h-full min-h-0 overflow-auto p-4"
        )

    def _handle_delete(self):
        for task in tuple(self.tasks):
            task.cancel()
        self.tasks.clear()
        _panels.pop(self, None)
        super()._handle_delete()
