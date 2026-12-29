from web_fixture import bundle
import importlib.util
import io
import json
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.dialects.mysql import LONGTEXT
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from core.auth.actor import Actor
from models.tool import Tool, ToolVersion
from models.tool_discovery import (
    CapabilityPayload,
    ContributionPayload,
    ReviewPayload,
    ToolCapability,
    ToolContribution,
    ToolDiscoveryRevision,
)
from public.api import tool_discovery_api as api
from service import tool_discovery_service as discovery


@compiles(LONGTEXT, "sqlite")
def _sqlite_longtext(element, compiler, **kwargs):
    return "TEXT"


class Database:
    def __init__(self):
        self.engine = create_engine(
            "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
        )
        for model in (
            Tool,
            ToolVersion,
            ToolCapability,
            ToolContribution,
            ToolDiscoveryRevision,
        ):
            model.__table__.create(self.engine)

    @contextmanager
    def session_scope(self):
        with Session(self.engine) as session:
            try:
                yield session
                session.commit()
            except Exception:
                session.rollback()
                raise


class ToolDiscoveryTest(TestCase):
    def setUp(self):
        self.db = Database()
        self.addCleanup(self.db.engine.dispose)
        self.editor = Actor("user", "1", "Alice", {"tool:read", "tool:publish"})
        self.member = Actor("token", "2", "Bob", {"tool:read"})
        for name, value in (
            ("db_manager", self.db),
            ("allowed_projects", lambda user: {"orders"}),
        ):
            p = patch.object(discovery, name, value)
            p.start()
            self.addCleanup(p.stop)
        p = patch.object(
            type(discovery.settings),
            "get_env_config_selection",
            return_value=SimpleNamespace(env_type="prod"),
        )
        p.start()
        self.addCleanup(p.stop)
        with self.db.session_scope() as session:
            for project, name, description in (
                ("orders", "contract", "合同查询"),
                ("orders", "payments", "付款明细"),
                ("secret", "private", "合同查询"),
            ):
                tool = Tool(
                    project=project,
                    filename=f"{name}.nt",
                    display_name=name,
                    description=description,
                    current_version="v1",
                )
                session.add(tool)
                session.flush()
                session.add(
                    ToolVersion(
                        tool_id=tool.id,
                        version="v1",
                        content=bundle(),
                        content_sha256="a" * 64,
                    )
                )
            session.add(Tool(project="orders", filename="draft.nt"))

    def card(self, **changes):
        return CapabilityPayload(
            **{
                "source_sha256": "a" * 64,
                "summary": "筛选合同并导出 Excel",
                "use_cases": ["按月份筛选合同"],
                "outputs": ["Excel"],
                "limitations": ["不支持退款"],
                **changes,
            }
        )

    def suggest(self, **changes):
        return ContributionPayload(
            **{
                "source_sha256": "a" * 64,
                "kind": "verified_request",
                "text": "按月导出商品合同",
                "conditions": "按签订日期",
                "evidence": "用户明确确认此需求适用",
                **changes,
            }
        )

    def create(self):
        return discovery.save_capability(
            None, self.editor, "orders", "contract", self.card()
        )

    def submit(self, payload=None, actor=None):
        return discovery.submit_contribution(
            None,
            actor or self.member,
            "orders",
            "contract",
            payload or self.suggest(),
        )

    def approve(self, cid, revision, decision="approve", actor=None):
        return discovery.review_contribution(
            None,
            actor or self.editor,
            "orders",
            "contract",
            cid,
            ReviewPayload(
                decision=decision,
                expected_revision=revision,
                reason="核验来源与适用条件",
            ),
        )

    def detail(self):
        return discovery.get_capability(None, self.member, "orders", "contract")

    def test_published_catalog_permissions_and_pagination(self):
        first = discovery.search_tools(None, self.member, limit=1)
        second = discovery.search_tools(None, self.member, offset=1, limit=1)
        self.assertEqual(first["total"], 2)
        self.assertEqual(first["next_offset"], 1)
        self.assertIsNone(second["next_offset"])
        self.assertNotEqual(first["tools"][0]["tool"], second["tools"][0]["tool"])
        self.assertNotIn("def main", json.dumps(first))
        self.assertEqual(
            discovery.search_tools(None, self.member, project="secret")["total"], 0
        )
        with self.assertRaises(discovery.DiscoveryError):
            discovery.get_capability(None, self.member, "secret", "private")
        with patch.object(discovery, "allowed_projects", return_value=set()):
            self.assertEqual(discovery.search_tools(None, self.member)["total"], 0)
            with self.assertRaises(discovery.DiscoveryError):
                self.submit()

    def test_archive_search_does_not_use_limitations_as_positive_evidence(self):
        self.create()
        result = discovery.search_tools(None, self.member, query="合同 导出")
        self.assertEqual(result["tools"][0]["tool"], "orders/contract")
        self.assertEqual(
            discovery.search_tools(None, self.member, query="退款")["total"], 0
        )

    def test_pending_suggestions_are_public_but_not_search_evidence(self):
        self.create()
        result = self.submit(self.suggest(text="独家检索用语"))
        self.assertEqual(result["contribution"]["status"], "pending")
        records = discovery.list_contributions(
            None, self.editor, "orders", "contract"
        )
        self.assertEqual(len(records["contributions"]), 1)
        self.assertEqual(
            discovery.search_tools(None, self.member, query="独家检索用语")["total"], 0
        )
        self.assertEqual(self.detail()["capability"]["verified_requests"], [])

    def test_approval_makes_verified_request_shared_and_repeatable(self):
        revision = self.create()["archive_revision"]
        proposal = self.submit()
        before = discovery.search_tools(None, self.member, query="按月导出商品合同")
        self.assertFalse(before["tools"][0]["exact_verified_match"])
        self.approve(proposal["contribution"]["id"], revision)
        for actor in (
            self.member,
            self.editor,
            Actor("user", "3", "Carol", {"tool:read"}),
        ):
            result = discovery.search_tools(None, actor, query="按月导出商品合同")
            self.assertTrue(result["tools"][0]["exact_verified_match"])
            self.assertEqual(
                result["tools"][0]["matched_requests"][0]["conditions"], "按签订日期"
            )
        self.assertNotIn("feedback", self.detail())

    def test_identical_pending_contributions_deduplicate_across_users(self):
        first = self.submit()
        second = self.submit(actor=self.editor)
        self.assertEqual(first["contribution"]["id"], second["contribution"]["id"])
        self.assertTrue(second["deduplicated"])
        history = discovery.list_revisions(None, self.member, "orders", "contract")[
            "revisions"
        ]
        self.assertEqual(len(history), 2)
        self.assertEqual(history[0]["action"], "support")
        self.submit(actor=self.editor)
        self.assertEqual(
            len(
                discovery.list_revisions(None, self.member, "orders", "contract")[
                    "revisions"
                ]
            ),
            2,
        )

    def test_use_case_and_limitation_merge_with_audit_history(self):
        revision = self.create()["archive_revision"]
        for kind, text in (
            ("use_case", "归档合同明细"),
            ("limitation", "不支持付款日期筛选"),
        ):
            proposal = self.submit(self.suggest(kind=kind, text=text, conditions=""))
            self.approve(proposal["contribution"]["id"], revision)
            revision = self.detail()["archive_revision"]
        self.assertIn("归档合同明细", self.detail()["capability"]["use_cases"])
        self.assertIn("不支持付款日期筛选", self.detail()["capability"]["limitations"])
        history = discovery.list_revisions(
            None, self.member, "orders", "contract", limit=2
        )
        self.assertEqual(history["next_offset"], 2)
        self.assertEqual(history["revisions"][0]["action"], "approve")
        self.assertNotEqual(
            history["revisions"][0]["before"], history["revisions"][0]["after"]
        )
        self.assertEqual(history["revisions"][0]["actor"], "user:1")

    def test_members_cannot_publish_or_review(self):
        revision = self.create()["archive_revision"]
        proposal = self.submit()
        with self.assertRaises(discovery.DiscoveryError) as cm:
            self.approve(proposal["contribution"]["id"], revision, actor=self.member)
        self.assertEqual(cm.exception.status_code, 403)
        with self.assertRaises(discovery.DiscoveryError):
            discovery.save_capability(
                None, self.member, "orders", "contract", self.card()
            )

    def test_rejection_retains_reason_without_modifying_archive(self):
        revision = self.create()["archive_revision"]
        proposal = self.submit()
        result = self.approve(
            proposal["contribution"]["id"], revision, decision="reject"
        )
        self.assertEqual(result["contribution"]["status"], "rejected")
        self.assertEqual(self.detail()["archive_revision"], revision)
        with self.assertRaises(discovery.DiscoveryError):
            self.approve(proposal["contribution"]["id"], revision)

    def test_archive_revision_prevents_lost_updates_and_stale_reviews(self):
        revision = self.create()["archive_revision"]
        proposal = self.submit()
        changed = self.card(summary="新的说明", expected_revision=revision)
        discovery.save_capability(None, self.editor, "orders", "contract", changed)
        with self.assertRaises(discovery.DiscoveryError) as cm:
            discovery.save_capability(
                None,
                self.editor,
                "orders",
                "contract",
                self.card(expected_revision=revision),
            )
        self.assertEqual(cm.exception.status_code, 409)
        with self.assertRaises(discovery.DiscoveryError):
            self.approve(proposal["contribution"]["id"], revision)
        self.assertEqual(self.detail()["capability"]["summary"], "新的说明")

    def test_legacy_feedback_table_is_not_created_or_exposed(self):
        self.assertNotIn("tool_search_feedback", SQLModel.metadata.tables)
        self.assertNotIn("feedback", self.detail())

    def test_source_change_invalidates_archive_verified_requests_and_suggestions(self):
        revision = self.create()["archive_revision"]
        approved = self.submit()
        self.approve(approved["contribution"]["id"], revision)
        revision = self.detail()["archive_revision"]
        pending = self.submit(self.suggest(text="待核验需求"))
        with self.db.session_scope() as session:
            tool = session.exec(
                select(Tool).where(Tool.filename == "contract.nt")
            ).one()
            tool.current_version = "v2"
            session.add(tool)
            session.add(
                ToolVersion(
                    tool_id=tool.id,
                    version="v2",
                    content=bundle("app = FastAPI()\nvalue = 2"),
                    content_sha256="b" * 64,
                )
            )
        self.assertEqual(self.detail()["capability_status"], "stale")
        self.assertIsNone(self.detail()["capability"])
        self.assertEqual(
            discovery.search_tools(None, self.member, query="导出")["total"], 0
        )
        with self.assertRaises(discovery.DiscoveryError):
            self.approve(pending["contribution"]["id"], revision)
        with self.assertRaises(discovery.DiscoveryError):
            self.submit()

    def test_nonproduction_server_allows_reads_but_rejects_mutations(self):
        with patch.object(
            type(discovery.settings),
            "get_env_config_selection",
            return_value=SimpleNamespace(env_type="uat"),
        ):
            self.assertIn("tools", discovery.search_tools(None, self.member))
            for operation in (
                lambda: self.submit(),
                lambda: self.create(),
            ):
                with self.assertRaises(discovery.DiscoveryError) as cm:
                    operation()
                self.assertEqual(cm.exception.status_code, 409)

    def test_duplicate_verified_requests_are_rejected_and_capacity_failure_rolls_back(
        self,
    ):
        v = {"requirement": "导出", "conditions": "", "evidence": "用户确认"}
        with self.assertRaises(discovery.DiscoveryError):
            discovery.save_capability(
                None,
                self.editor,
                "orders",
                "contract",
                self.card(verified_requests=[v, v]),
            )
        revision = discovery.save_capability(
            None,
            self.editor,
            "orders",
            "contract",
            self.card(use_cases=[f"用途{i}" for i in range(20)]),
        )["archive_revision"]
        proposal = self.submit(
            self.suggest(kind="use_case", text="超出容量", conditions="")
        )
        with self.assertRaises(discovery.DiscoveryError) as cm:
            self.approve(proposal["contribution"]["id"], revision)
        self.assertEqual(cm.exception.status_code, 400)
        self.assertEqual(self.detail()["archive_revision"], revision)
        self.assertEqual(
            discovery.list_contributions(None, self.member, "orders", "contract")[
                "contributions"
            ][0]["status"],
            "pending",
        )

    def test_full_edit_can_correct_verified_claim_without_erasing_revision(self):
        revision = self.create()["archive_revision"]
        proposal = self.submit()
        self.approve(proposal["contribution"]["id"], revision)
        revision = self.detail()["archive_revision"]
        discovery.save_capability(
            None,
            self.editor,
            "orders",
            "contract",
            self.card(expected_revision=revision),
        )
        self.assertFalse(
            discovery.search_tools(None, self.member, query="按月导出商品合同")[
                "tools"
            ][0]["exact_verified_match"]
        )
        history = discovery.list_revisions(None, self.member, "orders", "contract")[
            "revisions"
        ]
        self.assertTrue(history[0]["before"]["capability"]["verified_requests"])
        self.assertEqual(history[0]["after"]["capability"]["verified_requests"], [])

    def test_existing_capability_without_verified_field_remains_editable(self):
        with self.db.session_scope() as session:
            tool = session.exec(
                select(Tool).where(Tool.filename == "contract.nt")
            ).one()
            old = self.card().model_dump(
                exclude={"expected_revision", "verified_requests"}
            )
            session.add(
                ToolCapability(
                    tool_id=tool.id,
                    source_sha256="a" * 64,
                    description_json=json.dumps(old, ensure_ascii=False),
                    updated_by="legacy",
                )
            )
        detail = self.detail()
        self.assertEqual(detail["capability"]["verified_requests"], [])
        discovery.save_capability(
            None,
            self.editor,
            "orders",
            "contract",
            self.card(expected_revision=detail["archive_revision"]),
        )
        history = discovery.list_revisions(None, self.member, "orders", "contract")[
            "revisions"
        ]
        self.assertEqual(history[0]["before"]["capability"]["summary"], old["summary"])

    def test_cannot_review_another_tools_contribution(self):
        revision = self.create()["archive_revision"]
        proposal = self.submit()
        with self.assertRaises(discovery.DiscoveryError) as cm:
            discovery.review_contribution(
                None,
                self.editor,
                "orders",
                "payments",
                proposal["contribution"]["id"],
                ReviewPayload(
                    decision="approve", expected_revision="missing", reason="核验"
                ),
            )
        self.assertEqual(cm.exception.status_code, 404)
        self.assertEqual(self.detail()["archive_revision"], revision)

    def test_no_read_scope_or_unavailable_database_is_explicit(self):
        with self.assertRaises(discovery.DiscoveryError) as cm:
            discovery.search_tools(None, Actor("token", "4", "No scope", set()))
        self.assertEqual(cm.exception.status_code, 403)
        with (
            patch.object(discovery, "db_manager", None),
            self.assertRaises(discovery.DiscoveryError) as cm,
        ):
            discovery.search_tools(None, self.member)
        self.assertEqual(cm.exception.status_code, 503)

    def test_http_validation_deprecated_feedback_and_permissions(self):
        app = FastAPI()
        app.include_router(api.router)
        with (
            patch.object(api, "current_user", return_value=None),
            patch.object(api, "actor_from_request", return_value=self.editor),
            TestClient(app) as client,
        ):
            self.assertEqual(
                client.get("/api/tool-discovery/search?limit=51").status_code, 422
            )
            self.assertEqual(
                client.post(
                    "/api/tool-discovery/orders/contract/feedback",
                    json={"visibility": "personal"},
                ).status_code,
                410,
            )
            url = "/api/tool-discovery/orders/contract/capability"
            created = client.put(url, json=self.card().model_dump())
            self.assertEqual(created.status_code, 200)
            self.assertEqual(
                client.put(url, json=self.card().model_dump()).status_code, 409
            )
            self.assertEqual(
                client.get("/api/tool-discovery/secret/private/revisions").status_code,
                404,
            )
            proposal = client.post(
                "/api/tool-discovery/orders/contract/contributions",
                json=self.suggest().model_dump(),
            )
            cid = proposal.json()["contribution"]["id"]
            response = client.post(
                f"/api/tool-discovery/orders/contract/contributions/{cid}/review",
                json={
                    "decision": "approve",
                    "expected_revision": created.json()["archive_revision"],
                    "reason": "用户确认",
                },
            )
            self.assertEqual(response.status_code, 200)
            invalid = self.suggest().model_dump() | {"visibility": "personal"}
            self.assertEqual(
                client.post(
                    "/api/tool-discovery/orders/contract/contributions", json=invalid
                ).status_code,
                422,
            )


