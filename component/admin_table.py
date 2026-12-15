"""Shared admin table appearance, retaining each table's pagination settings."""

from nicegui import ui

from core.i18n import template


def admin_table(*, on_page_request=None, **kwargs):
    table = (
        ui.table(**kwargs)
        .classes("admin-unified-table")
        .props("flat dense separator=horizontal color=primary")
    )
    if kwargs.get("pagination") is None:
        return table
    configure_pagination(table, on_page_request)
    return table


def configure_pagination(table, on_page_request=None):
    pagination_state = {"page": 1, **table.pagination}

    def change_page(event):
        pagination_state["page"] = int(event.args)
        return apply_page()

    def change_page_size(event):
        pagination_state.update(page=1, rowsPerPage=int(event.args))
        return apply_page()

    def apply_page():
        if on_page_request:
            return on_page_request(dict(pagination_state))
        else:
            table.pagination = {**table.pagination, **pagination_state}
            table.update()

    if on_page_request:
        table.on("request", lambda event: on_page_request(event.args),
                 js_handler="({pagination}) => emit(pagination)")
    table.on("page-change", change_page)
    table.on("page-size-change", change_page_size)

    table.add_slot(
        "bottom",
        template(r"""
        <div class="ant-table-pagination row items-center justify-end full-width">
            <span class="ant-pagination-total">共 {{ props.pagination.rowsNumber ?? props.filteredSortedRows?.length ?? __TOTAL__ }} 条</span>
            <q-pagination
                :model-value="props.pagination.page"
                @update:model-value="$parent.$emit('page-change', $event)"
                :max="Math.max(1, props.pagesNumber)"
                :max-pages="5"
                direction-links
                :boundary-links="false"
                :ellipses="true"
                color="primary"
                size="sm"
                class="ant-page-numbers"
            />
            <q-select
                :model-value="props.pagination.rowsPerPage"
                :options="__SIZES__"
                :display-value="props.pagination.rowsPerPage + ' 条/页'"
                @update:model-value="$parent.$emit('page-size-change', $event)"
                dense borderless options-dense
                class="ant-page-size"
                aria-label="每页条数"
            />
        </div>
        """).replace("__TOTAL__", str(len(table.rows))).replace(
            "__SIZES__",
            str(sorted({5, 10, 20, 50, table.pagination.get("rowsPerPage", 10)})),
        ),
    )
