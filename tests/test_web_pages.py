"""Regression coverage for the platform pages served by FastAPI."""

import unittest

from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.i18n import LocaleMiddleware
from public.web import page, router


class PlatformPages(unittest.TestCase):
    def setUp(self):
        app = FastAPI()
        app.add_middleware(LocaleMiddleware)
        app.include_router(router)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def test_home_and_guides_are_distinct_pages(self):
        for path, title in (
            ("/", "一站式 AI 工具平台"),
            ("/guide?section=usage", "使用指南"),
            ("/docs/install", "/api/install.sh"),
        ):
            response = self.client.get(path, headers={"Accept-Language": "zh-CN"})
            self.assertEqual(response.status_code, 200)
            self.assertIn(title, response.text)
        english = self.client.get("/", headers={"Accept-Language": "en-US"})
        self.assertIn("Marketplace", english.text)

    def test_vue_template_assembly(self):
        shell = page("index.html").body.decode()
        for marker in ("__ADMIN_HTML__", "__ADMIN_JS__", "__ROOT__"):
            self.assertNotIn(marker, shell)
        for entry in ("工具市场", "管理后台", "AI 对话", "工作台导航", "菜单配置"):
            self.assertIn(entry, shell)
        # HTML formatters can insert illegal line breaks in quoted Vue expressions.
        self.assertNotRegex(shell, r"\{\{t\([^}]*\n[^}]*\}\}")

    def test_design_references_and_shared_styles(self):
        from public.web import ROOT

        css = self.client.get("/assets/compact.css")
        self.assertEqual(css.status_code, 200)
        self.assertIn("text/css", css.headers["content-type"])
        self.assertIn("--app-field-height: 38px", css.text)
        self.assertIn("/assets/compact.css", page("index.html").body.decode())
        root = ROOT.parent
        for folder in ("nicetool/skills/nicetool", "dsh-nicetool/assets/nicetool"):
            skill = root / "plugins" / folder
            refs = skill / "references"
            self.assertEqual((root / "design.md").read_bytes(), (refs / "design.md").read_bytes())
            for name in ("design-scenes.md", "design-details.md"):
                self.assertTrue((refs / name).is_file())
                self.assertIn(name, (skill / "SKILL.md").read_text())
            self.assertIn("/assets/compact.css", (refs / "web" / "index.html").read_text())