class DiscoveryCliTest(TestCase):
    @classmethod
    def setUpClass(cls):
        path = (
            Path(__file__).resolve().parents[1]
            / "plugins/nicetool/skills/nicetool/scripts/tool-cli.py"
        )
        spec = importlib.util.spec_from_file_location("public_archive_cli", path)
        cls.cli = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.cli)

    def test_all_discovery_commands_default_to_prod_despite_default_environment(self):
        commands = [
            ["search", "合同"],
            ["capability", "p", "t"],
            [
                "contribute",
                "p",
                "t",
                "--kind",
                "limitation",
                "--text",
                "不支持按月",
                "--evidence",
                "源码无日期筛选",
                "--source-sha256",
                "a" * 64,
            ],
            ["contributions", "p", "t"],
            ["revisions", "p", "t"],
            [
                "review",
                "p",
                "t",
                "1",
                "--decision",
                "reject",
                "--reason",
                "依据不足",
                "--expected-revision",
                "missing",
            ],
        ]
        for args in commands:
            with (
                self.subTest(command=args[0]),
                patch.object(self.cli.sys, "argv", ["cli", "--json", *args]),
                patch.object(
                    self.cli,
                    "resolve_runtime",
                    return_value={
                        "server": "https://example.test/app",
                        "environment": "prod",
                        "production": True,
                        "token": "mock",
                    },
                ) as resolve,
                patch.object(
                    self.cli,
                    "make_request",
                    return_value={
                        "tools": [],
                        "url": "/app/user/tools/p/t",
                        "success": True,
                    },
                ),
                redirect_stdout(io.StringIO()),
            ):
                self.cli.main()
            self.assertEqual(resolve.call_args.kwargs["explicit_environment"], "prod")

    def test_discovery_rejects_other_environments_and_server_override_before_network(
        self,
    ):
        for prefix in (
            ["--env", "test"],
            ["--server", "https://example.test"],
            ["--env", "prod", "--server", "https://example.test"],
        ):
            with (
                self.subTest(prefix=prefix),
                patch.object(self.cli.sys, "argv", ["cli", *prefix, "search"]),
                patch.object(self.cli, "resolve_runtime") as resolve,
                redirect_stderr(io.StringIO()),
                self.assertRaises(SystemExit),
            ):
                self.cli.main()
            resolve.assert_not_called()

    def test_missing_prod_configuration_never_falls_back(self):
        with (
            patch.object(self.cli.sys, "argv", ["cli", "search"]),
            patch.object(
                self.cli,
                "resolve_runtime",
                side_effect=self.cli.ConfigError("prod未配置"),
            ),
            patch.object(self.cli, "make_request") as request,
            redirect_stderr(io.StringIO()),
            self.assertRaises(SystemExit),
        ):
            self.cli.main()
        request.assert_not_called()

    def test_search_encodes_query_and_preserves_mount(self):
        args = SimpleNamespace(
            server="https://example.test/app",
            query="合同 导出",
            project=None,
            offset=5,
            limit=10,
        )
        with (
            patch.object(
                self.cli,
                "make_request",
                return_value={"tools": [{"url": "/app/user/tools/p/t"}]},
            ) as request,
            redirect_stdout(io.StringIO()) as output,
        ):
            self.cli.cmd_search(args)
        self.assertNotIn("合同", request.call_args.args[0])
        self.assertEqual(
            json.loads(output.getvalue())["tools"][0]["url"],
            "https://example.test/app/user/tools/p/t",
        )
