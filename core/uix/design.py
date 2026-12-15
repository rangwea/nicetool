"""Shared visual primitives for platform pages and generated NiceTool tools."""

from contextlib import contextmanager

from nicegui import ui

from component.admin_form import style_admin_form as style_form
from component.admin_table import admin_table as styled_table
from core.i18n import tr

__all__ = [
    "empty_state",
    "loading_state",
    "page_header",
    "style_form",
    "styled_table",
    "summary_bar",
    "tool_dialog",
]


def page_header(title: str, description: str = ""):
    with ui.column().classes("app-page-heading w-full gap-1"):
        ui.label(title).classes("app-page-title")
        if description:
            ui.label(description).classes("app-page-description")


def summary_bar(items):
    with ui.element("div").classes("app-summary admin-summary grid w-full grid-cols-3"):
        for label, value in items:
            with ui.column().classes("app-summary-item gap-0"):
                ui.label(str(label)).classes("app-summary-label")
                ui.label(str(value)).classes("app-summary-value")


def empty_state(title=None, description="", icon="inbox"):
    if title is None:
        title = tr("暂无数据")
    with ui.column().classes("app-empty-state w-full items-center gap-1.5") as panel:
        ui.icon(icon).classes("text-4xl text-gray-300")
        ui.label(title).classes("text-sm font-medium text-gray-700")
        if description:
            ui.label(description).classes("text-xs text-gray-500")
    return panel


def loading_state(message=None):
    if message is None:
        message = tr("正在加载，请稍候")
    with ui.row().classes("w-full justify-center items-center gap-2 py-6") as panel:
        ui.spinner("dots", size="sm", color="primary")
        ui.label(message).classes("text-sm app-text-muted")
    return panel


@contextmanager
def tool_dialog(title: str):
    """Build once inside main; callers populate the body and open on demand."""
    with ui.dialog() as dialog, ui.card().classes("w-full"):
        ui.label(title)
        yield dialog
    style_form(dialog)
