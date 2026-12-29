"""Run inside the Linux image: docker run ... python - < this_file.

Uses isolated SQLite users, real login cookies, real dsh processes, and denies
Landlock syscalls in this test and all descendants to emulate older nodes.
"""

import asyncio
import ctypes
import importlib.util
import json
import os
import socket
import subprocess
import tempfile
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path

try:
    import uvloop
except ImportError:
    uvloop = None


def deny_landlock():
    class Filter(ctypes.Structure):
        _fields_ = [
            ("code", ctypes.c_ushort),
            ("jt", ctypes.c_ubyte),
            ("jf", ctypes.c_ubyte),
            ("k", ctypes.c_uint),
        ]

    class Program(ctypes.Structure):
        _fields_ = [("length", ctypes.c_ushort), ("filters", ctypes.POINTER(Filter))]

    filters = (Filter * 5)(
        Filter(0x20, 0, 0, 0),
        Filter(0x35, 0, 2, 444),
        Filter(0x25, 1, 0, 446),
        Filter(0x06, 0, 0, 0x50000 | 38),
        Filter(0x06, 0, 0, 0x7FFF0000),
    )
    libc = ctypes.CDLL(None, use_errno=True)
    assert libc.prctl(38, 1, 0, 0, 0) == 0
    assert libc.prctl(22, 2, ctypes.byref(Program(5, filters)), 0, 0) == 0
    assert libc.syscall(444, 0, 0, 1) == -1 and ctypes.get_errno() == 38


async def main():
    loop = type(asyncio.get_running_loop()).__module__
    if uvloop is not None:
        assert loop.startswith("uvloop")
    print("Running account isolation integration with", loop, flush=True)
    deny_landlock()
    with tempfile.TemporaryDirectory(prefix="dsh-accounts-") as temp:
        root = Path(temp)
        # The tenant must traverse the test container's temporary parent.
        root.chmod(0o755)
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        base = f"http://127.0.0.1:{port}"
        os.environ.update(
            STORAGE_SECRET="shared-model-local-test-only-" * 3,
            DEEPSEEK_API_KEY="sk-shared-model-local-only",
            AUTH_ENABLED="true",
            AUTH_PROVIDER_PROFILE="oidc",
            AUTH_JWT_SECRET="isolated-test-only-" * 4,
            AUTH_REQUIRE_HTTPS_COOKIE="false",
            AUTH_COOKIE_NAME="dsh_accounts_test",
            PUBLIC_URL=base,
            PROJECT_PATH="/portal",
            DSH_HOME=str(root / "dsh"),
            NICETOOL_SEARCH_TOKEN="fixture-only",
            NICETOOL_ANALYSIS_TOKEN="fixture-only",
        )
        import aiohttp
        import uvicorn
        from fastapi import FastAPI
        from sqlmodel import Session, create_engine
        from starlette.middleware.sessions import SessionMiddleware

        import core.auth.service as auth_module
        from core.auth.middleware import AuthMiddleware
        from core.auth.service import auth_service
        from core.dsh_pool import DshPool
        from core.settings import settings
        from models.auth import AuthUser

        engine = create_engine(
            "sqlite:///" + str(root / "users.db"),
            connect_args={"check_same_thread": False},
        )
        AuthUser.__table__.create(engine)

        class LocalDB:
            @contextmanager
            def session_scope(self):
                with Session(engine) as session:
                    try:
                        yield session
                        session.commit()
                    except BaseException:
                        session.rollback()
                        raise

        auth_module.db_manager = LocalDB()
        from types import SimpleNamespace

        from aiohttp import web

        from models.ai_model import AiModelConfig, AiModelUpdate
        from service import ai_model_service as model_service

        AiModelConfig.__table__.create(engine)
        model_service.db_manager = LocalDB()
        admin = SimpleNamespace(
            role="admin", is_active=True, must_change_password=False
        )
        model_service.save_config(
            admin,
            AiModelUpdate(
                base_url="https://model.test/v1",
                model="mock-shared",
                api_key=os.environ["DEEPSEEK_API_KEY"],
            ),
        )
        model_calls = []

        async def model_endpoint(request):
            body = await request.json()
            assert (
                request.headers.get("Authorization")
                == "Bearer sk-shared-model-local-only"
            )
            model_calls.append(body)
            response = web.StreamResponse(headers={"Content-Type": "text/event-stream"})
            await response.prepare(request)
            for delta, reason in [
                ({"role": "assistant", "content": "SERVER_SHARED_REPLY_927"}, None),
                ({}, "stop"),
            ]:
                chunk = {
                    "id": "chatcmpl-test",
                    "object": "chat.completion.chunk",
                    "created": 1,
                    "model": "mock-shared",
                    "choices": [{"index": 0, "delta": delta, "finish_reason": reason}],
                }
                await response.write(("data: " + json.dumps(chunk) + "\n\n").encode())
            await response.write(b"data: [DONE]\n\n")
            await response.write_eof()
            return response

        model_app = web.Application()
        model_app.router.add_post("/chat/completions", model_endpoint)
        model_runner = web.AppRunner(model_app, access_log=None)
        await model_runner.setup()
        model_site = web.TCPSite(model_runner, "127.0.0.1", 0)
        await model_site.start()
        model_port = model_site._server.sockets[0].getsockname()[1]
        original_connection = model_service.connection

        def model_connection(config):
            _, key = original_connection(config)
            return f"http://127.0.0.1:{model_port}/chat/completions", key

        model_service.connection = model_connection
        with Session(engine) as session:
            for name in ["first", "second"]:
                session.add(
                    AuthUser(
                        subject="test:" + name,
                        username=name,
                        role="user",
                        is_active=True,
                        must_change_password=False,
                        password_hash=auth_service.hash_password(
                            "Local-Accounts-Test-2026"
                        ),
                    )
                )
            session.commit()
        search_surface = os.environ.get("TEST_SEARCH_SURFACE") == "1"
        surface = (
            "/portal/tool-search" if search_surface else "/portal/ai"
        )
        legacy_workspace = (
            Path(settings.dsh_home)
            / ("search" if search_surface else "")
            / "users/1/workspace"
        )
        legacy_workspace.mkdir(parents=True)
        (legacy_workspace / "legacy.txt").write_text("legacy user one")
        pool = DshPool(settings, search_only=search_surface)

        @asynccontextmanager
        async def lifespan(_app):
            await pool.start()
            try:
                yield
            finally:
                await pool.stop()

        app = FastAPI(lifespan=lifespan)
        app.add_middleware(AuthMiddleware)
        app.add_middleware(SessionMiddleware, secret_key="test-only-session")
        spec = importlib.util.spec_from_file_location(
            "isolated_auth_routes", "/app/public/api/auth_api.py"
        )
        routes = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(routes)
        app.include_router(routes.router, prefix="/portal")
        app.mount(surface, pool)
        server = uvicorn.Server(
            uvicorn.Config(
                app,
                host="127.0.0.1",
                port=port,
                log_level="warning",
                timeout_graceful_shutdown=2,
            )
        )
        task = asyncio.create_task(server.serve())
        while not server.started:
            if task.done():
                await task
            await asyncio.sleep(0.02)
        clients = [
            aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar(unsafe=True))
            for _ in range(2)
        ]

        async def rpc(client, endpoint, args):
            async with client.post(
                base + surface + "/api/" + endpoint,
                json={
                    "type": "client-request",
                    "rpcId": "check",
                    "method": endpoint,
                    "payload": {"args": args},
                },
            ) as response:
                assert response.status == 200, (response.status, await response.text())
                return (await response.json())["result"]

        def value(result):
            assert result["ok"], result
            return result["value"]

        def rejected(result):
            assert not result["ok"], result

        try:
            sessions, workspaces, homes = [], [], []
            for uid, (client, username) in enumerate(
                zip(clients, ["first", "second"]), 1
            ):
                async with client.post(
                    base + "/portal/auth/login",
                    data={
                        "login": username,
                        "password": "Local-Accounts-Test-2026",
                        "return_to": surface + "/",
                    },
                    allow_redirects=False,
                ) as response:
                    assert response.status == 303, response.status
                async with client.get(base + surface + "/") as response:
                    assert response.status == 200, (
                        response.status,
                        await response.text(),
                    )
                    assert f"nicetool-user-{uid}:" in await response.text()
                home = pool.instances[uid]["service"].home
                homes.append(home)
                if uid == 1:
                    assert (
                        home / "workspace/legacy.txt"
                    ).read_text() == "legacy user one"
                    assert legacy_workspace.resolve() == home / "workspace"
                workspaces.append(
                    value(await rpc(client, "workspace/initializeDefault", {}))[
                        "workspace"
                    ]
                )
                sessions.append(
                    value(
                        await rpc(
                            client,
                            "session/create",
                            {
                                "request": {
                                    "cwd": str(home / "workspace"),
                                    "agentPreset": "standard"
                                    if search_surface
                                    else "nicetool",
                                }
                            },
                        )
                    )["sessionId"]
                )
                secret = home / "workspace/private.txt"
                secret.write_text("PRIVATE-" + username)
                os.chown(secret, *pool.instances[uid]["service"].system_identity)
                secret.chmod(0o644)  # deliberately readable: guard still must isolate
                osuid, osgid = pool.instances[uid]["service"].system_identity
                result = await asyncio.to_thread(
                    subprocess.run,
                    ["/bin/chmod", "755", str(home), str(home / "workspace")],
                    user=osuid,
                    group=osgid,
                    extra_groups=[],
                    capture_output=True,
                    check=False,
                )
                assert result.returncode == 0, result.stderr
            for index, client in enumerate(clients):
                uid, other = index + 1, 1 - index
                svc = pool.instances[uid]["service"]
                own, foreign = homes[index], homes[other]
                rows = value(await rpc(client, "session/list", {"_request": {}}))[
                    "items"
                ]
                assert sessions[index] in [row["sessionId"] for row in rows]
                assert sessions[other] not in [row["sessionId"] for row in rows]
                value(
                    await rpc(
                        client,
                        "session/page",
                        {
                            "request": {
                                "address": {
                                    "kind": "session",
                                    "sessionId": sessions[index],
                                }
                            }
                        },
                    )
                )
                rejected(
                    await rpc(
                        client,
                        "session/page",
                        {
                            "request": {
                                "address": {
                                    "kind": "session",
                                    "sessionId": sessions[other],
                                }
                            }
                        },
                    )
                )
                rejected(
                    await rpc(
                        client,
                        "workspace/rename",
                        {
                            "request": {
                                "workspaceId": workspaces[other]["workspaceId"],
                                "title": "FORBIDDEN",
                            }
                        },
                    )
                )
                args = {
                    "workspaceFileScopeId": sessions[index],
                    "path": str(own / "workspace/private.txt"),
                    "range": {"offset": 1, "limit": 10},
                }
                assert value(await rpc(client, "workspaceFiles/read", args))[
                    "text"
                ].startswith("PRIVATE-")
                link = own / "workspace/escape"
                link.symlink_to(foreign / "workspace/private.txt")
                for path in [
                    str(foreign / "workspace/private.txt"),
                    str(link),
                    str(
                        own
                        / f"workspace/../../../{other + 1}/data/workspace/private.txt"
                    ),
                ]:
                    args["path"] = path
                    rejected(await rpc(client, "workspaceFiles/read", args))
                # Direct subprocess execution proves OS enforcement beyond RPC.
                osuid, osgid = svc.system_identity
                for target, allowed in [
                    (own / "workspace/private.txt", True),
                    (foreign / "workspace/private.txt", False),
                    (link, False),
                    (foreign / "profiles", False),
                    (Path("/app/.env.prod"), False),
                ]:
                    result = await asyncio.to_thread(
                        subprocess.run,
                        ["/bin/cat", str(target)]
                        if target.is_file()
                        else ["/bin/ls", str(target)],
                        user=osuid,
                        group=osgid,
                        extra_groups=[],
                        capture_output=True,
                        check=False,
                    )
                    assert (result.returncode == 0) == allowed, (target, result.stderr)
                status = Path(f"/proc/{svc.process.pid}/status").read_text()
                assert f"Uid:\t{osuid}\t{osuid}" in status, status
                fields = dict(
                    line.split(":", 1) for line in status.splitlines() if ":" in line
                )
                assert (
                    fields["Groups"].strip() == ""
                    and fields["NoNewPrivs"].strip() == "1"
                ), status
                assert int(fields["CapEff"].strip(), 16) == 0, status
                async with client.ws_connect(
                    base + surface + "/api/remote.mux", headers={"Origin": base}
                ):
                    pass
                # An account cannot undo its root-owned outer guard.
                result = await asyncio.to_thread(
                    subprocess.run,
                    ["/bin/chmod", "755", str(own.parent)],
                    user=osuid,
                    group=osgid,
                    extra_groups=[],
                    capture_output=True,
                    check=False,
                )
                assert result.returncode != 0
                print(
                    f"User {uid}: own session/file OK; foreign session/workspace/files/symlinks denied; uid={osuid}; no-new-privs and private guard OK"
                )
            # Shared ancestor read permissions are scoped to provisioned groups.
            for ancestor in (
                Path(pool.settings.dsh_home),
                Path(pool.settings.dsh_home) / "users",
            ):
                assert not ancestor.stat().st_mode & 0o004
                outsider = await asyncio.to_thread(
                    subprocess.run,
                    ["/bin/ls", str(ancestor)],
                    user=65534,
                    group=65534,
                    extra_groups=[],
                    capture_output=True,
                    check=False,
                )
                assert outsider.returncode != 0
            # Exercise the real dsh provider, not only the Python model proxy.
            for index, client in enumerate(clients):
                value(
                    await rpc(
                        client,
                        "session/prompt",
                        {
                            "request": {
                                "requestId": "shared-model-" + str(index),
                                "sessionId": sessions[index],
                                "mode": "queue",
                                "content": [
                                    {"type": "text", "text": "Reply SHARED_MODEL_OK"},
                                    {
                                        "type": "image",
                                        "mediaType": "image/png",
                                        "name": "local-test.png",
                                        "data": "iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAYAAABytg0kAAAAEUlEQVR4nGMwTjvzH4QZYAwAUI4JkSB8NsUAAAAASUVORK5CYII=",
                                    },
                                ],
                            }
                        },
                    )
                )
                for _ in range(150):
                    page = value(
                        await rpc(
                            client,
                            "session/page",
                            {
                                "request": {
                                    "address": {
                                        "kind": "session",
                                        "sessionId": sessions[index],
                                    }
                                }
                            },
                        )
                    )
                    if "SERVER_SHARED_REPLY_927" in json.dumps(page) and model_calls:
                        break
                    await asyncio.sleep(0.1)
                else:
                    raise AssertionError(
                        "Shared model reply not received: " + str(page)
                    )
                svc = pool.instances[index + 1]["service"]
                env_result = await asyncio.to_thread(
                    subprocess.run,
                    ["/bin/cat", f"/proc/{svc.process.pid}/environ"],
                    user=svc.system_identity[0],
                    group=svc.system_identity[1],
                    extra_groups=[],
                    capture_output=True,
                    check=False,
                )
                assert env_result.returncode == 0, env_result.stderr
                assert b"sk-shared-model-local-only" not in env_result.stdout
                for path in svc.home.rglob("*"):
                    if (
                        path.is_file()
                        and not path.is_symlink()
                        and "node_modules" not in path.parts
                    ):
                        assert b"sk-shared-model-local-only" not in path.read_bytes(), (
                            path
                        )
            assert len(model_calls) >= 2 and all(
                call["model"] == "mock-shared" for call in model_calls
            )
            image_calls = [
                call
                for call in model_calls
                if any(
                    isinstance(message.get("content"), list)
                    and any(
                        part.get("type") == "image_url" for part in message["content"]
                    )
                    for message in call.get("messages", [])
                )
            ]
            assert len(image_calls) >= 2, (
                "Image messages did not reach the shared model"
            )
            print("TWO_REAL_DSH_USERS_IMAGE_MODEL_REQUEST_PASS")
            print("TWO_REAL_DSH_USERS_SHARED_MODEL_WITHOUT_KEY_EXPOSURE_PASS")
            # Real logout endpoint must revoke captured login, including active sockets.
            for uid, client in enumerate(clients, 1):
                bridge = pool.instances[uid]["service"].search_bridge
                assert bridge and bridge.scope
                saved_scope = bridge.scope
                async with client.get(
                    base + "/portal/auth/logout", allow_redirects=False
                ) as response:
                    assert response.status == 307 or response.status == 302
                bridge.refresh(saved_scope)
                async with client.get(
                    bridge.url + "/api/tool-discovery/search",
                    headers={"Authorization": "Bearer " + bridge.token},
                ) as response:
                    assert response.status == 401, response.status
            print("REAL_LOGIN_LOGOUT_REVOKES_BOTH_SEARCH_BRIDGES_PASS")
            # Restart/reuse persistent storage under the same stable OS identity.
            for client in clients:
                await client.close()
            await pool.stop()
            a = await pool._instance(1)
            assert a["service"].home == homes[0]
            assert (homes[0] / "workspace/private.txt").exists()
            print("TWO_REAL_LOGINS_OS_ACCOUNT_ISOLATION_PASS_WITH_LANDLOCK_DISABLED")
        finally:
            for client in clients:
                await client.close()
            server.should_exit = True
            await task
            await model_runner.cleanup()
            engine.dispose()


if __name__ == "__main__":
    (uvloop or asyncio).run(main())
