"""Authenticated, page-scoped conversations backed by the shared AI Harness."""

import asyncio
import json
from collections import OrderedDict
from time import monotonic
from uuid import UUID

from fastapi import HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from core.auth.dependencies import require_user
from core.capabilities.ai import ChatError, session


class Turn(BaseModel):
    conversation: UUID
    prompt: str = Field(max_length=8000)
    context: dict | None = None
    instructions: str = Field(default="", max_length=2000)


_history = OrderedDict()


async def stream(request: Request, body: Turn, scope: tuple):
    key = (require_user(request).id, scope, body.conversation)
    now = monotonic()
    for old, (stamp, chat) in list(_history.items()):
        if now - stamp > 3600 and not chat.busy:
            del _history[old]
    if key not in _history:
        if len(_history) >= 256:
            idle = next((k for k, (_, chat) in _history.items() if not chat.busy), None)
            if idle is None:
                raise HTTPException(503, "会话繁忙")
            del _history[idle]
        _history[key] = (now, session(instructions=body.instructions))
    _, chat = _history[key]
    if chat.busy:
        raise HTTPException(409, "当前会话正在回复")
    chat.context = body.context
    _history[key] = (now, chat)
    _history.move_to_end(key)

    async def events():
        queue = asyncio.Queue()

        async def generate():
            try:
                answer = await chat.chat(
                    body.prompt, on_update=lambda text: queue.put_nowait({"text": text})
                )
                queue.put_nowait({"text": answer})
            except ChatError as exc:
                queue.put_nowait({"error": str(exc)})
            finally:
                queue.put_nowait(None)

        task = asyncio.create_task(generate())
        try:
            while (item := await queue.get()) is not None:
                yield json.dumps(item, ensure_ascii=False) + "\n"
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    return StreamingResponse(
        events(),
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )
