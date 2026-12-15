"""Managed loopback-only dsh process and streaming ASGI reverse proxy."""

import asyncio
import contextlib
import json
import os
import re
import shutil
import signal
import socket
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import aiohttp
from sqlalchemy.exc import SQLAlchemyError
from starlette.requests import HTTPConnection, Request
from starlette.responses import JSONResponse, PlainTextResponse, RedirectResponse

from core.auth.connection import authenticate_connection
from core.auth.middleware import AuthMiddleware
from core.auth.service import auth_service
from core.dsh_files import write_private
from core.i18n import language
from core.logger import get_logger

logger = get_logger(__name__)
_HOP = {
    b"connection",
    b"keep-alive",
    b"proxy-authenticate",
    b"proxy-authorization",
    b"te",
    b"trailer",
    b"transfer-encoding",
    b"upgrade",
}
_RESPONSE_HEADER_TIMEOUT = 30


class DshService:
    def __init__(self, settings, *, path="/ai"):
        self.settings = settings
        if settings.dsh_port == getattr(settings, "port", None):
            raise ValueError("DSH_PORT must differ from NiceTool PORT")
        if path not in {"/ai", "/tool-search"}:
            raise ValueError("Unsupported dsh surface")
        self.prefix = settings.path_for(path)
        public = settings.public_url.rstrip("/")
        self.public = public + self.prefix + "/"
        parsed = urlsplit(self.public)
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.hostname
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("DSH_ENABLED requires a valid PUBLIC_URL")
        if parsed.scheme == "http" and parsed.hostname not in {
            "localhost",
            "127.0.0.1",
            "::1",
        }:
            raise ValueError("Non-local PUBLIC_URL must use HTTPS")
        self.public_prefix = parsed.path.rstrip("/")
        self.authority = parsed.netloc
        self.origin = f"{parsed.scheme}://{parsed.netloc}"
        self.upstream = f"http://127.0.0.1:{settings.dsh_port}"
        self.home = Path(settings.dsh_home).resolve()
        self.process = None
        self.client = None
        self.reader = None
        self.monitor = None
        self.stopping = False
        self.search_bridge = None
        self._launch_token = ""
        self._cookie = ""
        self._cookie_deadline = 0
        self._cookie_lock = asyncio.Lock()

    async def start(self):
        # Refuse to adopt or terminate an unrelated process already using the port.
        with socket.socket() as probe:
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            probe.bind(("127.0.0.1", self.settings.dsh_port))
        template = Path(self.settings.dsh_template_home)
        if not (self.home / "profiles").exists() and template.is_dir():
            shutil.copytree(template, self.home, dirs_exist_ok=True, symlinks=True)
        self.home.mkdir(parents=True, exist_ok=True)
        (self.home / "nicetool-login-url.txt").unlink(missing_ok=True)
        self.client = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=None, connect=5, sock_connect=5),
            auto_decompress=False,
            cookie_jar=aiohttp.DummyCookieJar(),
        )
        try:
            await self._spawn()
        except BaseException:
            await self.stop()
            raise
        self.monitor = asyncio.create_task(self._watch())

    def _configure_api(self, env):
        base = self.settings.public_url.rstrip("/") + self.settings.path_for("")
        env["NICETOOL_SEARCH_URL"] = (
            getattr(self.settings, "nicetool_search_url", "") or base
        )
        env["NICETOOL_SEARCH_TOKEN"] = getattr(
            self.settings, "nicetool_search_token", ""
        )
        if self.search_bridge and env["NICETOOL_SEARCH_URL"].rstrip("/") == base.rstrip(
            "/"
        ):
            env["NICETOOL_SEARCH_PUBLIC_URL"] = base
            env["NICETOOL_SEARCH_URL"] = self.search_bridge.url
            env["NICETOOL_SEARCH_TOKEN"] = self.search_bridge.token
        env["NICETOOL_ANALYSIS_URL"] = (
            getattr(self.settings, "nicetool_analysis_url", "") or base
        )
        env["NICETOOL_ANALYSIS_TOKEN"] = getattr(
            self.settings, "nicetool_analysis_token", ""
        )
        if hasattr(self, "tenant_id"):
            config = self.home / "home/.config/nicetool/config.toml"
            write_private(
                self.home,
                "home/.config/nicetool/config.toml",
                "[nicetool_search]\nurl = "
                + json.dumps(env["NICETOOL_SEARCH_URL"])
                + '\ntoken_env = "NICETOOL_SEARCH_TOKEN"\n\n[nicetool_analysis]\nurl = '
                + json.dumps(env["NICETOOL_ANALYSIS_URL"])
                + '\ntoken_env = "NICETOOL_ANALYSIS_TOKEN"\n',
            )
            env["NICETOOL_CONFIG"] = str(config)

    async def _spawn(self):
        if hasattr(self, "login_scope") and not self.search_bridge:
            from core.dsh_search_bridge import SearchBridge

            self.search_bridge = SearchBridge(self, self.login_scope)
            await self.search_bridge.start()
        self._cookie = ""
        self._launch_token = ""
        env = os.environ.copy()
        argv = [self.settings.dsh_command]
        if hasattr(self, "tenant_id"):
            from core.dsh_sandbox import command

            allowed = {
                "PATH",
                "LANG",
                "LC_ALL",
                "TZ",
            }
            env = {
                k: v
                for k, v in env.items()
                if k in allowed or k.startswith("NICETOOL_")
            }
            env.update(
                HOME=str(self.home / "home"),
                TMPDIR=str(self.home / "tmp"),
                XDG_CONFIG_HOME=str(self.home / "home/.config"),
                NICETOOL_WORKSPACE=str(self.home / "workspace"),
            )
            readonly = [
                str(Path(self.settings.dsh_template_home) / "profiles"),
                str(Path(__file__).resolve().parents[1] / "plugins/dsh-nicetool"),
            ]
            executable = shutil.which(self.settings.dsh_command)
            if executable:
                resolved = Path(executable).resolve()
                argv[0] = str(resolved)
                readonly.append(str(resolved.parent.parent))
                if ".app/Contents/" in str(resolved):
                    readonly.append(
                        str(resolved).split(".app/Contents/")[0] + ".app/Contents"
                    )
            python = env.get("NICETOOL_PYTHON")
            if python:
                readonly.extend(
                    [
                        str(Path(python).absolute().parent.parent),
                        str(Path(python).resolve().parent.parent),
                    ]
                )
            if hasattr(self, "system_identity"):
                from core.dsh_accounts import own_tree

                uid, gid = self.system_identity
                argv = [
                    os.sys.executable,
                    "-I",  # Never import tenant-controlled Python startup modules as root.
                    str(Path(__file__).resolve().with_name("dsh_sandbox.py")),
                    "--account",
                    str(uid),
                    str(gid),
                    *argv,
                ]
            else:
                argv = command(argv, self.home, readonly)
        self._configure_api(env)
        if self.search_bridge:
            from core.dsh_model_runtime import configure

            configure(self, env)
        env["DSH_HOME"] = str(self.home)
        if hasattr(self, "system_identity"):
            own_tree(self.home, *self.system_identity)
        if getattr(self, "search_only", False):
            env["DSH_PERMISSION_MODE"] = "read-only"
            env.pop("NICETOOL_PROD_URL", None)
            env.pop("NICETOOL_ENABLE_PREVIEW", None)
            env.pop("NICETOOL_PREVIEW_TOKEN", None)
        self.process = await asyncio.create_subprocess_exec(
            *argv,
            "web",
            "--no-open",
            "--host",
            "127.0.0.1",
            "--port",
            str(self.settings.dsh_port),
            "--public-url",
            self.public,
            "--trusted-host",
            self.authority,
            env=env,
            cwd=str(self.home) if hasattr(self, "tenant_id") else None,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
            start_new_session=True,
        )
        self.reader = asyncio.create_task(self._read_output(self.process))
        for _ in range(self.settings.dsh_startup_timeout * 5):
            if self.process.returncode is not None:
                raise RuntimeError("dsh exited before ready; check server logs")
            try:
                async with self.client.get(
                    self.upstream + "/",
                    headers={"Host": self.authority},
                    allow_redirects=False,
                ) as response:
                    if response.status in {200, 401}:
                        logger.info(
                            f"dsh ready at {self.public} (private loopback port {self.settings.dsh_port})"
                        )
                        return
            except aiohttp.ClientError:
                pass
            await asyncio.sleep(0.2)
        raise RuntimeError("dsh startup timed out")

    async def _read_output(self, process):
        async for raw in process.stdout:
            line = raw.decode(errors="replace").strip()
            for url in re.findall(r"https?://[^\s\x1b]+", line):
                parsed = urlsplit(url)
                if parsed.netloc == self.authority and "token=" in parsed.query:
                    self._launch_token = parse_qs(parsed.query).get("token", [""])[0]
            safe_line = re.sub(r"([?&]token=)[^\s&\x1b]+", r"\1[REDACTED]", line)
            logger.info(f"dsh: {safe_line}")

    async def _watch(self):
        for attempt in range(self.settings.dsh_restart_limit + 1):
            await self.process.wait()
            if self.stopping:
                return
            if attempt == self.settings.dsh_restart_limit:
                logger.error("dsh stopped; restart limit reached")
                return
            logger.warning(f"dsh exited; restarting ({attempt + 1})")
            await asyncio.sleep(min(2**attempt, 10))
            try:
                await self._spawn()
            except Exception:
                logger.exception("dsh restart failed")
                # A failed readiness probe must not leave a running orphan.
                await self._terminate()

    async def _terminate(self):
        if self.process and self.process.returncode is None:
            with contextlib.suppress(ProcessLookupError):
                os.killpg(self.process.pid, signal.SIGTERM)
            try:
                await asyncio.wait_for(self.process.wait(), 5)
            except TimeoutError:
                with contextlib.suppress(ProcessLookupError):
                    os.killpg(self.process.pid, signal.SIGKILL)
                await self.process.wait()
        if self.reader:
            await self.reader

    async def stop(self):
        self.stopping = True
        if self.search_bridge:
            await self.search_bridge.stop()
            self.search_bridge = None
        if self.monitor:
            self.monitor.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self.monitor
        await self._terminate()
        if self.client:
            await self.client.close()

    def _headers(self, scope):
        # Never pass NiceTool bearer credentials to the attached service.
        excluded = _HOP | {
            b"host",
            b"authorization",
            b"content-length",
            b"origin",
            b"cookie",
            b"accept-encoding",
        }
        excluded.update({b"x-token", b"x-timestamp"})
        headers = [
            (k.decode("latin1"), v.decode("latin1"))
            for k, v in scope["headers"]
            if k.lower() not in excluded and not k.lower().startswith(b"sec-websocket-")
        ]
        if self._cookie:
            headers.append(("Cookie", self._cookie))
        origin = dict(scope["headers"]).get(b"origin")
        if origin:
            headers.append(("Origin", origin.decode("latin1")))
        headers.append(("Host", self.authority))
        if hasattr(self, "tenant_id"):
            headers.append(("Accept-Encoding", "identity"))
        return headers

    async def _identity(self, scope):
        if not auth_service.is_enabled():
            return 503, "请先启用 NiceTool 登录"
        try:
            user = await asyncio.to_thread(
                authenticate_connection, HTTPConnection(scope), allow_bearer=False
            )
        except (RuntimeError, SQLAlchemyError):
            return 503, "NiceTool 登录服务暂时不可用"
        if not user:
            return 401, "需要登录 NiceTool"
        if not user.is_active or user.must_change_password:
            return 403, "账号不可用或需要先修改密码"
        if hasattr(self, "tenant_id") and user.id != self.tenant_id:
            return 403, "登录账号已变更，请刷新工作台"
        scope.setdefault("state", {})["user"] = user
        if self.search_bridge:
            self.search_bridge.refresh(scope)
        return 200, ""

    async def _deny(self, scope, receive, send, status, detail):
        if scope["type"] == "websocket":
            await send(
                {"type": "websocket.close", "code": 4401 if status == 401 else 4403}
            )
            return
        if status == 401 and not scope["path"].startswith(self.prefix + "/api/"):
            gate = AuthMiddleware(lambda *_: None)
            await gate._unauthorized(Request(scope))(scope, receive, send)
        else:
            await JSONResponse({"detail": detail}, status_code=status)(
                scope, receive, send
            )

    async def _ensure_cookie(self):
        if self._cookie and asyncio.get_running_loop().time() < self._cookie_deadline:
            return
        async with self._cookie_lock:
            if (
                self._cookie
                and asyncio.get_running_loop().time() < self._cookie_deadline
            ):
                return
            for _ in range(30):
                if self._launch_token:
                    break
                await asyncio.sleep(0.1)
            if not self._launch_token:
                raise RuntimeError("Internal dsh authentication unavailable")
            async with self.client.get(
                self.upstream + "/",
                params={"token": self._launch_token},
                headers={"Host": self.authority},
                allow_redirects=False,
                timeout=aiohttp.ClientTimeout(total=5),
            ) as response:
                cookies = [
                    cookie
                    for name, cookie in response.cookies.items()
                    if re.fullmatch(r"dsh-auth-[A-Za-z0-9_-]{43}", name)
                ]
                if response.status != 303 or not cookies:
                    raise RuntimeError("Internal dsh authentication failed")
                self._cookie = "; ".join(
                    f"{cookie.key}={cookie.value}" for cookie in cookies if cookie.value
                )
                if not self._cookie:
                    raise RuntimeError("Internal dsh authentication failed")
                lifetime = min(
                    int(cookie["max-age"] or 60) for cookie in cookies if cookie.value
                )
                self._cookie_deadline = asyncio.get_running_loop().time() + max(
                    1, lifetime - 30
                )

    async def __call__(self, scope, receive, send):
        if scope["type"] not in {"http", "websocket"}:
            return
        status, detail = await self._identity(scope)
        if status != 200:
            await self._deny(scope, receive, send, status, detail)
            return
        if scope["path"].rstrip("/") in {
            self.prefix,
            self.prefix + "/index.html",
        } and "token" in parse_qs(scope.get("query_string", b"").decode("ascii")):
            await self._deny(scope, receive, send, 403, "请使用 NiceTool 登录入口")
            return
        if scope["type"] == "http" and scope["path"] == self.prefix:
            await RedirectResponse(self.public, status_code=307)(scope, receive, send)
            return
        origin = dict(scope["headers"]).get(b"origin", b"").decode("latin1")
        # Browser writes and sockets must originate at the configured public site.
        if origin and origin != self.origin:
            if scope["type"] == "websocket":
                await send({"type": "websocket.close", "code": 1008})
            else:
                await PlainTextResponse("Untrusted origin", 403)(scope, receive, send)
            return
        if not self.client or not self.process or self.process.returncode is not None:
            if scope["type"] == "websocket":
                await send({"type": "websocket.close", "code": 1013})
            else:
                await PlainTextResponse("AI workbench unavailable", 503)(
                    scope, receive, send
                )
            return
        try:
            await self._ensure_cookie()
        except (RuntimeError, ValueError, aiohttp.ClientError, TimeoutError):
            logger.warning(
                "dsh proxy unavailable: stage=authentication "
                f"user={getattr(self, 'tenant_id', None)} surface={self.prefix}"
            )
            await self._deny(scope, receive, send, 503, "AI 工作台暂时不可用")
            return
        # raw_path preserves percent-encoded resource names and query bytes.
        raw_path = scope.get("raw_path", scope["path"].encode())
        suffix = raw_path[len(self.prefix.encode()) :] or b"/"
        target = self.upstream + suffix.decode("ascii")
        if scope.get("query_string"):
            target += "?" + scope["query_string"].decode("ascii")
        from yarl import URL

        target = URL(target, encoded=True)
        try:
            if scope["type"] == "websocket":
                await self._websocket(target, scope, receive, send)
            else:
                await self._http(target, scope, receive, send)
        except (TimeoutError, aiohttp.ClientError):
            # Upstream URLs can contain the launch token: do not log exceptions.
            logger.warning("AI proxy connection interrupted")

    async def _http(self, target, scope, receive, send):
        """Release upstream streams as soon as the downstream browser leaves."""
        body_received = asyncio.Event()

        async def receive_body():
            event = await receive()
            if event["type"] == "http.disconnect" or (
                event["type"] == "http.request" and not event.get("more_body")
            ):
                body_received.set()
            return event

        async def disconnected():
            await body_received.wait()
            while True:
                event = await receive()
                if event["type"] == "http.disconnect":
                    return
                await asyncio.sleep(0)

        relay = asyncio.create_task(self._relay_http(target, scope, receive_body, send))
        watcher = asyncio.create_task(disconnected())
        try:
            done, _ = await asyncio.wait(
                {relay, watcher}, return_when=asyncio.FIRST_COMPLETED
            )
            if relay in done:
                await relay
        finally:
            relay.cancel()
            watcher.cancel()
            await asyncio.gather(relay, watcher, return_exceptions=True)

    async def _relay_http(self, target, scope, receive, send):
        started = False

        async def body():
            while True:
                event = await receive()
                if event["type"] == "http.disconnect":
                    raise asyncio.CancelledError
                if event.get("body"):
                    yield event["body"]
                if not event.get("more_body"):
                    break

        try:
            async with contextlib.AsyncExitStack() as stack:
                # Bound pool acquisition, request upload and response headers;
                # the response body may be an intentionally long-lived SSE stream.
                async with asyncio.timeout(_RESPONSE_HEADER_TIMEOUT):
                    response = await stack.enter_async_context(
                        self.client.request(
                            scope["method"],
                            target,
                            headers=self._headers(scope),
                            data=body(),
                            allow_redirects=False,
                        )
                    )
                headers = []
                for key, value in response.raw_headers:
                    if key.lower() in _HOP:
                        continue
                    if (
                        key.lower() == b"location"
                        and value.startswith(b"/")
                        and not value.startswith(b"//")
                    ):
                        value = self.public_prefix.encode() + value
                    if key.lower() == b"set-cookie":
                        continue  # Internal dsh credentials must never reach the browser.
                    headers.append((key, value))
                if (
                    hasattr(self, "tenant_id")
                    and response.status == 200
                    and "text/html" in response.headers.get("Content-Type", "")
                ):
                    html = await response.read()
                    # dsh persists drafts in origin-wide Storage. Namespace before
                    # any application module executes, including account switches.
                    script = (
                        f"<script>(()=>{{const p='nicetool-user-{self.tenant_id}:';"
                        "const s=Storage.prototype,g=s.getItem,t=s.setItem,r=s.removeItem,k=s.key;"
                        "s.getItem=function(n){return g.call(this,p+n)};"
                        "s.setItem=function(n,v){return t.call(this,p+n,v)};"
                        "s.removeItem=function(n){return r.call(this,p+n)};"
                        "s.key=function(i){const a=[];for(let j=0;j<this.length;j++){const n=k.call(this,j);if(n.startsWith(p))a.push(n.slice(p.length))}return a[i]??null};"
                        "s.clear=function(){const a=[];for(let j=0;j<this.length;j++){const n=k.call(this,j);if(n.startsWith(p))a.push(n)}a.forEach(n=>r.call(this,n))};"
                        "})();</script>"
                    )
                    search_base = getattr(self.settings, "nicetool_search_url", "") or (
                        self.settings.public_url.rstrip("/")
                        + self.settings.path_for("")
                    )
                    encoded = json.dumps(search_base).replace("<", "\\u003c")
                    script += (
                        f"<script>document.documentElement.dataset.nicetoolLanguage={json.dumps(language())};"
                        f"window.__NICETOOL_SEARCH_URL__={encoded};</script>"
                    )
                    html = html.replace(b"<head>", b"<head>" + script.encode(), 1)
                    headers = [
                        (k, v)
                        for k, v in headers
                        if k.lower()
                        not in {b"content-length", b"etag", b"cache-control"}
                    ]
                    headers.append((b"cache-control", b"no-store"))
                    await send(
                        {
                            "type": "http.response.start",
                            "status": 200,
                            "headers": headers,
                        }
                    )
                    await send({"type": "http.response.body", "body": html})
                    return
                await send(
                    {
                        "type": "http.response.start",
                        "status": response.status,
                        "headers": headers,
                    }
                )
                started = True
                checked_at = asyncio.get_running_loop().time()
                async for chunk in response.content.iter_any():
                    now = asyncio.get_running_loop().time()
                    if now - checked_at >= self.settings.dsh_auth_check_interval:
                        checked_at = now
                        status, _ = await self._identity(scope)
                        if status != 200:
                            break
                    await send(
                        {"type": "http.response.body", "body": chunk, "more_body": True}
                    )
                await send({"type": "http.response.body", "body": b""})
        except (TimeoutError, aiohttp.ClientError) as error:
            logger.warning(
                f"dsh proxy interrupted: stage={'stream' if started else 'response_headers'} "
                f"user={getattr(self, 'tenant_id', None)} surface={self.prefix} "
                f"error={type(error).__name__}"
            )
            if not started:
                await PlainTextResponse("AI workbench unavailable", 502)(
                    scope, receive, send
                )
            else:
                await send({"type": "http.response.body", "body": b""})

    async def _websocket(self, target, scope, receive, send):
        await receive()  # websocket.connect
        headers = self._headers(scope)
        if not any(key.lower() == "origin" for key, _ in headers):
            headers.append(("Origin", self.origin))
        try:
            async with self.client.ws_connect(
                target,
                headers=headers,
                protocols=scope.get("subprotocols", ()),
                max_msg_size=0,
            ) as upstream:
                await send(
                    {"type": "websocket.accept", "subprotocol": upstream.protocol}
                )

                disconnected = False
                login_status = 200

                async def upload():
                    nonlocal disconnected, login_status
                    while True:
                        event = await receive()
                        if event["type"] == "websocket.disconnect":
                            disconnected = True
                            return
                        status, _ = await self._identity(scope)
                        if status != 200:
                            login_status = status
                            return
                        if event.get("text") is not None:
                            await upstream.send_str(event["text"])
                        elif event.get("bytes") is not None:
                            await upstream.send_bytes(event["bytes"])

                async def download():
                    async for message in upstream:
                        if message.type == aiohttp.WSMsgType.TEXT:
                            await send({"type": "websocket.send", "text": message.data})
                        elif message.type == aiohttp.WSMsgType.BINARY:
                            await send(
                                {"type": "websocket.send", "bytes": message.data}
                            )

                async def check_login():
                    nonlocal login_status
                    while True:
                        await asyncio.sleep(self.settings.dsh_auth_check_interval)
                        status, _ = await self._identity(scope)
                        if status != 200:
                            login_status = status
                            return

                tasks = [
                    asyncio.create_task(upload()),
                    asyncio.create_task(download()),
                    asyncio.create_task(check_login()),
                ]
                try:
                    await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
                finally:
                    for task in tasks:
                        task.cancel()
                    await asyncio.gather(*tasks, return_exceptions=True)
                if not disconnected:
                    # Uvicorn may already have closed the transport during shutdown.
                    with contextlib.suppress(OSError, RuntimeError):
                        await send(
                            {
                                "type": "websocket.close",
                                "code": 1000
                                if login_status == 200
                                else 4401
                                if login_status == 401
                                else 4403,
                            }
                        )
        except aiohttp.ClientError:
            await send({"type": "websocket.close", "code": 1013})
