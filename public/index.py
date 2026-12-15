"""NiceTool 首页。"""

from nicegui import ui

from component.brand_logo import render_brand_logo
from core.i18n import LocalizedPage, language_switch, tr
from core.logger import get_logger
from core.settings import settings

logger = get_logger(__name__)

LANDING_CSS = """
<style>
    .landing-page {
        --landing-ink: #172033;
        --landing-muted: #657086;
        --landing-line: #e5eaf1;
        --landing-blue: #2563eb;
        min-height: 100vh;
        color: var(--landing-ink);
        background: #fff;
    }
    .landing-wrap { width: min(1180px, calc(100% - 48px)); margin: 0 auto; }
    .landing-header {
        position: relative; z-index: 2; width: 100%;
        border-bottom: 0;
        background: rgba(255, 255, 255, .9); backdrop-filter: blur(14px);
    }
    .landing-nav { min-height: 72px; }
    .landing-nav-link { color: #475569; border-radius: 9px; transition: .2s ease; }
    .landing-nav-link:hover { color: var(--landing-ink); background: #f5f7fb; }
    .landing-hero {
        position: relative; overflow: hidden; width: 100%; padding: 84px 0 76px;
        background: radial-gradient(circle at 78% 18%, #dbeafe 0, rgba(219,234,254,0) 29%),
                    linear-gradient(180deg, #fbfdff 0, #fff 84%);
    }
    .landing-hero::before {
        content: ''; position: absolute; inset: 0; opacity: .32; pointer-events: none;
        background-image: linear-gradient(#dbe2ee 1px, transparent 1px),
                          linear-gradient(90deg, #dbe2ee 1px, transparent 1px);
        background-size: 42px 42px;
        mask-image: linear-gradient(to bottom, black, transparent 72%);
    }
    .landing-hero-grid {
        position: relative; display: grid; grid-template-columns: 1.02fr .98fr;
        align-items: center; gap: 72px;
    }
    .landing-eyebrow {
        display: inline-flex; align-items: center; gap: 9px; width: fit-content;
        padding: 6px 12px; border: 1px solid #dbe5f4; border-radius: 999px;
        color: #31507d; background: rgba(255,255,255,.82); font-size: 13px; font-weight: 700;
    }
    .landing-status-dot { width: 7px; height: 7px; border-radius: 50%; background: #22c55e; box-shadow: 0 0 0 4px #dcfce7; }
    .landing-title { margin: 24px 0 20px; font-size: clamp(42px, 5vw, 68px); line-height: 1.08; letter-spacing: -.055em; }
    .landing-title-accent { color: var(--landing-blue); }
    .landing-lead { max-width: 600px; margin: 0; color: var(--landing-muted); font-size: 18px; line-height: 1.75; }
    .landing-actions { margin-top: 32px; }
    .landing-button { min-height: 46px; border-radius: 10px !important; padding: 0 20px !important; font-weight: 700 !important; }
    .landing-button-primary { box-shadow: 0 8px 20px rgba(37, 99, 235, .22) !important; }
    .landing-download { width: fit-content; margin-top: 19px; color: #526079; font-size: 13px; font-weight: 650; }
    .landing-download:hover { color: var(--landing-blue); }
    .landing-product {
        padding: 18px; border: 1px solid #dce3ee; border-radius: 18px;
        background: rgba(255,255,255,.84); box-shadow: 0 28px 70px rgba(30,64,175,.14), 0 2px 8px rgba(15,23,42,.06);
        transform: rotate(1deg);
    }
    .landing-window { overflow: hidden; border: 1px solid var(--landing-line); border-radius: 12px; background: #f8fafc; }
    .landing-window-top { height: 43px; padding: 0 14px; border-bottom: 1px solid var(--landing-line); background: #fff; }
    .landing-window-dot { width: 8px; height: 8px; border-radius: 50%; background: #d8dee8; }
    .landing-window-body { display: grid; grid-template-columns: 96px 1fr; min-height: 330px; }
    .landing-sidebar { padding: 18px 12px; border-right: 1px solid var(--landing-line); background: #fff; }
    .landing-sidebar-line { height: 7px; margin: 14px 0; border-radius: 4px; background: #e9edf3; }
    .landing-sidebar-line-active { background: #bfdbfe; }
    .landing-panel { padding: 24px; }
    .landing-search { width: 105px; height: 25px; border: 1px solid var(--landing-line); border-radius: 7px; background: #fff; }
    .landing-tool-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
    .landing-tool-card { min-height: 106px; padding: 14px; border: 1px solid var(--landing-line); border-radius: 10px; background: #fff; }
    .landing-tool-icon { width: 28px; height: 28px; margin-bottom: 11px; border-radius: 8px; background: #dbeafe; }
    .landing-tool-card:nth-child(2) .landing-tool-icon { background: #dcfce7; }
    .landing-tool-card:nth-child(3) .landing-tool-icon { background: #fef3c7; }
    .landing-tool-card:nth-child(4) .landing-tool-icon { background: #ede9fe; }
    .landing-section { width: 100%; padding: 88px 0; }
    .landing-section-head { margin-bottom: 34px; }
    .landing-section-title { max-width: 600px; margin: 0; font-size: clamp(30px,4vw,44px); line-height: 1.2; letter-spacing: -.04em; }
    .landing-section-copy { max-width: 430px; margin: 0; color: var(--landing-muted); line-height: 1.7; }
    .landing-features { display: grid; grid-template-columns: repeat(3, 1fr); gap: 18px; }
    .landing-feature {
        padding: 28px; border: 1px solid var(--landing-line); border-radius: 15px;
        background: #fff; transition: transform .2s ease, border-color .2s ease, box-shadow .2s ease;
    }
    .landing-feature:hover { transform: translateY(-3px); border-color: #cbd5e1; box-shadow: 0 18px 38px rgba(15,23,42,.07); }
    .landing-feature-number { color: #8ca0bb; font-size: 12px; font-weight: 800; letter-spacing: .12em; }
    .landing-feature-title { margin: 28px 0 8px; font-size: 19px; font-weight: 700; }
    .landing-feature-copy { margin: 0; color: var(--landing-muted); line-height: 1.7; }
    .landing-flow { position: relative; overflow: hidden; padding: 38px; border: 1px solid #dce5f2; border-radius: 18px; background: #f7f9fc; }
    .landing-flow::after { content: ''; position: absolute; width: 240px; height: 240px; right: -90px; bottom: -130px; border-radius: 50%; background: rgba(37,99,235,.08); }
    .landing-flow-label { margin: 0 0 8px; color: #2563eb; font-size: 12px; font-weight: 800; letter-spacing: .12em; }
    .landing-flow-title { margin-bottom: 28px; font-size: 25px; font-weight: 750; letter-spacing: -.025em; }
    .landing-steps { position: relative; z-index: 1; display: grid; grid-template-columns: repeat(5,1fr); gap: 12px; }
    .landing-step { position: relative; min-height: 126px; padding: 18px; border: 1px solid #e2e8f0; border-radius: 12px; background: rgba(255,255,255,.88); }
    .landing-step:not(:last-child)::after { content: '→'; position: absolute; top: 50%; right: -11px; z-index: 2; width: 20px; height: 20px; display: grid; place-items: center; border-radius: 50%; color: #2563eb; background: #eff6ff; transform: translateY(-50%); }
    .landing-step-index { color: #2563eb; font-size: 11px; font-weight: 800; letter-spacing: .08em; }
    .landing-loop-back { position: relative; z-index: 1; width: fit-content; margin: 20px 0 0 auto; color: #526079; font-size: 13px; font-weight: 650; }
    .landing-cta { margin: 74px auto; padding: 50px; border-radius: 20px; color: #fff; background: var(--landing-ink); box-shadow: 0 24px 55px rgba(23,32,51,.16); }
    .landing-footer { width: 100%; border-top: 1px solid var(--landing-line); color: #64748b; }
    .landing-footer-row { min-height: 92px; }
    @media (max-width: 860px) {
        .landing-hero { padding-top: 60px; }
        .landing-hero-grid { grid-template-columns: 1fr; gap: 48px; }
        .landing-product { max-width: 620px; transform: none; }
        .landing-features { grid-template-columns: 1fr; }
        .landing-section-head, .landing-cta { align-items: flex-start !important; flex-direction: column !important; }
        .landing-steps { grid-template-columns: 1fr 1fr; gap: 12px; }
        .landing-step::after { display: none !important; }
    }
    @media (max-width: 560px) {
        .landing-wrap { width: min(100% - 28px, 1180px); }
        .landing-nav { min-height: 64px; }
        .landing-docs-link { display: none; }
        .landing-nav-link { padding: 7px 9px !important; font-size: 13px; }
        .landing-title { font-size: 41px; }
        .landing-hero { padding: 52px 0 60px; }
        .landing-product { padding: 9px; }
        .landing-window-body { grid-template-columns: 68px 1fr; min-height: 275px; }
        .landing-panel { padding: 14px; }
        .landing-tool-grid { gap: 8px; }
        .landing-tool-card { min-height: 91px; padding: 10px; }
        .landing-section { padding: 68px 0; }
        .landing-steps { grid-template-columns: 1fr; }
        .landing-step:not(:last-child)::after { display: none; }
        .landing-cta { padding: 34px 26px; }
        .landing-footer-row { padding: 24px 0; align-items: flex-start !important; flex-direction: column !important; }
    }

    /* Corporate presentation; navigation, content and callbacks are unchanged. */
    .landing-page {
        --landing-ink: var(--app-ink);
        --landing-muted: var(--app-ink-muted);
        --landing-line: var(--app-border);
        --landing-blue: var(--app-brand-text);
    }
    .landing-header { background: var(--app-surface-1); backdrop-filter: none; }
    .landing-nav { min-height: 64px; }
    .landing-nav-link { font-size: 14px; font-weight: 400; border-radius: var(--app-radius-control); }
    .landing-hero { background: var(--app-surface-2); padding: 72px 0; }
    .landing-hero::before { display: none; }
    .landing-hero-grid { gap: 48px; }
    .landing-title { font-size: clamp(32px, 3.8vw, 48px); line-height: 1.25; letter-spacing: -.035em; font-weight: 700; }
    .landing-title > .inline { display: block; }
    .landing-lead { font-size: 16px; line-height: 1.75; }
    .landing-eyebrow { background: var(--app-surface-1); border-color: var(--app-border); border-radius: var(--app-radius-control); color: var(--app-ink-secondary); font-weight: 400; }
    .landing-button { min-height: 40px; border-radius: var(--app-radius-control) !important; font-weight: 600 !important; }
    .landing-button-primary { box-shadow: none !important; }
    .landing-product { transform: none; background: var(--app-surface-1); border-color: var(--app-border); border-radius: var(--app-radius-dialog); box-shadow: var(--app-shadow-raised); padding: 12px; }
    .landing-window, .landing-tool-card { border-radius: var(--app-radius-card); }
    .landing-section { padding: 64px 0; }
    .landing-section-title { font-size: clamp(28px,3vw,36px); font-weight: 600; line-height: 1.35; letter-spacing: -.02em; }
    .landing-feature { padding: 24px; border-radius: var(--app-radius-card); }
    .landing-feature:hover { transform: none; border-color: var(--app-border-strong); box-shadow: var(--app-shadow-soft); }
    .landing-feature-title { font-size: 18px; font-weight: 600; }
    .landing-feature-copy, .landing-section-copy { font-size: 14px; }
    .landing-flow { background: var(--app-surface-2); border-color: var(--app-border); border-radius: var(--app-radius-card); padding: 32px; }
    .landing-flow::after { display: none; }
    .landing-flow-label, .landing-step-index { color: var(--app-brand-text); }
    .landing-step { border-radius: var(--app-radius-control); background: var(--app-surface-1); }
    .landing-cta { border-radius: var(--app-radius-card); background: var(--app-brand); box-shadow: none; }
    @media (max-width: 560px) {
        .landing-nav { gap: 4px; flex-wrap: wrap; padding: 12px 0; }
        .landing-nav-link { font-size: 12px; padding: 6px !important; }
        .landing-hero { padding: 40px 0; }
        .landing-title { font-size: 32px; }
        .landing-flow { padding: 24px; }
    }
    /* Same restrained platform visual language, with a landing-specific type scale. */
    .landing-page { background: var(--app-canvas); }
    .landing-hero { background: var(--app-canvas); padding: 48px 0; }
    .landing-nav { min-height: 56px; }
    .landing-title { font-size: clamp(28px, 3vw, 40px); letter-spacing: normal; }
    .landing-lead { font-size: 14px; }
    .landing-button { min-height: 32px !important; height: 32px; padding: 4px 12px !important; font-size: 13px !important; font-weight: 400 !important; }
    .landing-product { box-shadow: none; border-radius: 8px; }
    .landing-section { padding: 40px 0; }
    .landing-section-title { font-size: clamp(22px, 2.4vw, 28px); letter-spacing: normal; }
    .landing-feature { padding: 20px; box-shadow: none; }
    .landing-feature:hover { box-shadow: none; border-color: var(--app-border-strong); }
    .landing-feature-title { margin-top: 16px; font-size: 16px; }
    .landing-flow { padding: 24px; background: white; }
    .landing-cta { margin-top: 40px; margin-bottom: 40px; padding: 28px; }
</style>
"""


