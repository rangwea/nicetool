import unittest
from urllib.parse import parse_qs, urlsplit

from core.settings import Settings
from service.ai_workbench_service import workbench_url


class WorkbenchLinkTests(unittest.TestCase):
    def test_portal_link_preserves_mount_and_unicode(self):
        link = workbench_url(
            "http://localhost:3088",
            "search",
            "快付单",
            "https://nicetool.example.com",
            "/portal/user/index",
        )
        parts = urlsplit(link)
        self.assertFalse(parts.query)
        data = parse_qs(parts.fragment.removeprefix("nicetool?"))
        self.assertEqual(data["prompt"], ["快付单"])
        self.assertEqual(
            data["center"], ["https://nicetool.example.com/portal/user/index"]
        )

    def test_managed_subpath_is_a_directory(self):
        link = workbench_url(
            "http://localhost:8000/portal/ai/",
            "search",
            "需求",
            "http://localhost:8000",
            "/portal/user/index",
        )
        self.assertEqual(urlsplit(link).path, "/portal/ai/")

    def test_gateway_public_base_is_separate_from_backend_mount(self):
        config = Settings(
            _env_file=None,
            project_path="/",
            dsh_enabled=True,
            public_url="https://preview.example.com/portal",
        )
        self.assertEqual(config.get_project_path(), "")
        self.assertEqual(config.get_nicegui_config()["mount_path"], "")
        self.assertEqual(config.path_for("/user/index"), "/user/index")
        self.assertEqual(
            config.get_ai_workbench_url(),
            "https://preview.example.com/portal/ai/",
        )
        link = workbench_url(
            config.get_ai_workbench_url(),
            "create",
            "",
            config.public_url,
            config.path_for("/user/index"),
        )
        data = parse_qs(urlsplit(link).fragment.removeprefix("nicetool?"))
        self.assertEqual(
            data["center"],
            ["https://preview.example.com/portal/user/index"],
        )

    def test_portal_refuses_credential_urls(self):
        for base in [
            "javascript:x",
            "https://token@example.com",
            "https://example.com?token=x",
            "http://example.com",
        ]:
            with self.subTest(base=base), self.assertRaises(ValueError):
                workbench_url(base, "search", "", "https://example.com", "/user/index")


if __name__ == "__main__":
    unittest.main()
