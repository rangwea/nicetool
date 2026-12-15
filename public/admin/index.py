import asyncio

from nicegui import run, ui

from component.auth_user import render_current_user
from component.brand_logo import render_brand_logo
from component.content_loading import delayed_loading, render_content_loading
from component.tool_shell import PLATFORM_SIDEBAR
from core.error_handler import handle_service_errors
from core.i18n import LocalizedPage, language_switch, tr
from core.logger import get_logger
from core.settings import settings

from .ai_model import ai_model_controller
from .datasource import datasource_controller
from .enum_management import enum_management_controller
from .nicetool_environment import nicetool_environment_controller
from .preview_log import preview_log_controller
from .style_debug import style_debug_controller
from .tool_management import tool_management_controller
from .user_management import user_management_controller
from .variable_management import variable_management_controller
from .workspace_management import workspace_management_controller

# 获取日志器
logger = get_logger(__name__)

# 自动收集所有控制器实例
controllers = [
    user_management_controller,
    datasource_controller,
    tool_management_controller,
    workspace_management_controller,
    enum_management_controller,
    variable_management_controller,
    nicetool_environment_controller,
    ai_model_controller,
    preview_log_controller,
    style_debug_controller,
]

# 构建菜单项
menu_items = []
for controller in controllers:
    menu = controller.menu()
    menu_items.append(
        {
            "id": controller.__class__.__name__.lower().replace("controller", ""),
            "icon": menu.icon,
            "label": menu.label,
            "color": menu.color,
            "controller": controller,
        }
    )


def create_page_controllers():
    """Keep mutable controller state private to each browser page."""
    return {item["id"]: type(item["controller"])() for item in menu_items}