def _navigate(path: str) -> None:
    ui.navigate.to(settings.path_for(path))


def _tool_mockup() -> None:
    with ui.element("div").classes("landing-product"):
        with ui.element("div").classes("landing-window"):
            with ui.row().classes("landing-window-top items-center gap-1.5"):
                for _ in range(3):
                    ui.element("span").classes("landing-window-dot")
            with ui.element("div").classes("landing-window-body"):
                with ui.column().classes("landing-sidebar gap-0"):
                    ui.label("NiceTool").classes("text-xs font-bold mb-2")
                    for active in (True, False, False, False):
                        classes = "landing-sidebar-line"
                        if active:
                            classes += " landing-sidebar-line-active"
                        ui.element("span").classes(classes)
                with ui.column().classes("landing-panel gap-4"):
                    with ui.row().classes("w-full items-center justify-between"):
                        ui.label(tr("我的工具")).classes("text-sm font-bold")
                        ui.element("span").classes("landing-search")
                    with ui.element("div").classes("landing-tool-grid"):
                        tools = (
                            (tr("项目数据查询"), tr("查询 · 分析 · 导出")),
                            (tr("批量业务处理"), tr("便捷 · 稳定 · 可追踪")),
                            (tr("运营报表中心"), tr("统计 · 图表 · Excel")),
                            (tr("配置管理工具"), tr("集中 · 清晰 · 安全")),
                        )
                        for name, description in tools:
                            with ui.column().classes("landing-tool-card gap-0"):
                                ui.element("span").classes("landing-tool-icon")
                                ui.label(name).classes("text-xs font-semibold")
                                ui.label(description).classes("text-[9px] text-slate-400 mt-1")


