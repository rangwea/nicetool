"""NiceTool Skill 安装指南页面。"""

from fastapi import Request
from nicegui import ui

from component.brand_logo import render_brand_logo
from core.i18n import LocalizedPage, language_switch, tr
from core.logger import get_logger
from core.settings import settings

logger = get_logger(__name__)

INSTALL_GUIDE_CSS = """
<style>
    .install-page { min-height: 100vh; color: #172033; background: #f7f9fc; }
    .install-wrap { width: min(880px, calc(100% - 40px)); margin: 0 auto; }
    .install-header { width: 100%; border-bottom: 0; background: #fff; }
    .install-header-inner { min-height: 68px; }
    .install-main { padding: 70px 0 88px; }
    .install-eyebrow { color: #2563eb; font-size: 12px; font-weight: 800; letter-spacing: .12em; }
    .install-title { margin: 10px 0 12px; font-size: clamp(34px, 5vw, 50px); line-height: 1.15; letter-spacing: -.045em; }
    .install-lead { max-width: 680px; color: #657086; font-size: 17px; line-height: 1.75; }
    .install-command-card { margin-top: 34px; overflow: hidden; border: 1px solid #d9e1ec !important; border-radius: 14px !important; background: #172033 !important; }
    .install-command-head { padding: 12px 16px; color: #aab6c8; border-bottom: 1px solid #2d374b; font-size: 12px; }
    .install-command { padding: 20px; color: #e5eefc; background: transparent !important; font-size: 14px; line-height: 1.7; white-space: pre-wrap; word-break: break-all; }
    .install-copy { border-radius: 7px !important; }
    .install-section { margin-top: 52px; }
    .install-section-title { margin-bottom: 18px; font-size: 22px; font-weight: 750; letter-spacing: -.02em; }
    .install-steps { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; }
    .install-step { min-height: 154px; padding: 22px; border: 1px solid #e2e8f0; border-radius: 13px; background: #fff; }
    .install-step-index { color: #2563eb; font-size: 11px; font-weight: 800; letter-spacing: .1em; }
    .install-note { margin-top: 18px; padding: 16px 18px; border-left: 3px solid #2563eb; border-radius: 0 9px 9px 0; color: #526079; background: #eff6ff; }
    .install-footer { width: 100%; border-top: 1px solid #e5eaf1; color: #64748b; background: #fff; }
    .install-footer-inner { min-height: 82px; }
    @media (max-width: 680px) {
        .install-wrap { width: min(100% - 28px, 880px); }
        .install-main { padding: 48px 0 64px; }
        .install-steps { grid-template-columns: 1fr; }
        .install-footer-inner { padding: 22px 0; align-items: flex-start !important; flex-direction: column !important; }
    }
</style>
"""


def installation_command(request: Request) -> str:
    origin = f"{request.url.scheme}://{request.url.netloc}"
    return f"curl -fsSL {origin}{settings.path_for('/api/install.sh')} | sh"


@LocalizedPage("/docs/install")
def install_guide(request: Request) -> None:
    """展示适配当前部署地址的一键安装指南。"""
    logger.info("访问 NiceTool Skill 安装指南")
    ui.page_title(tr("安装 NiceTool Skill"))
    ui.add_head_html(INSTALL_GUIDE_CSS)

    command = installation_command(request)

    with ui.column().classes("install-page w-full gap-0"):
        with ui.element("header").classes("install-header"):
            with ui.row().classes(
                "install-wrap install-header-inner items-center justify-between"
            ):
                with ui.link(target=settings.path_for()).classes(
                    "no-underline text-inherit"
                ):
                    with ui.row().classes("items-center gap-3"):
                        render_brand_logo("w-[34px] h-[34px]")
                        ui.label("NiceTool").classes("text-lg font-bold")
                language_switch()
                ui.link(tr("返回文档"), settings.path_for("/guide?section=install")).classes(
                    "text-sm font-semibold text-slate-600 no-underline"
                )

        with ui.element("main").classes("install-wrap install-main"):
            ui.label("GET STARTED").classes("install-eyebrow")
            ui.label(tr("一键安装 NiceTool Skill")).classes(
                "install-title font-bold"
            )
            ui.label(
                tr("在业务项目目录中执行下面的命令。安装完成后，即可直接与 AI Agent 对话创建和管理工具。")
            ).classes("install-lead")

            with ui.card().classes("install-command-card w-full"):
                with ui.row().classes(
                    "install-command-head w-full items-center justify-between"
                ):
                    ui.label("macOS / Linux")
                    ui.button(
                        tr("复制命令"),
                        icon="content_copy",
                        on_click=lambda: ui.clipboard.write(command),
                    ).classes("install-copy").props(
                        "flat dense no-caps color=blue-grey-2"
                    )
                ui.code(command).classes("install-command w-full")

            with ui.column().classes("install-section w-full gap-0"):
                ui.label(tr("安装过程")).classes("install-section-title")
                with ui.element("div").classes("install-steps"):
                    for index, title, description in (
                        ("01", tr("安装 Skill"), tr("选择安装到当前目录或全局，再自动下载 Skill。")),
                        ("02", tr("浏览器授权"), tr("自动打开授权页面，由用户确认访问权限。")),
                        ("03", tr("开始对话"), tr("回到项目目录，让 AI Agent 创建或管理工具。")),
                    ):
                        with ui.column().classes("install-step gap-2"):
                            ui.label(index).classes("install-step-index")
                            ui.label(title).classes("text-base font-bold mt-2")
                            ui.label(description).classes(
                                "text-sm text-slate-500 leading-relaxed"
                            )

                ui.label(
                    tr("安装时可选择当前目录或全局；选择当前目录时，请在对应业务项目目录中执行。")
                ).classes("install-note")

        with ui.element("footer").classes("install-footer"):
            with ui.row().classes(
                "install-wrap install-footer-inner items-center justify-between"
            ):
                ui.label("© 2026 NiceTool")
                ui.link(tr("进入工具市场"), settings.path_for("/user/index")).classes(
                    "font-semibold text-slate-700 no-underline"
                )
