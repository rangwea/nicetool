"""Browser shell and authenticated gateway for two-file tools."""

import hashlib
import re
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, Response

from core.auth.dependencies import require_user
from core.i18n import language
from core.logger import LOG_TOOLS_DIR
from core.settings import settings
from public.chat import Turn, stream
from service import market_service, preview_service, workspace_service
from service.access_control_service import can_access_project
from service.tool_runtime import unpack
from service.tool_storage import get_tool_storage
from service.worker import workers

router = APIRouter(include_in_schema=False)
ROOT = Path(__file__).resolve().parents[1] / "frontend"
ASSETS = {
    "vue.js": "vue/dist/vue.global.prod.js",
    "element.js": "element-plus/dist/index.full.min.js",
    "element.css": "element-plus/dist/index.css",
    "zh.js": "element-plus/dist/locale/zh-cn.min.js",
}


@router.get("/assets/{key}")
def asset(key: str):
    if key == "compact.css":
        return FileResponse(ROOT / key)
    if key == "chat.js":
        return Response(
            (ROOT / "chat.js")
            .read_text(encoding="utf-8")
            .replace("__ROOT__", settings.get_project_path()),
            media_type="application/javascript",
        )
    if key not in ASSETS:
        raise HTTPException(404)
    return FileResponse(ROOT / "node_modules" / ASSETS[key])


def page(name):
    html = (ROOT / name).read_text(encoding="utf-8")
    if name == "index.html":
        html = html.replace(
            "__ADMIN_HTML__", (ROOT / "admin.html").read_text(encoding="utf-8")
        )
        html = html.replace(
            "__ADMIN_JS__", (ROOT / "admin.js").read_text(encoding="utf-8")
        )
    return HTMLResponse(
        html.replace("__ROOT__", settings.get_project_path()),
        headers={"Cache-Control": "no-store"},
    )


@router.get("/")
@router.get("/guide")
@router.get("/docs/install")
def home(request: Request, section: str = "intro"):
    from html import escape

    from core.i18n import switch_action, tr

    path = request.url.path.removeprefix(settings.get_project_path())
    filename = {"/guide": "guide.html", "/docs/install": "install.html"}.get(
        path, "home.html"
    )
    content = (ROOT / filename).read_text(encoding="utf-8")
    if section not in ("intro", "usage", "install"):
        section = "intro"
    content = re.sub(
        r'<div data-section="(\w+)">',
        lambda m: "<div>" if m[1] == section else "<div hidden>",
        content,
    )
    html = (
        (ROOT / "site.html").read_text(encoding="utf-8").replace("__CONTENT__", content)
    )
    label, action = switch_action()
    ai = settings.get_ai_workbench_url()
    command = f"curl -fsSL {request.url.scheme}://{request.url.netloc}{settings.path_for('/api/install.sh')} | sh"
    html = re.sub(r"\[\[(.*?)\]\]", lambda m: escape(tr(m[1])), html)
    return HTMLResponse(
        html.replace("__ROOT__", settings.get_project_path())
        .replace("__LANG__", language())
        .replace("__LABEL__", label)
        .replace("__SWITCH__", escape(action))
        .replace("__CMD__", escape(command))
        .replace(
            "__AI__", f'<a href="{escape(ai)}">{tr("AI 工作台")}</a>' if ai else ""
        )
    )


@router.get("/api/web/market")
def catalog(
    request: Request,
    mine: bool = False,
    search: str = "",
    project: str = "",
    tags: str = "",
    page: int = 1,
    size: int = 12,
):
    user = require_user(request)
    projects, labels = market_service.filter_options(user)
    rows, total, page = market_service.catalog_page(
        user,
        mine,
        search=search.strip(),
        project=project or None,
        tags=[t for t in tags.split(",") if t],
        page=max(1, page),
        size=max(1, min(100, size)),
    )
    return dict(rows=rows, total=total, page=page, projects=projects, tags=labels)


@router.get("/api/web/workbench")
def workbench(request: Request, mode: str, prompt: str = ""):
    from service.ai_workbench_service import workbench_url

    require_user(request)
    target = settings.get_ai_workbench_url()
    if mode == "search" and settings.dsh_enabled:
        target = settings.public_url.rstrip("/") + settings.path_for("/tool-search/")
    try:
        return {
            "url": workbench_url(
                target,
                mode,
                prompt,
                settings.public_url,
                settings.path_for("/user/index"),
            )
        }
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("/operations/")
def operations():
    return RedirectResponse(settings.path_for("/workspaces"))


@router.get("/user/index")
@router.get("/user")
@router.get("/market")
@router.get("/admin")
@router.get("/admin/index")
@router.get("/workspaces")
@router.get("/workspaces/{wid}")
def shell(request: Request, tool: int | None = None):
    if not getattr(request.state, "user", None):
        return (
            RedirectResponse(settings.path_for("/user/index"))
            if request.url.path.endswith("/market")
            else RedirectResponse(settings.path_for("/auth/login"))
        )
    if "wid" in request.path_params:
        user = require_user(request)
        wid = int(request.path_params["wid"])
        if tool is not None:
            workspace_service.get_item(user, wid, tool)
        else:
            workspace_service.workspace_menu(user, wid)
    return page("index.html")


@router.get("/api/web/session")
def session(request: Request):
    user = require_user(request)
    return dict(
        name=user.username,
        admin=user.role == "admin",
        language=language(),
        ai=settings.get_ai_workbench_url(),
    )


