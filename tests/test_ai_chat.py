import asyncio
import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import httpx

from core.capabilities import ai


class ChatTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.requests = []
        self.respond = lambda body: "测试回复"
        client = httpx.AsyncClient
        for mock in (
            patch.object(
                ai.models,
                "read_config",
                return_value=SimpleNamespace(
                    model="demo", base_url="https://fixture.invalid/v1"
                ),
            ),
            patch.object(
                ai.models, "connection", return_value=("unused", "test-secret")
            ),
            patch.object(
                ai,
                "AsyncClient",
                side_effect=lambda **kw: client(
                    transport=httpx.MockTransport(self.handle), **kw
                ),
            ),
        ):
            mock.start()
            self.addCleanup(mock.stop)

    async def handle(self, request):
        self.assertEqual(request.url.path, "/v1/chat/completions")
        self.assertEqual(request.headers["authorization"], "Bearer test-secret")
        body = json.loads(request.content)
        self.requests.append(body)
        answer = self.respond(body)
        if asyncio.iscoroutine(answer):
            answer = await answer
        base = {"id": "test", "created": 1, "model": "demo"}
        if body.get("stream"):
            chunks = []
            for text in (answer[:2], answer[2:], ""):
                choice = {
                    "index": 0,
                    "delta": {"role": "assistant", "content": text},
                    "finish_reason": None if text else "stop",
                }
                chunks.append(
                    "data: "
                    + json.dumps(
                        dict(base, object="chat.completion.chunk", choices=[choice])
                    )
                )
            return httpx.Response(
                200,
                headers={"content-type": "text/event-stream"},
                text="\n\n".join(chunks + ["data: [DONE]"]) + "\n\n",
            )
        message = (
            answer
            if isinstance(answer, dict)
            else {"role": "assistant", "content": answer}
        )
        choice = {
            "index": 0,
            "message": message,
            "finish_reason": "tool_calls" if "tool_calls" in message else "stop",
        }
        return httpx.Response(
            200, json=dict(base, object="chat.completion", choices=[choice])
        )

    async def test_web_conversation_isolation(self):
        from uuid import uuid4
        from public.chat import Turn, stream, _history

        thread = uuid4()
        self.addCleanup(_history.clear)

        async def ask(user, tool, prompt):
            turn = Turn(conversation=thread, prompt=prompt, context={"month": prompt})
            with patch(
                "public.chat.require_user", return_value=SimpleNamespace(id=user)
            ):
                result = await stream(None, turn, (tool,))
            chunks = [json.loads(line) async for line in result.body_iterator]
            self.assertEqual(chunks[-1]["text"], "测试回复")
            return str(self.requests[-1]["messages"])

        await ask(1, "sales", "first question")
        self.assertIn("first question", await ask(1, "sales", "follow up"))
        self.assertNotIn("first question", await ask(2, "sales", "other user"))
        self.assertNotIn("first question", await ask(1, "orders", "other tool"))

    async def test_stream_history_context_and_clear(self):
        updates = []
        current = {"month": "July"}
        session = ai.session(context_provider=lambda: current)
        self.assertEqual(
            await session.chat("first", on_update=updates.append), "测试回复"
        )
        self.assertEqual(updates[-1], "测试回复")
        current["month"] = "June"
        await session.chat("second")
        messages = str(self.requests[-1]["messages"])
        for text in ("June", "first", "测试回复", "second"):
            self.assertIn(text, messages)
        self.assertNotIn("July", messages)
        await ai.chat("other")
        self.assertNotIn("first", str(self.requests[-1]))
        session.clear()
        await session.chat("again")
        self.assertNotIn("first", str(self.requests[-1]))

    async def test_tool_call(self):
        def total() -> int:
            """商品总额"""
            return 4321

        self.respond = lambda body: (
            "done"
            if len(self.requests) > 1
            else {
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {
                        "id": "a",
                        "type": "function",
                        "function": {"name": "total", "arguments": "{}"},
                    }
                ],
            }
        )
        self.assertEqual(await ai.chat("总额", tools=[total]), "done")
        self.assertIn("4321", str(self.requests[-1]["messages"]))

    async def test_cancel_and_retry(self):
        started = asyncio.Event()

        async def wait(body):
            started.set()
            await asyncio.sleep(30)

        self.respond = wait
        session = ai.session()
        task = asyncio.create_task(session.chat("cancelled", on_update=lambda _: None))
        await asyncio.wait_for(started.wait(), 5)
        with self.assertRaises(ai.ChatError):
            await session.chat("busy")
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.respond = lambda body: "done"
        await session.chat("next")
        self.assertNotIn("cancelled", str(self.requests[-1]))

    async def test_no_configuration(self):
        ai.models.connection.side_effect = ai.models.ModelConfigError(
            "管理员尚未启用共享 AI 模型"
        )
        with self.assertRaisesRegex(ai.ChatError, "管理员"):
            await ai.chat("test")
        self.assertFalse(self.requests)

    async def test_compaction_preserves_recent_turns(self):
        session = ai.session()
        for index in range(12):
            await session.chat(f"order-{index}: " + "data " * 1500)
        await session.chat("latest")
        messages = str(self.requests[-1]["messages"])
        self.assertNotIn("order-0:", messages)
        self.assertIn("order-11:", messages)
        self.assertIn("latest", messages)
        self.assertGreater(len(self.requests), 13)

    async def test_failure_is_safe_and_retryable(self):
        def fail(body):
            raise RuntimeError("test-secret")

        self.respond = fail
        session = ai.session()
        with self.assertRaises(ai.ChatError) as caught:
            await session.chat("failed")
        self.assertNotIn("test-secret", str(caught.exception))
        self.respond = lambda body: "done"
        self.assertEqual(await session.chat("retry"), "done")
        self.assertNotIn("failed", str(self.requests[-1]))

    async def test_rejects_oversized_context_before_sending(self):
        with self.assertRaisesRegex(ai.ChatError, "上下文过大"):
            await ai.chat("sample", context="x" * 16001)
        self.assertFalse(self.requests)

    async def test_login_required_before_reading_key(self):
        from fastapi import HTTPException

        from public.web import chat

        with patch("public.web.require_user", side_effect=HTTPException(401)):
            with self.assertRaises(HTTPException):
                await chat(None, {"prompt": "test"})
        ai.models.read_config.assert_not_called()
        self.assertFalse(self.requests)
