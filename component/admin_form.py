"""Presentation-only styling for admin form dialogs."""

from nicegui import ui

from core.i18n import tr


def style_admin_form(dialog):
    card = next(iter(dialog.default_slot.children))
    card.classes("admin-form-dialog")
    dialog.classes("admin-form-overlay")

    def count_fields(element):
        return int(
            isinstance(element, (ui.input, ui.select, ui.number, ui.textarea))
        ) + sum(count_fields(child) for child in element.default_slot.children)

    simple = count_fields(card) <= 4
    if simple:
        card.classes("admin-form-single")

    def visit(element):
        children = list(element.default_slot.children)
        fields = [
            child
            for child in children
            if isinstance(child, (ui.input, ui.select, ui.number))
            and not isinstance(child, ui.textarea)
        ]
        if len(fields) >= 2 and not simple:
            element.classes("admin-form-grid")
            for field in fields:
                if field._props.get("label") not in {
                    tr("数据库名称"),
                    tr("API 地址"),
                    tr("服务地址"),
                    "URL",
                }:
                    field.classes("admin-form-half")
        if children and all(isinstance(child, ui.button) for child in children):
            element.classes("admin-form-actions")
            for button in children:
                if button.text == tr("取消"):
                    button.props("outline flat=false color=grey-7")
        if isinstance(
            element, (ui.input, ui.select, ui.number, ui.textarea)
        ) and element._props.get("label"):
            element.classes("admin-form-field")
            if isinstance(element, ui.textarea):
                element.props("rows=2")
        for child in children:
            visit(child)

    visit(card)
    first = card.default_slot.children[0]
    title = (
        first
        if isinstance(first, ui.label)
        else next(
            (
                child
                for child in first.default_slot.children
                if isinstance(child, ui.label)
            ),
            None,
        )
    )
    with (
        card,
        ui.row().classes(
            "admin-form-header w-full items-center justify-between"
        ) as header,
    ):
        if title is not None:
            title.classes("admin-form-title")
            title.move(header)
        ui.button(icon="close", on_click=dialog.close).props(
            tr("flat round dense aria-label=关闭")
        ).classes("admin-form-close")
    header.move(card, target_index=0)
    if title is not None and first is not title and not first.default_slot.children:
        first.delete()
