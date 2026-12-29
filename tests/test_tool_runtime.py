import json
import tempfile
import unittest
from pathlib import Path

from web_fixture import bundle

from service.tool_runtime import unpack, validate_tool_entrypoint
from service.worker import Pool


class Contract(unittest.TestCase):
    def test_bad_packages(self):
        for data in [
            "def main(): pass",
            "{}",
            bundle("x = 1"),
            bundle("app = 1"),
            bundle(html="bad"),
            json.dumps({"index.html": "<html>", "server.py": "app = 1", "../x": "bad"}),
        ]:
            with self.assertRaises(ValueError):
                validate_tool_entrypoint(data)
        with self.assertRaises(SyntaxError):
            validate_tool_entrypoint(bundle("app = ("))

    def test_checks_without_execution(self):
        validate_tool_entrypoint(bundle("raise RuntimeError()\napp = FastAPI()"))


class Processes(unittest.IsolatedAsyncioTestCase):
    async def test_worker_reuse_isolation_and_disposal(self):
        pool = Pool()
        self.addAsyncCleanup(pool.close)
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "tool.log"
            files = unpack(
                bundle("""app = FastAPI()
import os
@app.get('/api/info')
def info():
    return [os.getpid(), os.getenv("STORAGE_SECRET")]
""")
            )

            async def info(key):
                return (
                    await pool.request(key, files, log, "GET", "/api/info", None, "")
                ).json()

            first = await info("one")
            self.assertIsNone(first[1])
            self.assertEqual(first, await info("one"))
            second = await info("two")
            self.assertNotEqual(first, second)
            closed = pool.entries["one"]
            await pool.discard("one")
            self.assertIsNotNone(closed.process.returncode)
            self.assertFalse(closed.socket.parent.exists())
            self.assertEqual(second, await info("two"))
            workers = list(pool.entries.values())
            await pool.close()
            for worker in workers:
                self.assertIsNotNone(worker.process.returncode)
                self.assertFalse(worker.socket.parent.exists())

    async def test_named_resources_refresh_and_revoke(self):
        pool = Pool()
        self.addAsyncCleanup(pool.close)
        files = unpack(
            bundle("""app = FastAPI()
from core.enum_config import enum_label
from core.variable_manager import variables
from core.datasource_manager import db
@app.get('/api/info')
def info():
    try:
        host=db['sales'].url.host
    except KeyError:
        host=None
    return [variables.get('region'),enum_label('Status','1') if host else None,host]
""")
        )
        resources = json.dumps(
            dict(
                variables={"region": "East"},
                enums={"Status": {"values": [{"key": "1", "value": "Paid"}]}},
                datasources={
                    "sales": dict(
                        type="mysql",
                        host="fixture.invalid",
                        port=3306,
                        username="tools",
                        password="@:/",
                        database="sales",
                    )
                },
            )
        ).encode()
        with tempfile.TemporaryDirectory() as tmp:

            async def run(config):
                response = await pool.request(
                    "panel",
                    files,
                    Path(tmp) / "test.log",
                    "GET",
                    "/api/info",
                    None,
                    "",
                    resources=config,
                )
                self.assertEqual(response.status_code, 200)
                return response.json()

            self.assertEqual(await run(resources), ["East", "Paid", "fixture.invalid"])
            self.assertEqual(await run(b"{}"), [None, None, None])