@router.get("/operations/tool/{tool_id}")
def operation(request: Request, tool_id: int):
    wid = workspace_service.migrate_legacy_workspaces()
    if wid is None:
        raise HTTPException(404)
    workspace_service.get_item(require_user(request), wid, tool_id)
    return RedirectResponse(settings.path_for(f"/workspaces/{wid}/tool/{tool_id}"))


@router.get("/workspaces/{wid}/tool/{tid}")
@router.get("/client/tool/{token}")
@router.get("/client/tool/{username}/{tool_name}")
@router.get("/user/tools/{project}/{name}")
@router.get("/workspaces/{wid}/run/{tid}")
def frame(request: Request):
    from urllib.parse import quote

    from core.auth.dependencies import current_user

    if not current_user(request):
        return RedirectResponse(
            settings.path_for("/auth/login")
            + "?return_to="
            + quote(request.url.path, safe="")
        )
    return page("frame.html")


def snapshot(request: Request, kind: str, first: str, second: str):
    user = require_user(request)
    source_scope = (kind, first, second)
    if kind == "preview":
        key = (
            first
            if second == "-"
            else preview_service.build_fixed_preview_key(first, second)
        )
        if not preview_service.validate_preview_key(key):
            raise HTTPException(404)
        content = preview_service.read_preview_code(key)
        log = preview_service.get_preview_log_file(key)
    else:
        if kind == "workspace" and first.isdecimal() and second.isdecimal():
            item = workspace_service.get_item(user, int(first), int(second))
            first, second = item["project"], item["tool_name"]
        elif kind != "tool":
            raise HTTPException(404)
        if not all(re.fullmatch(r"[a-zA-Z0-9_-]+", x) for x in (first, second)):
            raise HTTPException(404)
        if not can_access_project(user, first):
            raise HTTPException(403)
        content = get_tool_storage().load_current(first, second)
        log = LOG_TOOLS_DIR / first / second / "tool.log"
    if content is None:
        raise HTTPException(404, "工具不存在")
    digest = hashlib.sha256(content.encode()).hexdigest()
    try:
        files = unpack(content)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    request.state.resource_scope = (
        f"preview:{digest}" if kind == "preview" else f"{first}/{second}"
    )
    return (user.id, *source_scope, digest), files, log


BASE = "/api/web/run/{kind}/{first}/{second}"


@router.get(BASE)
def document(rev: str = "", data=Depends(snapshot)):
    key, files, _ = data
    return {
        "revision": key[-1],
        "language": language(),
        "html": None if rev == key[-1] else files["index.html"],
    }


@router.api_route(
    BASE + "/{revision}/api/{tail:path}",
    methods=["GET", "POST", "PUT", "DELETE", "PATCH"],
)
async def proxy(request: Request, revision: str, tail: str, data=Depends(snapshot)):
    key, files, log = data
    if revision != key[-1]:
        raise HTTPException(409, "版本已更新，请刷新页面")
    if request.headers.get("x-nicetool") != "frame":
        raise HTTPException(403)
    from urllib.parse import quote

    if any(part in (".", "..") for part in tail.split("/")):
        raise HTTPException(400)
    path = "/api/" + quote(tail) + "?" + request.url.query
    panel = request.headers.get("x-nicetool-panel")
    if panel and key[1] == "workspace":
        if not re.fullmatch("[0-9a-f]{32}", panel):
            raise HTTPException(400)
        key = (*key, panel)
    from fastapi.concurrency import run_in_threadpool
    from service.worker_resources import resolve

    resources = await run_in_threadpool(resolve, request.state.resource_scope)
    result = await workers.request(
        key,
        files,
        log,
        request.method,
        path,
        await request.body(),
        request.headers.get("content-type", ""),
        resources=resources,
    )
    return Response(
        result.content,
        result.status_code,
        headers={
            "content-type": result.headers.get(
                "content-type", "application/octet-stream"
            ),
            "x-content-type-options": "nosniff",
            "content-security-policy": "sandbox",
            "cache-control": "no-store",
        },
    )


@router.get("/api/web/source/{tid}")
def source(request: Request, tid: int):
    from service import market_service

    return market_service.source(require_user(request), tid)


@router.post("/api/web/chat")
async def chat(request: Request, body: dict):
    from core.capabilities.ai import ChatError
    from core.capabilities.ai import chat as ask

    require_user(request)
    try:
        return {"answer": await ask(str(body.get("prompt", "")))}
    except ChatError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("/api/web/template")
def template():
    from public.skill_download import SKILL_SOURCE

    return {
        key: (SKILL_SOURCE / "references/web" / key).read_text(encoding="utf-8")
        for key in ("index.html", "server.py")
    }


@router.post("/api/web/conversation")
async def conversation(request: Request, body: Turn):
    return await stream(request, body, ("platform",))


@router.post(BASE + "/{revision}/conversation")
async def tool_conversation(
    request: Request, revision: str, body: Turn, data=Depends(snapshot)
):
    key, _, _ = data
    if revision != key[-1]:
        raise HTTPException(409)
    return await stream(request, body, key)


@router.delete(BASE + "/{revision}/panel/{panel}", status_code=204)
async def close_panel(
    request: Request, kind: str, first: str, second: str, revision: str, panel: str
):
    user = require_user(request)
    if kind != "workspace" or not re.fullmatch("[0-9a-f]{32}", panel):
        raise HTTPException(404)
    await workers.discard((user.id, kind, first, second, revision, panel))
