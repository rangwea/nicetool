import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from test_dsh_service import config

from core.dsh_pool import DshPool


class PoolTests(unittest.IsolatedAsyncioTestCase):
    async def test_private_persistent_roots_and_no_shared_history(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            template = root / "template"
            (template / "profiles/web").mkdir(parents=True)
            (template / "profiles/web/cordis.patch.yml").write_text(
                "# empty overlay\n[]\n"
            )
            (template / "sessions").mkdir()
            (template / "sessions/secret").write_text("old shared history")
            settings = config(str(root / "data"))
            settings.dsh_template_home = str(template)
            settings.dsh_max_instances = 2
            settings.dsh_idle_timeout = 30
            pool = DshPool(settings)
            with (
                patch("core.dsh_pool.DshService") as factory,
                patch("core.dsh_accounts.account", return_value=(200002, 200002)),
                patch(
                    "core.dsh_accounts.private_root", side_effect=lambda root, *_: root
                ),
            ):
                factory.side_effect = lambda c: SimpleNamespace(
                    start=AsyncMock(),
                    stop=AsyncMock(),
                    home=Path(c.dsh_home),
                    tenant_id=None,
                )
                a, b = await pool._instance(1), await pool._instance(2)
                self.assertNotEqual(a["service"].home, b["service"].home)
                self.assertFalse((a["service"].home / "sessions/secret").exists())
                self.assertIn(
                    str(a["service"].home / "workspace"),
                    (a["service"].home / "tenant.patch.yml").read_text(),
                )
                profile = (
                    a["service"].home / "profiles/web/cordis.patch.yml"
                ).read_text()
                self.assertNotIn("[]", profile)
                self.assertIn("# empty overlay", profile)
                self.assertIs(await pool._instance(1), a)
                with self.assertRaises(RuntimeError):
                    await pool._instance(3)
                await pool.stop()

    async def test_unauthenticated_request_does_not_start_instance(self):
        with tempfile.TemporaryDirectory() as directory:
            pool = DshPool(config(directory))
            pool.gate._identity = AsyncMock(return_value=(401, "login required"))
            pool.gate._deny = AsyncMock()
            pool._instance = AsyncMock()
            await pool({"type": "http"}, AsyncMock(), AsyncMock())
            pool._instance.assert_not_called()


class SearchPoolTests(unittest.IsolatedAsyncioTestCase):
    async def test_search_has_separate_user_storage_and_search_only_profile(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            template = root / "template"
            (template / "profiles/web").mkdir(parents=True)
            (template / "profiles/web/cordis.patch.yml").write_text(
                "# administrator model config\n[]\n"
            )
            settings = config(str(root / "data"))
            settings.dsh_template_home = str(template)
            settings.dsh_max_instances = 2
            settings.dsh_idle_timeout = 30
            search = DshPool(settings, search_only=True)
            self.assertEqual(search.gate.prefix, "/portal/tool-search")
            self.assertEqual(settings.dsh_home, str(root / "data"))
            with (
                patch("core.dsh_pool.DshService") as factory,
                patch("core.dsh_accounts.account", return_value=(200002, 200002)),
                patch(
                    "core.dsh_accounts.private_root", side_effect=lambda root, *_: root
                ),
            ):
                factory.side_effect = lambda c, **kwargs: SimpleNamespace(
                    start=AsyncMock(),
                    stop=AsyncMock(),
                    home=Path(c.dsh_home),
                    tenant_id=None,
                )
                entry = await search._instance(7)
                home = entry["service"].home
                self.assertEqual(home, (root / "data/search/users/7").resolve())
                self.assertTrue(entry["service"].search_only)
                factory.assert_called_once()
                self.assertEqual(factory.call_args.kwargs, {"path": "/tool-search"})
                profile = (home / "profiles/web/cordis.patch.yml").read_text()
                self.assertIn("# administrator model config", profile)
                self.assertIn("default: standard", profile)
                self.assertIn("scope: search", profile)
                self.assertIn("id: preset-nicetool\n  disabled: true", profile)
                self.assertIn("id: ui-permission\n  disabled: true", profile)
                await search.stop()
