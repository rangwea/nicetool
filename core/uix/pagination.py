"""Server-side queries for NiceTool. Each instance belongs to one tool mount."""

import logging
from collections.abc import Awaitable, Callable
from copy import deepcopy

from nicegui import ui

from core.i18n import tr

from .design import empty_state, loading_state, styled_table

logger = logging.getLogger(__name__)


class PagedTable:
    def __init__(
        self,
        *,
        columns: list[dict],
        row_key: str,
        loader: Callable[[int, int, dict], Awaitable[tuple[list[dict], int]]],
        page_size: int = 10,
        controls=(),
    ):
        if page_size <= 0:
            raise ValueError("page_size must be positive")
        self.loader = loader
        self.controls = tuple(controls)
        self.filters = {}
        self.busy = False
        self.page_size = page_size
        self.loading = loading_state()
        self.empty = empty_state(tr("没有符合当前条件的数据"))
        self.error = ui.label(tr("查询失败，请稍后重试")).classes(
            "w-full text-center text-negative py-4"
        )
        self.table = styled_table(
            columns=columns,
            rows=[],
            row_key=row_key,
            pagination={"page": 1, "rowsPerPage": page_size, "rowsNumber": 0},
            on_page_request=self._request,
        ).classes("w-full")
        # Quasar can emit the initial zero total after the first query finishes.
        self._pagination = dict(self.table.pagination)
        self.table.on_pagination_change(self._restore_page)
        self._show(None)

    def _restore_page(self, event):
        if any(event.value.get(k) != v for k, v in self._pagination.items()):
            self.table.pagination = dict(self._pagination)
            self.table.update()

    def _show(self, active):
        for element in (self.loading, self.empty, self.error, self.table):
            element.visible = element is active

    async def search(self, filters: dict):
        if self.busy or self.table.is_deleted:
            return
        self.filters = deepcopy(filters)
        await self._load(1, self.page_size)

    async def _request(self, pagination):
        size = int(pagination["rowsPerPage"])
        if size not in {5, 10, 20, 50, self.page_size}:
            return
        page = 1 if size != self.page_size else max(1, int(pagination["page"]))
        await self._load(page, size)

    async def _load(self, page, size):
        if self.busy or self.table.is_deleted:
            return
        self.busy = True
        enabled = [control for control in self.controls if control.enabled]
        try:
            for control in enabled:
                control.disable()
            self._show(self.loading)
            for attempt in range(2):
                rows, total = await self.loader(page, size, deepcopy(self.filters))
                if self.table.is_deleted:
                    return
                if total < 0 or len(rows) > size:
                    raise ValueError("Invalid page result")
                last = max(1, (total + size - 1) // size)
                if not total:
                    page = 1
                    rows = []
                    break
                if page <= last:
                    break
                if attempt:
                    raise ValueError("Result set changed during pagination")
                page = last
            self.page_size = size
            self._pagination = {
                "page": page,
                "rowsPerPage": size,
                "rowsNumber": total,
            }
            self.table.pagination = dict(self._pagination)
            self.table.rows = rows
            self.table.update()
            self._show(self.table if rows else self.empty)
        except Exception:
            logger.exception("分页查询失败")
            if not self.table.is_deleted:
                self._show(self.error)
        finally:
            self.busy = False
            for control in enabled:
                if not control.is_deleted:
                    control.enable()


paged_table = PagedTable