@LocalizedPage("/")
def index() -> None:
    """渲染 NiceTool 落地页。"""
    logger.info("访问首页")
    ui.page_title(tr("NiceTool · 一站式 AI 工具平台"))
    ui.add_head_html(LANDING_CSS)

    with ui.column().classes("landing-page w-full gap-0"):
        with ui.element("header").classes("landing-header"):
            with ui.row().classes("landing-wrap landing-nav items-center justify-between"):
                with ui.link(target=settings.path_for()).classes("no-underline text-inherit"):
                    with ui.row().classes("items-center gap-3"):
                        render_brand_logo("w-9 h-9 drop-shadow-sm")
                        ui.label("NiceTool").classes("text-lg font-bold tracking-tight")
                with ui.row().classes("items-center gap-2"):
                    language_switch()
                    ui.link(tr("工具市场"), settings.path_for("/user/index")).classes("landing-nav-link px-3 py-2 font-semibold no-underline")
                    ui.link(tr("工作台导航"), settings.path_for("/workspaces")).classes("landing-nav-link px-3 py-2 font-semibold no-underline")
                    if settings.get_ai_workbench_url():
                        ui.link(tr("AI 工作台"), settings.get_ai_workbench_url()).classes("landing-nav-link px-3 py-2 font-semibold no-underline")
                    ui.link(tr("文档"), settings.path_for("/guide")).classes("landing-nav-link landing-docs-link px-3 py-2 font-semibold no-underline")
                    ui.link(tr("管理后台"), settings.path_for("/admin")).classes("landing-nav-link px-3 py-2 font-semibold no-underline")

        with ui.element("section").classes("landing-hero"):
            with ui.element("div").classes("landing-wrap landing-hero-grid"):
                with ui.column().classes("gap-0"):
                    with ui.row().classes("landing-eyebrow"):
                        ui.element("span").classes("landing-status-dot")
                        ui.label(tr("一站式 AI 工具平台"))
                    with ui.element("h1").classes("landing-title font-bold"):
                        ui.label(tr("说清业务需求，")).classes("inline")
                        ui.label(tr("直接获得可用工具")).classes("landing-title-accent inline")
                    ui.label(tr("由 AI Harness 统一编排工具的创建、测试、调试、发布和持续迭代。用户只需提出需求并使用结果。")).classes("landing-lead")
                    with ui.row().classes("landing-actions items-center gap-3 flex-wrap"):
                        ui.button(tr("进入工具市场"), icon="arrow_forward", on_click=lambda: _navigate("/user/index")).classes("landing-button landing-button-primary").props("color=primary unelevated")
                        if settings.get_ai_workbench_url():
                            ui.button(tr("AI 工作台"), icon="auto_awesome", on_click=lambda: ui.navigate.to(settings.get_ai_workbench_url())).classes("landing-button").props("outline color=primary")
                        ui.button(tr("管理工具"), icon="tune", on_click=lambda: _navigate("/admin")).classes("landing-button").props("outline color=primary")
                    ui.link(tr("一键安装 NiceTool Skill →"), settings.path_for("/docs/install")).classes("landing-download no-underline")
                _tool_mockup()

        with ui.element("section").classes("landing-section"):
            with ui.column().classes("landing-wrap gap-0"):
                with ui.row().classes("landing-section-head w-full items-end justify-between"):
                    ui.label(tr("覆盖 AI 工具全生命周期，用户只关注业务结果")).classes("landing-section-title font-bold")
                    ui.label(tr("从理解项目到交付工具，由 NiceTool 在一条链路中自动完成和持续维护。")).classes("landing-section-copy")
                with ui.element("div").classes("landing-features"):
                    features = (
                        ("01 · UNDERSTAND", tr("自动理解业务"), tr("Harness 读取业务 codebase、数据模型和项目约定，把一句需求转化为准确的工具目标。")),
                        ("02 · ORCHESTRATE", tr("自动完成工程过程"), tr("生成、测试、调试和发布由 Harness 统一编排，用户不需要处理其中的技术细节。")),
                        ("03 · DELIVER", tr("直接交付可用结果"), tr("工具完成后进入统一入口并按项目授权，使用反馈会继续推动 AI 自动迭代。")),
                    )
                    for number, title, copy in features:
                        with ui.column().classes("landing-feature gap-0"):
                            ui.label(number).classes("landing-feature-number")
                            ui.label(title).classes("landing-feature-title")
                            ui.label(copy).classes("landing-feature-copy")

        with ui.column().classes("landing-wrap landing-flow gap-0"):
            ui.label("AI TOOL LIFECYCLE · HARNESS DRIVEN").classes("landing-flow-label")
            ui.label(tr("一个入口，完成从需求到持续可用的全部过程")).classes("landing-flow-title")
            with ui.element("div").classes("landing-steps"):
                for index, title, copy in (
                    ("01", tr("提出需求"), tr("描述想解决的业务问题")),
                    ("02", tr("Harness 编排"), tr("AI 理解、创建并自动验证")),
                    ("03", tr("交付工具"), tr("自动完成发布与配置")),
                    ("04", tr("直接使用"), tr("授权成员打开即可使用")),
                    ("05", tr("持续进化"), tr("根据真实反馈自动迭代")),
                ):
                    with ui.column().classes("landing-step gap-1"):
                        ui.label(index).classes("landing-step-index")
                        ui.label(title).classes("font-bold")
                        ui.label(copy).classes("text-sm text-slate-500")
            ui.label(tr("↺ Harness 接管完整闭环，无需手动处理测试、调试和部署")).classes("landing-loop-back")

        with ui.row().classes("landing-wrap landing-cta items-center justify-between"):
            with ui.column().classes("gap-1"):
                ui.label(tr("只说需求，其余交给 NiceTool")).classes("text-3xl font-bold tracking-tight")
                ui.label(tr("一键安装 Skill，在业务项目目录中与 AI Agent 对话，Harness 会接管后续全过程。")).classes("text-slate-300")
            ui.button(tr("一键安装 NiceTool Skill"), icon="install_desktop", on_click=lambda: _navigate("/docs/install")).classes("landing-button").props("color=white text-color=primary unelevated")

        with ui.element("footer").classes("landing-footer"):
            with ui.row().classes("landing-wrap landing-footer-row items-center justify-between"):
                ui.label("© 2026 NiceTool")
                with ui.row().classes("items-center gap-5"):
                    ui.link(tr("工具市场"), settings.path_for("/user/index")).classes("no-underline text-inherit")
                    ui.link(tr("管理后台"), settings.path_for("/admin")).classes("no-underline text-inherit")
                    ui.link(tr("文档"), settings.path_for("/guide")).classes("no-underline text-inherit")
