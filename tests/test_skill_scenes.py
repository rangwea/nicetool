"""Offline tests for generated tools.

Run with python -m pytest tests/test_skill_scenes.py. For the loopback browser
suite install Playwright + Chromium, set NICETOOL_SCENE_BROWSER=1 and optionally
set CHROMIUM_EXECUTABLE to a local Chromium binary.
"""

import ast
import json
import os
import runpy
import subprocess
import sys
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import httpx
from openpyxl import Workbook

from service.tool_runtime import load_tool_entrypoint, validate_tool_entrypoint

SCENES = ("simple", "query", "crud", "master-detail", "batch", "dashboard", "api")


def workbook(values):
    book = Workbook()
    for value in values:
        book.active.append([value])
    data = BytesIO()
    book.save(data)
    return data.getvalue()


def generate(root):
    archive_module = runpy.run_path(
        str(Path(__file__).resolve().parents[1] / "public/skill_download.py")
    )
    _build_skill_archive = archive_module["_build_skill_archive"]
    with ZipFile(BytesIO(_build_skill_archive())) as archive:
        archive.extractall(root)
    scripts = root / "nicetool/scripts"
    paths = {}
    for scene in SCENES:
        name = scene.replace("-", "_")
        cmd = [
            sys.executable,
            str(scripts / "tool-cli.py"),
            "--json",
            "create",
            "demo",
            name,
            "--template",
            scene,
            "--title",
            '示例 "订单"',
            "--description",
            '查询 "订单"',
        ]
        result = subprocess.run(
            cmd,
            cwd=root,
            env={**os.environ, "NICETOOL_PROJECT_ROOT": str(root)},
            check=True,
            capture_output=True,
            text=True,
        )
        paths[scene] = Path(json.loads(result.stdout)["path"])
    return paths


class SceneTests(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.root = Path(directory.name)
        cls.paths = generate(cls.root)

    def test_downloaded_scenes(self):
        for scene, path in self.paths.items():
            with self.subTest(scene=scene):
                self.assertEqual(
                    path.resolve(),
                    (
                        self.root / "tools/demo" / f"{scene.replace('-', '_')}.py"
                    ).resolve(),
                )
                source = path.read_text()
                self.assertIn(
                    'description: 查询 "订单"', ast.get_docstring(ast.parse(source))
                )
                result = subprocess.run(
                    [
                        sys.executable,
                        str(self.root / "nicetool/scripts/validate-tool.py"),
                        str(path),
                        "--project",
                        "demo",
                        "--name",
                        path.stem,
                    ],
                    capture_output=True,
                    check=True,
                    text=True,
                )
                self.assertNotIn("WARNING:", result.stdout)
                expected_async = validate_tool_entrypoint(source)
                main, is_async = load_tool_entrypoint(f"tools_demo_{path.stem}", str(path))
                self.assertTrue(callable(main))
                self.assertEqual(is_async, expected_async)

    def test_conflicts_and_invalid_options(self):
        before = self.paths["api"].read_bytes()
        for args in (
            ["api", "--template", "api"],
            ["x", "--template", "bad"],
            ["x", "--template", "crud", "--stdin"],
            ["x", "--template", "crud", "--description", "x\ny"],
        ):
            result = subprocess.run(
                [
                    sys.executable,
                    str(self.root / "nicetool/scripts/tool-cli.py"),
                    "create",
                    "demo",
                    *args,
                ],
                check=False,
                cwd=self.root,
                env={**os.environ, "NICETOOL_PROJECT_ROOT": str(self.root)},
                capture_output=True,
            )
            self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.paths["api"].read_bytes(), before)
        self.assertFalse((self.root / "tools/demo/x.py").exists())

    def test_batch(self):
        batch = runpy.run_path(str(self.paths["batch"]))
        read = batch["read_orders"]
        for values in (["订单号"], ["编号", "1"], ["订单号"] + ["1"] * 501):
            with self.assertRaises(ValueError):
                read(workbook(values))
        seen = set()
        self.assertEqual(
            [
                batch["check_order"](code, seen)
                for _, code in read(workbook(["订单号", "001", "001", "A"]))
            ],
            ["通过", "重复", "格式错误"],
        )

    async def test_api(self):
        api = runpy.run_path(str(self.paths["api"]))
        lookup = api["lookup"]
        self.assertEqual(await lookup("1"), "已完成")
        with self.assertRaises(httpx.HTTPStatusError):
            await lookup("404")
        with (
            patch.dict(
                lookup.__globals__,
                demo_response=lambda req: httpx.Response(200, json={}),
            ),
            self.assertRaises(ValueError),
        ):
            await lookup("1")

        def timeout(request):
            raise httpx.ReadTimeout("timeout", request=request)

        with (
            patch.dict(lookup.__globals__, demo_response=timeout),
            self.assertRaises(httpx.ReadTimeout),
        ):
            await lookup("1")
        self.assertEqual(await lookup("2"), "已完成")

    async def test_aggregates_and_bounds(self):
        aggregate = runpy.run_path(str(self.paths["dashboard"]))["aggregate"]
        self.assertEqual(
            sum(await aggregate("全部")),
            sum(await aggregate("线上")) + sum(await aggregate("门店")),
        )
        orders = runpy.run_path(str(self.paths["master-detail"]))["orders"]
        rows, total = await orders(5, 5, {})
        self.assertEqual((len(rows), total), (3, 23))


