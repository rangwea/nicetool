"""工具市场页面；所有写回调重新认证。"""

from functools import partial

from fastapi import HTTPException
from nicegui import run, ui

from component.admin_form import style_admin_form
from component.admin_table import admin_table
from component.auth_user import render_current_user
from component.brand_logo import render_brand_logo
from component.content_loading import load_section
from core.auth.connection import authenticate_connection
from core.auth.dependencies import require_user
from core.i18n import language_switch, template, tr
from core.settings import settings
from models.workspace import MarketPublish
from service import market_service


def render_market(request):
    require_user(request)

    def call_service(func, *args, **kwargs):
        user = authenticate_connection(request, allow_bearer=False)
        return func(user, *args, **kwargs)

    ui.page_title(tr("工具市场 - NiceTool"))
    state = {"mine": False, "view": "card", "page": 1, "size": 10}
    filters = {"search": "", "project": None, "tags": []}
    page_data = None
    with ui.column().classes(
        "app-user-page app-workspace corporate-page w-full min-h-screen gap-0 bg-gray-50"
    ):
        with ui.row().classes("w-full bg-white px-4 py-3 items-center justify-between"):
            with ui.link(target=settings.path_for("/")).classes(
                "flex items-center gap-2 no-underline text-inherit"
            ).props(tr('aria-label="NiceTool 首页"')):
                render_brand_logo("w-8 h-8")
                ui.label("NiceTool").classes("font-bold text-sm")
            with ui.row().classes("items-center gap-3"):
                ui.link(tr("工作台导航"), settings.path_for("/workspaces")).classes(
                    "no-underline"
                )
                language_switch()
                render_current_user()
        with ui.column().classes("w-full p-4 gap-3"):
            ui.label(tr("工具市场")).classes("app-page-title")
            ui.label(
                tr("发现已发布工具，或发布自己的工具；运行权限由项目授权控制。")
            ).classes("text-sm text-gray-500")

            def error(exc):
                ui.notify(tr(str(getattr(exc, "detail", exc))), type="negative")

            async def publish_dialog(row=None):
                try:
                    original = await run.io_bound(call_service, market_service.source, row["id"]) if row else {}
                except (HTTPException, ValueError) as exc:
                    error(exc)
                    return
                with ui.dialog() as dialog, ui.card().classes("w-full gap-3"):
                    ui.label(tr("更新工具") if row else tr("发布工具")).classes(
                        "text-lg font-semibold"
                    )
                    name = ui.input(
                        tr("工具标识（小写字母、数字、下划线）"),
                        value=original.get("name", ""),
                    ).classes("w-full")
                    if row:
                        name.disable()
                    ui.label(
                        tr("发布到个人项目，可直接上架。源码需定义 main()，不要包含密码或密钥。")
                    ).classes("text-xs text-gray-500")
                    content = (
                        ui.textarea(
                            tr("Python 源码"),
                            value=original.get(
                                "content",
                                "from nicegui import ui\n\ndef main():\n    ui.label({!r})\n".format(tr("我的工具")),
                            ),
                        )
                        .props("rows=12")
                        .classes("w-full font-mono")
                    )

                    async def upload(event):
                        try:
                            text = (await event.file.read()).decode("utf-8-sig")
                            if len(text) > 500000:
                                raise ValueError(tr("源码不能超过 500000 字符"))
                            content.value = text
                            if not row:
                                name.value = event.file.name.removesuffix(".py")
                        except (UnicodeError, ValueError) as exc:
                            error(exc)

                    ui.upload(
                        on_upload=upload, auto_upload=True, max_file_size=2000000
                    ).props(tr("accept=.py label=选择Python文件")).classes("w-full")

                    async def submit():
                        publish_button.disable()
                        try:
                            await run.io_bound(
                                call_service, market_service.publish,
                                MarketPublish(
                                    name=name.value or "", content=content.value or "",
                                    expected_version=original.get("version", ""),
                                ),
                            )
                        except (HTTPException, ValueError, SyntaxError) as exc:
                            error(exc)
                            return
                        finally:
                            publish_button.enable()
                        dialog.close()
                        listing.refresh(reuse=False)
                        ui.notify(tr("工具已发布"), type="positive")
                        await refresh_filters()

                    with ui.row().classes("w-full justify-end gap-2"):
                        ui.button(tr("取消"), on_click=dialog.close).props("outline")
                        publish_button = ui.button(tr("发布"), on_click=submit)
                style_admin_form(dialog)
                content.props("rows=12")
                dialog.open()

            with (
                ui.card().classes("app-search-card w-full").props("flat"),
                ui.row().classes("w-full gap-2 items-center"),
            ):
                search = (
                    ui.input(placeholder=tr("搜索工具、项目、描述或标签"))
                    .props("outlined dense clearable")
                    .classes("flex-1")
                )
                projects, labels = [], []
                project = (
                    ui.select(
                        [tr("全部项目"), *projects],
                        value=tr("全部项目"),
                        label=tr("项目"),
                    )
                    .props("outlined dense")
                    .classes("w-44")
                )
                tags = (
                    ui.select(
                        labels,
                        value=[],
                        multiple=True,
                        label=tr("标签"),
                    )
                    .props("outlined dense use-chips clearable")
                    .classes("w-52")
                )

                async def refresh_filters():
                    try:
                        options, labels = await run.io_bound(call_service, market_service.filter_options)
                        if not project.is_deleted:
                            project.set_options([tr("全部项目"), *options], value=project.value)
                            tags.set_options(labels, value=tags.value)
                    except Exception:
                        ui.notify(tr("筛选项加载失败，请刷新重试"), type="negative")

                ui.timer(0.01, refresh_filters, once=True)

                def submit_search():
                    filters.update(
                        search=search.value or "",
                        project=None if project.value == tr("全部项目") else project.value,
                        tags=tags.value or [],
                    )
                    state["page"] = 1
                    listing.refresh(reuse=False)

                ui.button(tr("查询"), on_click=submit_search)

                def reset():
                    search.value = ""
                    project.value = tr("全部项目")
                    tags.value = []
                    submit_search()

                ui.button(tr("重置"), on_click=reset).props("outline")
            with ui.card().classes("admin-content-card w-full").props("flat"):
                with ui.row().classes("admin-content-actions w-full justify-end gap-2"):

                    def switch(mine):
                        state["mine"] = mine
                        state["page"] = 1
                        listing.refresh(reuse=False)

                    ui.button(tr("全部工具"), on_click=lambda: switch(False)).props(
                        "outline"
                    )
                    ui.button(tr("我的工具"), on_click=lambda: switch(True)).props(
                        "outline"
                    )
                    def switch_view(event):
                        state["view"] = event.value
                        listing.refresh(reuse=True)

                    ui.toggle(
                        {"card": tr("卡片"), "table": tr("表格")},
                        value=state["view"],
                        on_change=switch_view,
                    ).props("no-caps unelevated toggle-color=primary").classes(
                        "market-view-toggle"
                    )
                    ui.button(tr("发布工具"), on_click=lambda: publish_dialog())
                    if settings.get_ai_workbench_url():
                        from service.ai_workbench_service import workbench_url

                        def open_ai(mode):
                            target = settings.get_ai_workbench_url()
                            if mode == "search" and settings.dsh_enabled:
                                target = settings.public_url.rstrip(
                                    "/"
                                ) + settings.path_for("/tool-search/")
                            try:
                                ui.navigate.to(
                                    workbench_url(
                                        target,
                                        mode,
                                        search.value or "",
                                        settings.public_url,
                                        settings.path_for("/user/index"),
                                    )
                                )
                            except ValueError as exc:
                                error(exc)

                        ui.button(
                            tr("AI 找工具"), on_click=lambda: open_ai("search")
                        ).props("outline")
                        ui.button(
                            tr("AI 创建工具"), on_click=lambda: open_ai("create")
                        ).props("outline")

                @ui.refreshable
                def listing(reuse=False):
                    nonlocal page_data
                    if not reuse:
                        page_data = None
                    if page_data is not None:
                        draw_listing(page_data)
                        return
                    load_section(partial(
                        call_service, market_service.catalog_page, state["mine"], **filters,
                        page=state["page"], size=state["size"],
                    ), draw_listing)

                def draw_listing(data):
                    nonlocal page_data
                    page_data = data
                    rows, total, state["page"] = data

                    def change_page(pagination):
                        state["page"] = max(1, int(pagination["page"]))
                        state["size"] = max(1, min(50, int(pagination["rowsPerPage"])))
                        listing.refresh(reuse=False)

                    columns = [
                        {"name": k, "label": v, "field": k, "align": "left"}
                        for k, v in [
                            ("title", tr("工具")),
                            ("project", tr("项目")),
                            ("description", tr("描述")),
                            ("tags", tr("标签")),
                            ("creator", tr("作者")),
                            ("version", tr("版本")),
                            ("actions", tr("操作")),
                        ]
                    ]
                    table = admin_table(
                        columns=columns,
                        rows=rows,
                        row_key="id",
                        pagination={"page": state["page"], "rowsPerPage": state["size"], "rowsNumber": total},
                        on_page_request=change_page,
                    ).classes("w-full")
                    if state["view"] == "card":
                        table.props("grid")
                    table.add_slot(
                        "item",
                        template("""<div class="q-pa-xs col-12 col-sm-6 col-lg-4">
                          <q-card flat bordered class="market-tool-card full-height column">
                            <q-card-section class="col">
                              <div class="text-subtitle2 text-weight-medium">{{ props.row.title }}</div>
                              <div class="text-caption text-grey-7 q-mt-xs">{{ props.row.project }} / {{ props.row.name }}</div>
                              <div class="text-body2 q-mt-sm market-tool-description">{{ props.row.description || '暂无描述' }}</div>
                              <div class="row q-gutter-xs q-mt-sm">
                                <q-badge v-for="tag in props.row.tags.split(',').map(t => t.trim()).filter(Boolean)" :key="tag" outline color="primary" :label="tag" />
                              </div>
                            </q-card-section>
                            <q-card-section class="row items-center justify-between q-pt-none">
                              <span class="text-caption text-grey-7">{{ props.row.creator || '未署名' }} · {{ props.row.version }}</span>
                              <div class="row q-gutter-xs">
                                <q-btn flat dense color="primary" :disable="!props.row.can_run" :label="props.row.can_run ? '打开' : '未授权'" @click="$parent.$emit('open-tool', props.row)" />
                                <q-btn v-if="props.row.owned" flat dense color="primary" label="更新" @click="$parent.$emit('edit-tool', props.row)" />
                              </div>
                            </q-card-section>
                          </q-card>
                        </div>"""),
                    )
                    table.add_slot(
                        "no-data",
                        template('<div class="app-empty-state full-width text-center">暂无匹配工具</div>'),
                    )
                    table.add_slot(
                        "body-cell-actions",
                        template("""<q-td :props="props">
                      <q-btn flat dense color="primary" :disable="!props.row.can_run" :label="props.row.can_run ? '打开' : '未授权'" @click="$parent.$emit('open-tool', props.row)" />
                      <q-btn v-if="props.row.owned" flat dense color="primary" label="更新" @click="$parent.$emit('edit-tool', props.row)" />
                    </q-td>"""),
                    )

                    async def open_tool(event):
                        row = next(
                            (
                                r
                                for r in await run.io_bound(call_service, market_service.catalog, tool_id=event.args["id"])
                                if r["can_run"]
                            ),
                            None,
                        )
                        if row:
                            ui.navigate.to(
                                settings.path_for(
                                    f"/user/tools/{row['project']}/{row['name']}"
                                )
                            )
                        else:
                            error(tr("工具已下架或未授权"))

                    table.on("open-tool", open_tool)
                    table.on("edit-tool", lambda e: publish_dialog(e.args))

                search.on("keydown.enter", submit_search)
                listing()
