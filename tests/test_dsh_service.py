import asyncio
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import aiohttp
from aiohttp import web

from core.dsh_service import DshService


def config(home, port=3089):
    return SimpleNamespace(
        public_url="http://localhost:8000",
        path_for=lambda path: "/portal" + path,
        dsh_port=port,
        dsh_home=home,
        dsh_template_home="/nonexistent",
        dsh_command="dsh",
        dsh_startup_timeout=1,
        dsh_restart_limit=0,
        dsh_auth_check_interval=0.1,
    )


class ProxyTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.service = DshService(config(self.temp.name))
        self.service._identity = AsyncMock(return_value=(200, ""))
        self.service._cookie = "internal-cookie=private"
        self.service._cookie_deadline = float("inf")
        self.seen = []
        self.stream_gate = asyncio.Event()

        async def handler(request):
            self.seen.append(
                (request.path_qs, dict(request.headers), await request.read())
            )
            if request.path == "/" and request.query.get("token") == "private-token":
                return web.Response(
                    status=303,
                    headers={
                        "Set-Cookie": "dsh-auth-"
                        + "a" * 43
                        + "=internal-auth; Path=/; Max-Age=3600"
                    },
                )
            if request.path == "/socket":
                socket = web.WebSocketResponse()
                await socket.prepare(request)
                async for message in socket:
                    await socket.send_str(message.data)
                return socket
            if request.path == "/stream":
                response = web.StreamResponse(
                    headers={"Content-Type": "text/event-stream"}
                )
                await response.prepare(request)
                await response.write(b"data: ready\n\n")
                await self.stream_gate.wait()
                return response
            if request.path == "/stalled":
                await self.stream_gate.wait()
                return web.Response(body=b"late")
            return web.Response(
                body=b"streamed",
                status=303,
                headers=[
                    ("Location", "/target"),
                    ("Set-Cookie", "dsh-auth-test=value; Path=/; HttpOnly"),
                ],
            )

        app = web.Application()
        app.router.add_route("*", "/{path:.*}", handler)
        self.runner = web.AppRunner(app)
        await self.runner.setup()
        site = web.TCPSite(self.runner, "127.0.0.1", 0)
        await site.start()
        port = site._server.sockets[0].getsockname()[1]
        self.service.upstream = f"http://127.0.0.1:{port}"
        self.service.client = aiohttp.ClientSession(auto_decompress=False)
        self.service.process = SimpleNamespace(returncode=None)

    async def asyncTearDown(self):
        self.stream_gate.set()
        await self.service.client.close()
        await self.runner.cleanup()
        self.temp.cleanup()

    async def request(self, path, headers=()):
        output = []

        async def receive():
            return {"type": "http.request", "body": b"payload"}

        async def send(event):
            output.append(event)

        scope = {
            "type": "http",
            "method": "POST",
            "path": path,
            "raw_path": path.encode(),
            "query_string": b"q=a%2Fb",
            "headers": list(headers),
        }
        await self.service(scope, receive, send)
        return output

    async def test_disconnected_stream_releases_pool_slot_for_next_request(self):
        await self.service.client.close()
        connector = aiohttp.TCPConnector(limit=1)
        self.service.client = aiohttp.ClientSession(connector=connector)
        for _ in range(3):
            received = asyncio.Queue()
            await received.put({"type": "http.request", "body": b""})
            started = asyncio.Event()

            async def send(event, started=started):
                if event["type"] == "http.response.body" and event.get("body"):
                    started.set()

            scope = {"method": "GET", "headers": []}
            task = asyncio.create_task(
                self.service._http(
                    self.service.upstream + "/stream", scope, received.get, send
                )
            )
            try:
                await asyncio.wait_for(started.wait(), 2)
                await received.put({"type": "http.disconnect"})
                await asyncio.wait_for(task, 2)
                self.assertEqual(len(connector._acquired), 0)
                result = await asyncio.wait_for(
                    self.request("/portal/ai/resource"), 2
                )
                self.assertEqual(result[0]["status"], 303)
            finally:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)

    async def test_stalled_headers_return_error_and_release_connection(self):
        with patch("core.dsh_service._RESPONSE_HEADER_TIMEOUT", 0.05):
            result = await asyncio.wait_for(
                self.request("/portal/ai/stalled"), 2
            )
        self.assertEqual(result[0]["status"], 502)
        self.assertEqual(len(self.service.client.connector._acquired), 0)

    async def test_header_timeout_does_not_limit_healthy_stream_lifetime(self):
        received = asyncio.Queue()
        await received.put({"type": "http.request", "body": b""})
        started = asyncio.Event()

        async def send(event):
            if event["type"] == "http.response.body" and event.get("body"):
                started.set()

        with patch("core.dsh_service._RESPONSE_HEADER_TIMEOUT", 0.05):
            task = asyncio.create_task(
                self.service._http(
                    self.service.upstream + "/stream",
                    {"method": "GET", "headers": []},
                    received.get,
                    send,
                )
            )
            try:
                await asyncio.wait_for(started.wait(), 2)
                await asyncio.sleep(0.1)
                self.assertFalse(task.done())
                await received.put({"type": "http.disconnect"})
                await asyncio.wait_for(task, 2)
            finally:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)

    async def test_gateway_strips_public_prefix_but_redirects_keep_it(self):
        # Browser /portal/ai/resource -> gateway -> backend /ai/resource.
        self.service.prefix = "/ai"
        self.service.public = "http://localhost:8000/portal/ai/"
        self.service.public_prefix = "/portal/ai"
        result = await self.request("/ai/resource")
        self.assertEqual(self.seen[0][0], "/resource?q=a%2Fb")
        self.assertEqual(
            dict(result[0]["headers"])[b"Location"], b"/portal/ai/target"
        )
        result = await self.request("/ai")
        self.assertEqual(result[0]["status"], 307)
        self.assertEqual(
            dict(result[0]["headers"])[b"location"], self.service.public.encode()
        )

    async def test_stream_prefix_cookie_redirect_and_credential_isolation(self):
        cookie = "dsh-auth-" + "a" * 43 + "=signed"
        result = await self.request(
            "/portal/ai/resource",
            [
                (b"cookie", ("platform=private; " + cookie).encode()),
                (b"authorization", b"Bearer secret"),
                (b"x-token", b"gateway-secret"),
                (b"x-timestamp", b"123"),
            ],
        )
        self.assertEqual(self.seen[0][0], "/resource?q=a%2Fb")
        self.assertEqual(self.seen[0][2], b"payload")
        self.assertNotIn("Authorization", self.seen[0][1])
        self.assertNotIn("X-Token", self.seen[0][1])
        self.assertNotIn("X-Timestamp", self.seen[0][1])
        self.assertEqual(self.seen[0][1]["Cookie"], "internal-cookie=private")
        headers = dict(result[0]["headers"])
        self.assertEqual(headers[b"Location"], b"/portal/ai/target")
        self.assertNotIn(b"Set-Cookie", headers)
        self.assertEqual(
            b"".join(event.get("body", b"") for event in result), b"streamed"
        )

    async def test_internal_auth_exchange_is_shared_and_browser_receives_no_cookie(
        self,
    ):
        self.service._cookie = ""
        self.service._launch_token = "private-token"
        await asyncio.gather(*(self.service._ensure_cookie() for _ in range(5)))
        self.assertEqual(len(self.seen), 1)
        self.assertIn("internal-auth", self.service._cookie)
        result = await self.request("/portal/ai/resource")
        self.assertNotIn(b"Set-Cookie", dict(result[0]["headers"]))

    async def test_cross_origin_and_unavailable(self):
        result = await self.request(
            "/portal/ai/", [(b"origin", b"https://evil.example")]
        )
        self.assertEqual(result[0]["status"], 403)
        self.service.process.returncode = 1
        self.assertEqual((await self.request("/portal/ai/"))[0]["status"], 503)
        self.assertFalse(self.seen)

    async def test_websocket_roundtrip(self):
        incoming = asyncio.Queue()
        await incoming.put({"type": "websocket.connect"})
        output = []

        async def send(event):
            output.append(event)
            if event["type"] == "websocket.accept":
                await incoming.put({"type": "websocket.receive", "text": "hello"})
            if event["type"] == "websocket.send":
                await incoming.put({"type": "websocket.disconnect", "code": 1000})

        await asyncio.wait_for(
            self.service(
                {
                    "type": "websocket",
                    "path": "/portal/ai/socket",
                    "headers": [(b"origin", b"http://localhost:8000")],
                    "query_string": b"",
                    "subprotocols": [],
                },
                incoming.get,
                send,
            ),
            3,
        )
        self.assertIn({"type": "websocket.send", "text": "hello"}, output)
        self.assertFalse(any(event["type"] == "websocket.close" for event in output))

    async def test_launch_token_saved_privately_and_redacted(self):
        stream = asyncio.StreamReader()
        stream.feed_data(
            b"open http://localhost:8000/portal/ai/?token=private-token\n"
        )
        stream.feed_eof()
        await self.service._read_output(SimpleNamespace(stdout=stream))
        target = Path(self.temp.name) / "nicetool-login-url.txt"
        self.assertEqual(self.service._launch_token, "private-token")
        self.assertFalse(target.exists())