def serve(directory, port):
    from nicegui import ui

    from core.styles import apply_app_styles

    apply_app_styles()
    for path in directory.glob("*.py"):
        main, _ = load_tool_entrypoint(f"tools_demo_{path.stem}", str(path))
        ui.page("/" + path.stem)(main)
    ui.run(host="127.0.0.1", port=port, show=False, reload=False)


@unittest.skipUnless(
    os.environ.get("NICETOOL_SCENE_BROWSER") == "1", "opt-in Playwright test"
)
class SceneBrowserTests(unittest.TestCase):
    def test_all_scenes(self):
        import socket
        import time

        from playwright.sync_api import expect, sync_playwright

        with tempfile.TemporaryDirectory() as temp, sync_playwright() as pw:
            paths = generate(Path(temp))
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", 0))
                port = sock.getsockname()[1]
            with subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "tests.test_skill_scenes",
                    str(paths["api"].parent),
                    str(port),
                ],
                env={**os.environ, "NICEGUI_SCREEN_TEST_PORT": str(port)},
            ) as server:
                try:
                    for _ in range(100):
                        if server.poll() is not None:
                            self.fail("preview exited")
                        with socket.socket() as sock:
                            if sock.connect_ex(("127.0.0.1", port)) == 0:
                                break
                        time.sleep(0.1)
                    browser = pw.chromium.launch(
                        executable_path=os.getenv("CHROMIUM_EXECUTABLE")
                    )
                    page = browser.new_page()
                    page.set_default_timeout(4500)
                    errors = []
                    page.on("pageerror", lambda err: errors.append(str(err)))

                    def text(label):
                        return (
                            page.get_by_text(label, exact=True)
                            .filter(visible=True)
                            .first
                        )

                    def click(label):
                        page.get_by_role("button", name=label, exact=True).first.click()

                    def fill(value):
                        page.locator("input:not([readonly]):visible").first.fill(value)

                    for scene, path in paths.items():
                        with self.subTest(scene=scene):
                            errors.clear()
                            page.goto(f"http://127.0.0.1:{port}/{path.stem}")
                            if scene == "simple":
                                fill("示例")
                                click("提交")
                                text("已完成").wait_for()
                                click("重置")
                                text("填写信息并提交后显示处理结果").wait_for()
                            elif scene == "query":
                                text("共 47 条").wait_for()
                                click("5")
                                text("数据项 41").wait_for()
                                click("详情")
                                text("名称：数据项 41").wait_for()
                                page.locator(".admin-form-close").click()
                                fill("不存在")
                                click("查询")
                                text("没有符合当前条件的数据").wait_for()
                            elif scene == "crud":
                                text("共 12 条").wait_for()
                                click("新增分类")
                                fill("分类 12")
                                click("保存")
                                text("请输入不重复的分类名，最长 60 字").wait_for()
                                fill("待编辑")
                                click("保存")
                                text("待编辑").wait_for()
                                click("编辑")
                                fill("改名后")
                                click("保存")
                                text("改名后").wait_for()
                                click("删除")
                                click("取消")
                                text("改名后").wait_for()
                                click("删除")
                                click("确认删除")
                                text("共 12 条").wait_for()
                                expect(page.get_by_text("改名后")).to_have_count(0)
                            elif scene == "master-detail":
                                click("查看明细")
                                text("物料 1").wait_for()
                                text("流程").click()
                                text("订单 1 已创建").wait_for()
                                click("2")
                                text("商品订单 6").wait_for()
                                text("请选择订单").wait_for()
                            elif scene == "batch":
                                for values, label in [
                                    (
                                        ["错误"],
                                        "读取失败，请检查 Excel 表头、格式和行数",
                                    ),
                                    (
                                        ["订单号", "001", "001", "x"],
                                        "共 3 条，通过 1 条",
                                    ),
                                ]:
                                    page.locator("input[type=file]").set_input_files(
                                        {
                                            "name": "orders.xlsx",
                                            "mimeType": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                            "buffer": workbook(values),
                                        }
                                    )
                                    text(label).wait_for()
                                text("重复").wait_for()
                                text("格式错误").wait_for()
                            elif scene == "dashboard":
                                text("181").wait_for()
                                text("全部").click()
                                text("线上").click()
                                click("查询")
                                text("108").wait_for()
                                page.locator("canvas:visible").first.wait_for()
                            elif scene == "api":
                                for code, label in [
                                    ("x", "请输入 1 至 20 位数字"),
                                    ("404", "未找到订单"),
                                    ("10", "订单 10 · 已完成"),
                                ]:
                                    fill(code)
                                    click("查询")
                                    text(label).wait_for()
                            self.assertFalse(errors)
                    browser.close()
                finally:
                    server.terminate()


if __name__ == "__main__":
    serve(Path(sys.argv[1]), int(sys.argv[2]))
