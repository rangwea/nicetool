"""Per-user, per-release ASGI workers for trusted tools (Unix only)."""

import asyncio
import hashlib
import os
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

import httpx
from fastapi import HTTPException


@dataclass
class Worker:
    process: asyncio.subprocess.Process
    directory: TemporaryDirectory
    socket: Path
    used: float
    fingerprint: bytes
    active: int = 0

    async def stop(self):
        if self.process.returncode is None:
            self.process.terminate()
            try:
                await asyncio.wait_for(self.process.wait(), 3)
            except TimeoutError:
                self.process.kill()
                await self.process.wait()
        self.directory.cleanup()


class Pool:
    def __init__(self):
        self.entries = {}
        self.lock = asyncio.Lock()
        self.reaper = None

    async def reap(self):
        while True:
            await asyncio.sleep(30)
            async with self.lock:
                for key, worker in list(self.entries.items()):
                    if not worker.active and monotonic() - worker.used > 300:
                        await self.entries.pop(key).stop()

    async def close(self):
        if self.reaper:
            self.reaper.cancel()
            await asyncio.gather(self.reaper, return_exceptions=True)
            self.reaper = None
        await asyncio.gather(*(w.stop() for w in self.entries.values()))
        self.entries.clear()

    async def discard(self, key):
        async with self.lock:
            worker = self.entries.pop(key, None)
        if worker:
            await worker.stop()

    async def acquire(self, key, files, log, resources=b"{}"):
        fingerprint = hashlib.sha256(resources).digest()
        async with self.lock:
            if not self.reaper:
                self.reaper = asyncio.create_task(self.reap())
            worker = self.entries.get(key)
            if worker and worker.process.returncode is not None:
                await self.entries.pop(key).stop()
                worker = None
            if worker and worker.fingerprint != fingerprint:
                if worker.active:
                    raise HTTPException(409, "工具资源已更新，请稍后重试")
                await self.entries.pop(key).stop()
                worker = None
            if not worker:
                if len(self.entries) >= 12:
                    idle = [k for k, w in self.entries.items() if not w.active]
                    if not idle:
                        raise HTTPException(503, "工具运行繁忙")
                    await self.entries.pop(
                        min(idle, key=lambda k: self.entries[k].used)
                    ).stop()
                directory = TemporaryDirectory(dir="/tmp", prefix="nt-")
                root = Path(directory.name)
                for name, content in files.items():
                    (root / name).write_text(content, encoding="utf-8")
                sdk = Path(__file__).with_name("worker_sdk")
                core = root / "core"
                core.mkdir()
                (core / "__init__.py").touch()
                for helper in ("enum_config.py", "variable_manager.py"):
                    shutil.copyfile(sdk.parents[1] / "core" / helper, core / helper)
                shutil.copyfile(
                    sdk / "datasource_manager.py", core / "datasource_manager.py"
                )
                shutil.copyfile(sdk / "resources.py", root / "service.py")
                socket = root / "app.sock"
                log.parent.mkdir(parents=True, exist_ok=True)
                with log.open("ab") as output:
                    process = await asyncio.create_subprocess_exec(
                        sys.executable,
                        "-I",
                        "-u",
                        str(sdk / "runner.py"),
                        stdin=asyncio.subprocess.PIPE,
                        cwd=root,
                        env={"PATH": os.defpath},
                        stdout=output,
                        stderr=output,
                    )
                worker = Worker(process, directory, socket, monotonic(), fingerprint)
                try:
                    process.stdin.write(resources)
                    await asyncio.wait_for(process.stdin.drain(), 10)
                    process.stdin.close()
                except BaseException:
                    await worker.stop()
                    raise
                self.entries[key] = worker
            worker.active += 1
            return worker

    async def request(
        self, key, files, log, method, path, body, content_type, *, resources=b"{}"
    ):
        worker = await self.acquire(key, files, log, resources)
        try:
            for _ in range(200):
                if worker.process.returncode is not None:
                    raise HTTPException(502, "server.py 启动失败，请查看日志")
                if worker.socket.exists():
                    break
                await asyncio.sleep(0.05)
            else:
                raise HTTPException(504, "工具启动超时")
            async with httpx.AsyncClient(
                transport=httpx.AsyncHTTPTransport(uds=str(worker.socket)), timeout=30
            ) as client:
                return await client.request(
                    method,
                    "http://worker" + path,
                    content=body,
                    headers={"content-type": content_type},
                )
        except httpx.HTTPError as exc:
            raise HTTPException(502, "工具接口不可用，请查看日志") from exc
        finally:
            worker.active -= 1
            worker.used = monotonic()


workers = Pool()