class LifecycleTests(unittest.IsolatedAsyncioTestCase):
    async def test_child_ready_restart_shutdown_and_port_reuse(self):
        import os
        import signal
        import socket
        import sys

        with tempfile.TemporaryDirectory() as home:
            script = Path(home) / "fake-dsh"
            script.write_text(
                f"#!{sys.executable}\n"
                + """
import sys
from http.server import HTTPServer, BaseHTTPRequestHandler
args=sys.argv
port=int(args[args.index('--port')+1])
class Handler(BaseHTTPRequestHandler):
 def do_GET(self):
  self.send_response(401);self.end_headers()
 def log_message(self,*args):pass
server=HTTPServer(('127.0.0.1',port),Handler)
server.serve_forever()
"""
            )
            script.chmod(0o700)
            with socket.socket() as probe:
                probe.bind(("127.0.0.1", 0))
                port = probe.getsockname()[1]
            settings = config(home, port)
            settings.dsh_command = str(script)
            settings.dsh_startup_timeout = 5
            settings.dsh_restart_limit = 1
            service = DshService(settings)
            try:
                await service.start()
                first = service.process.pid
                os.kill(first, signal.SIGTERM)
                for _ in range(60):
                    if (
                        service.process.pid != first
                        and service.process.returncode is None
                    ):
                        break
                    await asyncio.sleep(0.1)
                self.assertNotEqual(first, service.process.pid)
            finally:
                await service.stop()
            self.assertIsNotNone(service.process.returncode)
            second = DshService(settings)
            try:
                await second.start()
            finally:
                await second.stop()


if __name__ == "__main__":
    unittest.main()