@LocalizedPage("/admin")
@handle_service_errors("管理员页面加载失败")
def admin():
    """管理员首页 - 企业级左右菜单布局"""
    # 设置页面标题
    ui.page_title(tr("管理员控制台 - 小工具管理平台"))

    page_controllers = create_page_controllers()
    prepare_lock = asyncio.Lock()
    tool_page_id = next(item["id"] for item in menu_items if item["controller"] is tool_management_controller)

    tool_management = page_controllers[tool_page_id]

    # 页面状态
    current_page = {"value": menu_items[0]["id"]}
    render_generation = {"value": 0}

    def render_error_page(page_name: str, error_message: str, page_icon: str = "error"):
        """渲染美观的错误页面"""
        with ui.column().classes("w-full items-center justify-center py-12"):
            with ui.card().classes("w-full max-w-2xl").props("flat"):
                with ui.card_section().classes("w-full px-5 py-5"):
                    with ui.column().classes("w-full items-center text-center gap-3"):
                        with ui.row().classes("items-center justify-center"):
                            ui.icon("error_outline").classes("text-4xl text-negative")

                        ui.label(tr("{} 页面加载失败").format(page_name)).classes(
                            "text-lg font-semibold text-gray-900"
                        )
                        ui.label(tr("抱歉，页面在加载过程中遇到了问题")).classes(
                            "text-sm text-gray-500"
                        )

                        with ui.column().classes(
                            "w-full gap-1 bg-gray-50 rounded-lg px-3 py-2"
                        ):
                            ui.label(tr("错误详情")).classes(
                                "text-sm font-semibold text-gray-800"
                            )
                            with ui.scroll_area().classes("w-full max-h-32"):
                                ui.label(error_message).classes(
                                    "text-sm text-gray-700 font-mono break-all"
                                )

                        with ui.row().classes("gap-2 mt-2 flex-wrap justify-center"):
                            ui.button(
                                tr("刷新页面"),
                                on_click=lambda: refresh_content(),
                            ).props("color=primary dense")

                            ui.button(
                                tr("返回首页"),
                                on_click=lambda: switch_page("settings"),
                            ).props("color=grey-7 outline dense")

                            ui.button(
                                tr("复制错误信息"),
                                on_click=lambda: ui.notify(
                                    tr("错误信息已复制"), type="positive"
                                ),
                            ).props("flat dense color=grey-7")

            ui.label(tr("如果问题持续存在，请联系系统管理员并提供错误详情")).classes(
                "text-xs text-gray-500 mt-3"
            )

    menu_elements = {}

    def update_menu_selection():
        for page_id, (row, indicator) in menu_elements.items():
            active = page_id == current_page["value"]
            row.classes(remove="app-menu-active app-menu-hover")
            row.classes(add="app-menu-active" if active else "app-menu-hover")
            indicator.set_visibility(active)

    async def switch_page(page_id: str):
        if page_id == current_page["value"]:
            return
        current_page["value"] = page_id
        render_generation["value"] += 1
        generation = render_generation["value"]

        update_menu_selection()

        def show_loading():
            if generation == render_generation["value"] and not content_container.is_deleted:
                content_container.set_visibility(False)
                loading_view.set_visibility(True)

        prepared = False
        load_error = None
        try:
            async with delayed_loading(show_loading):
                if page_id == tool_page_id:
                    async with prepare_lock:
                        if generation != render_generation["value"]:
                            return
                        await run.io_bound(tool_management.prepare)
                        prepared = True
        except Exception as exc:
            load_error = exc

        if generation == render_generation["value"] and not content_container.is_deleted:
            refresh_content(prepared=prepared, load_error=load_error)
            content_container.set_visibility(True)
            loading_view.set_visibility(False)

    # 主布局：左侧菜单 + 右侧内容
    with ui.row().classes("corporate-page corporate-admin-layout w-full h-screen overflow-hidden bg-gray-50"):
        # 左侧菜单 - 企业级侧边栏设计
        with ui.column().classes(f"corporate-sidebar w-56 h-screen flex flex-col gap-0 {PLATFORM_SIDEBAR}"):
            # 侧边栏头部
            with ui.link(target=settings.path_for("/")).classes(
                "w-full flex px-4 py-3 items-center gap-2.5 no-underline text-inherit"
            ):
                render_brand_logo("w-8 h-8")
                with ui.column().classes("min-w-0 gap-0"):
                    ui.label("NiceTool").classes(
                        "text-sm font-bold text-gray-900 leading-5"
                    )
                    ui.label(tr("平台管理")).classes(
                        "text-xs text-gray-500 leading-4"
                    )

            with ui.column().classes("w-full px-2 py-1.5 gap-0 flex-1 overflow-y-auto"):
                for item in menu_items:
                    with ui.row().classes(
                        "w-full items-center px-2.5 py-2.5 rounded-md cursor-pointer "
                        "transition-colors duration-150 mb-0.5"
                    ).on("click", lambda _, page_id=item["id"]: switch_page(page_id)) as row:
                        ui.icon(item["icon"]).classes("text-base text-gray-500")
                        ui.label(tr(item["label"])).classes("ml-2 font-medium text-sm leading-5 text-gray-700")
                        ui.space()
                        indicator = ui.icon("chevron_right").classes("text-xs text-gray-800")
                    menu_elements[item["id"]] = (row, indicator)
            update_menu_selection()
            language_switch()

            # 快速操作区域
            with ui.column().classes(
                "w-full px-2 py-2 border-t border-gray-100 flex-shrink-0"
            ):
                with ui.row().classes("w-full gap-2"):
                    ui.button(
                        tr("用户首页"),
                        icon="home",
                        on_click=lambda: ui.navigate.to("/user/index"),
                    ).classes(
                        "flex-1 bg-gray-50 text-gray-700 text-xs hover:bg-gray-100 whitespace-nowrap"
                    ).props("size=sm flat no-wrap")

                    ui.button(
                        tr("AI聊天"),
                        icon="chat",
                        on_click=lambda: ui.navigate.to("/chainlit", new_tab=True),
                    ).classes(
                        "flex-1 bg-blue-50 text-blue-700 text-xs hover:bg-blue-100 whitespace-nowrap"
                    ).props("size=sm flat no-wrap")

            # 底部用户信息区域
            with ui.row().classes(
                "w-full px-2 py-2 border-t border-gray-100 flex-shrink-0"
            ):
                with ui.row().classes("w-full items-center justify-between"):
                    render_current_user()

        # 右侧内容区域
        with ui.column().classes("flex-1 bg-gray-50 h-screen overflow-y-auto"):

            def content_area(prepared=False, load_error=None):
                page = current_page["value"]

                # 内容容器
                with ui.column().classes(
                    "corporate-admin-content w-full min-w-0 px-4 sm:px-6 py-5"
                ):
                    # 根据控制器来渲染对应页面
                    for item in menu_items:
                        if item["id"] == page:
                            try:
                                controller = page_controllers[page]
                                if load_error is not None:
                                    raise load_error
                                if controller is tool_management:
                                    tool_management.render(prepared=prepared)
                                else:
                                    controller.render()
                            except Exception:
                                logger.exception(f"渲染{item['label']}页面失败")
                                # 显示美观的错误界面
                                render_error_page(item["label"], tr("加载失败，请稍后重试"), item["icon"])
                            break

            def refresh_content(**kwargs):
                content_container.clear()
                with content_container:
                    content_area(**kwargs)

            content_container = ui.column().classes("w-full gap-0")
            refresh_content()
            loading_view = render_content_loading()
            loading_view.set_visibility(False)
