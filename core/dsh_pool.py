"""Select private dsh instances exclusively from the authenticated platform user."""

import asyncio
import contextlib
import copy
import json
import re
import shutil
import socket
import sys
import time
from pathlib import Path

from core.dsh_files import write_private
from core.dsh_service import DshService


class DshPool:
    def __init__(self, settings, *, search_only=False):
        self.search_only = search_only
        self.settings = copy.copy(settings)
        if search_only:
            self.settings.dsh_home = str(Path(settings.dsh_home) / "search")
        self.gate = self._service(self.settings)
        self.instances = {}
        self.lock = asyncio.Lock()
        self.reaper = None

    def _service(self, settings):
        service = (
            DshService(settings, path="/tool-search")
            if self.search_only
            else DshService(settings)
        )
        service.search_only = self.search_only
        return service

    async def start(self):
        if sys.platform == "linux":
            from core.dsh_accounts import validate_runtime

            validate_runtime()
        self.reaper = asyncio.create_task(self._reap())

    async def stop(self):
        if self.reaper:
            self.reaper.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self.reaper
        await asyncio.gather(
            *(entry["service"].stop() for entry in self.instances.values())
        )
        self.instances.clear()

    async def _reap(self):
        while True:
            await asyncio.sleep(30)
            async with self.lock:
                for uid, entry in list(self.instances.items()):
                    if (
                        not entry["active"]
                        and time.monotonic() - entry["last"]
                        > self.settings.dsh_idle_timeout
                    ):
                        await entry["service"].stop()
                        del self.instances[uid]

    async def _instance(self, uid, scope=None):
        async with self.lock:
            if uid in self.instances:
                entry = self.instances[uid]
                entry["active"] += 1
                return entry
            if len(self.instances) >= self.settings.dsh_max_instances:
                raise RuntimeError("AI 工作台已达到并发用户上限，请稍后重试")
            root = Path(self.settings.dsh_home).resolve() / "users" / str(uid)
            system_identity = None
            if sys.platform == "linux":
                from core.dsh_accounts import account, private_root

                system_identity = await asyncio.to_thread(
                    account,
                    uid,
                    self.search_only,
                    getattr(self.settings, "dsh_uid_base", 200000),
                )
                root = private_root(root, *system_identity)
            root.mkdir(parents=True, exist_ok=True, mode=0o700)
            root.chmod(0o700)
            for name in ["workspace", "tmp", "home"]:
                (root / name).mkdir(exist_ok=True, mode=0o700)
            template = Path(self.settings.dsh_template_home)
            if not (root / "profiles").exists():
                if not (template / "profiles").is_dir():
                    raise RuntimeError("DSH_TEMPLATE_HOME 缺少干净的 profiles 模板")
                # Never copy storages/sessions from the previous shared instance.
                shutil.copytree(template / "profiles", root / "profiles", symlinks=True)
                # External package links must keep their original canonical target.
                for source in (template / "profiles").rglob("*"):
                    if source.is_symlink():
                        target = (
                            root
                            / "profiles"
                            / source.relative_to(template / "profiles")
                        )
                        target.unlink()
                        target.symlink_to(
                            source.resolve(), target_is_directory=source.is_dir()
                        )
            tenant_patch = (
                "- id: workspace-controller\n  name: '@deepseek-ai/dsh-api-workspace-controller'\n  config:\n    documentsDirectory: "
                + json.dumps(str(root / "workspace"))
                + "\n"
            )
            write_private(root, "tenant.patch.yml", tenant_patch)
            base_patch_path = template / "profiles/web/cordis.patch.yml"
            base_patch = base_patch_path.read_text() if base_patch_path.exists() else ""
            # rc.5 web has no --patch switch; preserve template expressions and
            # comments while replacing its empty top-level YAML sequence.
            base_patch = re.sub(r"(?m)^\[\][ \t]*$", "", base_patch)
            write_private(
                root,
                "profiles/web/cordis.patch.yml",
                base_patch
                + "\n"
                + tenant_patch
                + (
                    "\n"
                    + (
                        Path(__file__).resolve().parents[1]
                        / "plugins/dsh-nicetool/search.patch.yml"
                    ).read_text()
                    if self.search_only
                    else ""
                ),
            )
            with socket.socket() as probe:
                probe.bind(("127.0.0.1", 0))
                port = probe.getsockname()[1]
            config = copy.copy(self.settings)
            config.dsh_home = str(root)
            config.dsh_port = port
            service = self._service(config)
            service.tenant_id = uid
            if scope is not None:
                service.login_scope = scope
            if system_identity:
                service.system_identity = system_identity
            await service.start()
            entry = {"service": service, "active": 1, "last": time.monotonic()}
            self.instances[uid] = entry
            return entry

    async def __call__(self, scope, receive, send):
        status, detail = await self.gate._identity(scope)
        if status != 200:
            return await self.gate._deny(scope, receive, send, status, detail)
        uid = scope["state"]["user"].id
        if not isinstance(uid, int) or uid <= 0:
            return await self.gate._deny(scope, receive, send, 403, "无效用户身份")
        try:
            entry = await self._instance(uid, scope)
        except (OSError, RuntimeError, ValueError):
            from core.logger import get_logger

            get_logger(__name__).exception("Unable to start isolated dsh instance")
            return await self.gate._deny(
                scope,
                receive,
                send,
                503,
                "用户工作台启动失败，请联系管理员检查隔离环境",
            )
        try:
            await entry["service"](scope, receive, send)
        finally:
            entry["active"] -= 1
            entry["last"] = time.monotonic()
