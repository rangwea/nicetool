"""面向用户的产品、使用和安装文档，独立于 Swagger。"""

from fastapi import Request
from nicegui import ui

from component.brand_logo import render_brand_logo
from core.i18n import LocalizedPage, language_switch, tr
from core.settings import settings
from public.install_guide import installation_command


def section_title(title, description=""):
    ui.label(title).classes("app-page-title")
    if description:
        ui.label(description).classes("app-page-description")


def paragraph(title, text):
    with ui.column().classes("w-full gap-1"):
        ui.label(title).classes("text-base font-semibold")
        ui.label(text).classes("text-sm text-gray-600 leading-relaxed")


@LocalizedPage("/guide")
def documentation(request: Request, section: str = "intro"):
    ui.page_title(tr("文档 - NiceTool"))
    active = section if section in {"intro", "usage", "install"} else "intro"
    with ui.column().classes(
        "app-workspace corporate-page w-full min-h-screen bg-gray-50 gap-0"
    ):
        with ui.row().classes(
            "w-full bg-white px-4 py-3 items-center justify-between gap-3"
        ):
            with (
                ui.link(target=settings.path_for()).classes(
                    "no-underline text-inherit"
                ),
                ui.row().classes("items-center gap-2"),
            ):
                render_brand_logo("w-8 h-8")
                ui.label("NiceTool").classes("text-sm font-bold")
            with ui.row().classes("items-center gap-3"):
                language_switch()
                ui.link(tr("工具市场"), settings.path_for("/user/index")).classes(
                    "no-underline"
                )
                ui.link(tr("工作台导航"), settings.path_for("/workspaces")).classes(
                    "no-underline"
                )
                ui.link(tr("返回首页"), settings.path_for()).classes("no-underline")
        with ui.column().classes("w-full p-4 gap-3"):
            section_title(tr("文档"), tr("了解 NiceTool，开始使用工具市场与工作台。"))
            with ui.row().classes("w-full gap-3 items-start max-sm:flex-col"):
                with (
                    ui.card().classes("w-48 shrink-0 p-2 max-sm:w-full").props("flat"),
                    ui.tabs()
                    .props(
                        "vertical align=left active-color=primary indicator-color=transparent"
                    )
                    .classes("w-full") as tabs,
                ):
                    ui.tab("intro", label=tr("产品介绍"), icon="info_outline")
                    ui.tab("usage", label=tr("使用指南"), icon="menu_book")
                    ui.tab("install", label=tr("安装指南"), icon="download")
                with ui.tab_panels(tabs, value=active).classes(
                    "flex-1 min-w-0 bg-white rounded-lg max-sm:w-full"
                ):
                    with (
                        ui.tab_panel("intro").classes("p-5"),
                        ui.column().classes("w-full gap-5"),
                    ):
                        section_title(
                            tr("产品介绍"), tr("把业务需求变成可使用、可共享的工具。")
                        )
                        paragraph(
                            tr("NiceTool 是什么"),
                            tr("NiceTool 将工具的创建、发布、发现和使用放在同一个平台。用户可以直接使用已有工具，也可以借助 AI Agent 创建符合业务需求的新工具。"),
                        )
                        paragraph(
                            tr("工具市场"),
                            tr("集中发现和搜索已发布工具，按项目、标签或关键词筛选。通过 Skill 或页面发布的工具都会直接展示在市场中；作者可以在“我的工具”更新自己的工具版本。"),
                        )
                        paragraph(
                            tr("工作台"),
                            tr("将一批工具按业务场景整理成菜单。例如运营工作台、数据分析工作台。同一个工具可以被多个工作台引用，用户可通过顶部标签同时打开多个工具。"),
                        )
                        paragraph(
                            tr("管理平台"),
                            tr("管理员配置工作台名称、访问用户、菜单分组、工具及排序，并维护账号、项目授权和平台配置。工作台可见与工具可运行是两项独立权限。"),
                        )
                        with ui.row().classes("gap-2"):
                            ui.button(
                                tr("浏览工具市场"),
                                on_click=lambda: ui.navigate.to(
                                    settings.path_for("/user/index")
                                ),
                            )
                            ui.button(
                                tr("选择工作台"),
                                on_click=lambda: ui.navigate.to(
                                    settings.path_for("/workspaces")
                                ),
                            ).props("outline")
                    with (
                        ui.tab_panel("usage").classes("p-5"),
                        ui.column().classes("w-full gap-5"),
                    ):
                        section_title(tr("使用指南"), tr("从发现工具，到发布和整理工具。"))
                        paragraph(
                            tr("1. 登录与访问权限"),
                            tr("按部署环境提供的登录方式登录。工具显示“未授权”时，请联系管理员配置项目权限；能够看到工作台，不代表已经获得其中所有工具的运行权限。"),
                        )
                        paragraph(
                            tr("2. 查找并使用工具"),
                            tr("进入工具市场，输入关键词，或选择项目、标签后点击“查询”。点击“打开”使用工具；点击“重置”清除筛选条件。分页区支持切换页码和每页条数。"),
                        )
                        paragraph(
                            tr("3. 发布自己的工具"),
                            tr("在工具市场点击“发布工具”，填写英文工具标识，粘贴 Python 源码或上传 .py 文件。源码需要定义顶层 main() 函数。发布后直接上架，无需审核；请先验证工具行为，源码中不要写入密码或密钥。"),
                        )
                        paragraph(
                            tr("4. 更新工具"),
                            tr("在“我的工具”点击“更新”发布新版本，也可以通过 NiceTool Skill 更新工具。市场自动展示当前已发布版本，不需要额外上架操作。"),
                        )
                        paragraph(
                            tr("5. 使用工作台"),
                            tr("从工作台导航进入所需工作台，展开左侧菜单并点击工具。不同工具会打开独立标签；重复点击同一菜单不会重复打开，切换标签保留当前输入和页面状态。关闭标签会释放该工具页面，刷新浏览器不会恢复所有已打开标签。"),
                        )
                        paragraph(
                            tr("6. 管理工作台"),
                            tr("管理员进入“工作台管理”，新建工作台并设置全员可见或指定用户；在“菜单配置”建立分组、添加已发布工具、设置菜单名称和排序。停用的工作台或分组不会提供给用户使用，未授权工具和空分组自动隐藏。"),
                        )
                        paragraph(
                            tr("统一工作台配置"),
                            tr("所有工作台都在“工作台管理”中维护分组和工具菜单。运营、数据分析等名称仅代表业务场景，没有单独的管理入口。"),
                        )
                    with (
                        ui.tab_panel("install").classes("p-5"),
                        ui.column().classes("w-full gap-5"),
                    ):
                        section_title(
                            tr("安装指南"),
                            tr("浏览和使用工具无需安装；使用 AI Agent 创建工具时，再安装 NiceTool Skill。"),
                        )
                        paragraph(
                            tr("准备环境"),
                            tr("使用支持 Skill 的 AI Agent。在 macOS / Linux 的终端中进入业务项目目录，再执行下方命令。安装过程会提示选择当前目录或全局安装，并引导浏览器授权。"),
                        )
                        command = installation_command(request)
                        with (
                            ui.card()
                            .classes("w-full bg-gray-50 gap-3")
                            .props("flat bordered")
                        ):
                            with ui.row().classes(
                                "w-full justify-between items-center"
                            ):
                                ui.label("macOS / Linux").classes(
                                    "text-sm font-semibold"
                                )
                                ui.button(
                                    tr("复制命令"),
                                    icon="content_copy",
                                    on_click=lambda: ui.clipboard.write(command),
                                ).props("outline")
                            ui.code(command, language="bash").classes("w-full")
                        paragraph(
                            tr("完成授权"),
                            tr("按终端提示在浏览器中确认访问权限。回到 AI Agent，描述要解决的业务问题，并指定需要预览验证还是发布；遵循当前账号的权限范围。"),
                        )
                        paragraph(
                            tr("开始创建"),
                            tr("例如：“用 nicetool 创建一个销售分析工具，包含名称搜索、区域筛选、表格分页和详情弹框，先本地预览验证。”"),
                        )
                        ui.link(
                            tr("查看完整安装步骤"), settings.path_for("/docs/install")
                        ).classes("text-primary no-underline")
