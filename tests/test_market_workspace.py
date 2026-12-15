import tempfile
from unittest.mock import patch

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from test_operations import OperationsTests

from core.auth.middleware import AuthMiddleware
from core.settings import settings
from models.workspace import (
    MarketPublish,
    MarketTool,
    Workspace,
    WorkspaceGroup,
    WorkspaceGroupUpdate,
    WorkspaceItem,
    WorkspaceItemUpdate,
    WorkspaceMember,
    WorkspaceUpdate,
)
from public.api.workspace_api import router
from service import (
    market_service,
    tool_lifecycle_service,
    tool_storage,
    workspace_service,
)


class MarketWorkspaceTests(OperationsTests):
    def setUp(self):
        super().setUp()
        for model in (
            MarketTool,
            Workspace,
            WorkspaceGroup,
            WorkspaceItem,
            WorkspaceMember,
        ):
            model.__table__.create(self.engine)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        for item in (
            patch.object(workspace_service, "db_manager", self),
            patch.object(market_service, "db_manager", self),
            patch.object(tool_storage, "db_manager", self),
            patch.object(tool_lifecycle_service, "record_lifecycle_event"),
            patch.object(settings, "tools_dir", self.temp.name),
        ):
            item.start()
            self.addCleanup(item.stop)
        app = FastAPI()
        app.include_router(router)
        app.add_middleware(AuthMiddleware)
        self.api = TestClient(app)
        self.addCleanup(self.api.close)

    def admin(self):
        return self.get_user(3)

    def workspace(self, **kwargs):
        return workspace_service.save_workspace(
            self.admin(), WorkspaceUpdate(name="分析工作台", **kwargs)
        )["id"]

    def test_diff_loads_only_adjacent_versions_in_publication_order(self):
        from datetime import datetime

        from sqlalchemy import event

        from models.tool import ToolVersion
        from service import admin_tool_service

        loaded = []
        with self.session_scope() as session:
            for vid, tid, day in [(10, 1, 1), (11, 1, 2), (12, 2, 2), (13, 1, 2), (14, 1, 1)]:
                session.add(ToolVersion(
                    id=vid, tool_id=tid, version=f"v{vid}", content=f"x = {vid}\n",
                    published_at=datetime(2000, 1, day), content_sha256="a" * 64,
                ))
        event.listen(self.engine, "before_cursor_execute",
                     lambda *args: loaded.append(args[2]))
        with patch.object(admin_tool_service, "db_manager", self):
            diff = admin_tool_service.diff_with_previous_version
            result = diff(1, 13)
            self.assertEqual(result["previous_version"], "v11")
            self.assertIn("-x = 11\n+x = 13", result["diff"])
            self.assertIn("LIMIT", loaded[-1].upper())
            self.assertEqual(diff(1, 11)["previous_version"], "v14")
            self.assertFalse(diff(1, 10)["success"])
            self.assertFalse(diff(1, 12)["success"])

    def test_publish_api_rejects_stale_base(self):
        from core.auth.actor import system_actor
        from public.api import tool_api

        app = FastAPI()
        app.include_router(tool_api.router)
        with (
            TestClient(app) as client,
            patch.object(tool_api, "_require_project_access"),
            patch.object(tool_api, "actor_from_request", return_value=system_actor()),
        ):
            url = "/api/tools/one/tool_1/publish"
            body = {"expected_version": "v1", "content": "def main(): return 123"}
            first = client.post(url, json=body)
            self.assertEqual(first.status_code, 200)
            self.assertEqual(first.json()["version"], "v2")
            stale = client.post(url, json=body)
            self.assertEqual(stale.status_code, 409)
            self.assertEqual(stale.json()["code"], "version_conflict")

    def test_market_concurrent_edits_and_stale_rollback(self):
        from sqlmodel import select

        from models.tool import ToolVersion
        from service import admin_tool_service

        user = self.get_user(1)
        def publish(base, value):
            return market_service.publish(user, MarketPublish(
                name="sample", content=f"def main(): return {value}", expected_version=base
            ))

        tid = publish("", 1)["tool_id"]
        first = market_service.source(user, tid)
        second = market_service.source(user, tid)
        self.assertEqual(publish(first["version"], 2)["version"], "v2")
        for base in (second["version"], ""):
            with self.assertRaises(HTTPException) as caught:
                publish(base, 3)
            self.assertEqual(caught.exception.status_code, 409)
        self.assertEqual(market_service.source(user, tid)["content"], "def main(): return 2")
        with self.session_scope() as session:
            versions = session.exec(select(ToolVersion.id).where(
                ToolVersion.tool_id == tid).order_by(ToolVersion.id)).all()
            self.assertEqual(len(versions), 2)
        with patch.object(admin_tool_service, "db_manager", self):
            rollback = admin_tool_service.rollback_tool_to_version
            result = rollback(tid, versions[0], expected_version="v1")
            self.assertEqual(result["code"], "version_conflict")
            with patch.object(tool_storage, "_write_cache", side_effect=OSError):
                result = rollback(tid, versions[0], expected_version="v2")
                self.assertTrue(result["success"])
                self.assertIn("cache_warning", result)
        current = market_service.source(user, tid)
        self.assertEqual(current["version"], "v3")
        self.assertEqual(current["content"], first["content"])

    def test_failed_market_commit_leaves_no_partial_records(self):
        from sqlalchemy import event
        from sqlmodel import select

        from models.auth import AuthUserResource
        from models.tool import Tool, ToolVersion

        def fail_version_insert(conn, cursor, statement, params, context, many):
            if statement.lower().startswith("insert into tool_versions"):
                raise RuntimeError("injected version failure")

        event.listen(self.engine, "before_cursor_execute", fail_version_insert)
        with self.assertRaises(HTTPException) as caught:
            market_service.publish(self.get_user(1), MarketPublish(
                name="atomic", content="def main(): pass", expected_version=""
            ))
        self.assertEqual(caught.exception.status_code, 503)
        with self.session_scope() as session:
            self.assertIsNone(session.exec(select(Tool).where(Tool.project == "user_1")).first())
            self.assertIsNone(session.exec(select(MarketTool)).first())
            self.assertIsNone(session.exec(select(AuthUserResource).where(
                AuthUserResource.resource_name == "user_1")).first())
            self.assertEqual(len(session.exec(select(ToolVersion)).all()), 2)

    def test_invalid_history_cannot_be_republished_by_rollback(self):
        from models.tool import ToolVersion
        from service import admin_tool_service

        with self.session_scope() as session:
            version = ToolVersion(tool_id=1, version="v0", content="def main(x): pass",
                                  content_sha256="c" * 64)
            session.add(version)
            session.flush()
            version_id = version.id
        with patch.object(admin_tool_service, "db_manager", self), patch.object(
            admin_tool_service, "get_tool_storage"
        ) as storage:
            result = admin_tool_service.rollback_tool_to_version(1, version_id)
            self.assertFalse(result["success"])
            self.assertIn("必填参数", result["error"])
            storage.assert_not_called()

    def test_startup_snapshot_query_and_storage_failure(self):
        from pathlib import Path

        from sqlalchemy import event

        statements = []
        event.listen(self.engine, "before_cursor_execute",
                     lambda *args: statements.append(args[2]))
        storage = tool_storage.get_tool_storage()
        self.assertEqual(storage.restore_all_current_to_local()["restored"], 2)
        self.assertEqual(len(statements), 1)
        path = Path(self.temp.name, "one", "tool_1.py")
        self.assertEqual(path.read_text(), "def main(): pass")
        with patch.object(tool_storage.os, "replace", side_effect=AssertionError):
            self.assertTrue(storage.restore_all_current_to_local()["success"])
        self.assertIsNone(storage.load_current("one", "missing"))
        with patch.object(tool_storage, "db_manager", None), self.assertRaises(tool_storage.ToolStorageError):
            storage.load_current("one", "tool_1")

    def test_page_isolation_and_queries(self):
        from core.auth.service import auth_service
        from models.tool import ToolVersion
        from public.admin.index import create_page_controllers
        from service import admin_tool_service

        first, second = create_page_controllers(), create_page_controllers()
        for key in first:
            self.assertIsNot(first[key], second[key])
        with patch("core.auth.service.db_manager", self):
            users, total, page = auth_service.list_users_page("USER", 99, 1)
            self.assertEqual((len(users), total, page), (1, 2, 2))
            self.assertEqual(auth_service.list_users_page("%")[1], 0)
        with self.session_scope() as session:
            session.add(ToolVersion(tool_id=1, version="v2", content="def main(): pass",
                                    content_size=123, content_sha256="b" * 64))
        with patch.object(admin_tool_service, "db_manager", self):
            state = dict(page=1, rowsPerPage=1, sortBy="content_size", descending=True)
            rows, state = admin_tool_service.list_tool_versions_page(1, state)
            self.assertEqual((len(rows), state["rowsNumber"]), (1, 2))
            self.assertTrue(rows[0]["has_previous"])
            rows, _ = admin_tool_service.list_tool_versions_page(1, dict(state, page=2))
            self.assertFalse(rows[0]["has_previous"])

    def test_workspace_reads_do_not_run_legacy_migrations(self):
        with patch.object(workspace_service, "migrate_legacy_workspaces") as migrate:
            workspace_service.list_workspaces(self.admin(), admin=True)
            migrate.assert_not_called()

    def test_missing_active_version_does_not_fall_back_to_old_release(self):
        from models.tool import Tool

        with self.session_scope() as session:
            tool = session.get(Tool, 1)
            project, name = tool.project, tool.filename.removesuffix(".py")
            tool.current_version = None
            session.add(tool)
        self.assertIsNone(tool_storage.get_tool_storage().load_current(project, name))

    def test_membership_and_tools_are_intersection(self):
        wid = self.workspace(public=False, user_ids=[1, 2])
        group = workspace_service.save_group(
            self.admin(), wid, WorkspaceGroupUpdate(name="查询")
        )
        for tid in (1, 2):
            workspace_service.save_item(
                self.admin(),
                wid,
                WorkspaceItemUpdate(tool_id=tid, group_id=group["id"]),
            )
        self.assertEqual(
            [r["tool_id"] for r in workspace_service.items(self.get_user(1), wid)], [1]
        )
        self.assertEqual(
            [r["tool_id"] for r in workspace_service.items(self.get_user(2), wid)], [2]
        )
        with self.assertRaises(HTTPException):
            workspace_service.get_item(self.get_user(1), wid, 2)
        workspace_service.save_workspace(
            self.admin(), WorkspaceUpdate(name="私有", public=False, user_ids=[2]), wid
        )
        with self.assertRaises(HTTPException):
            workspace_service.items(self.get_user(1), wid)

    def test_cross_workspace_group_and_unpublished_denied(self):
        first, second = self.workspace(), self.workspace()
        group = workspace_service.save_group(
            self.admin(), first, WorkspaceGroupUpdate(name="查询")
        )
        for wid, tid in ((second, 1), (first, 3)):
            with self.assertRaises(HTTPException):
                workspace_service.save_item(
                    self.admin(),
                    wid,
                    WorkspaceItemUpdate(tool_id=tid, group_id=group["id"]),
                )

    def test_disabled_workspace_group_item_and_shared_tool(self):
        for i in range(2):
            wid = self.workspace()
            group = workspace_service.save_group(
                self.admin(), wid, WorkspaceGroupUpdate(name="查询")
            )
            body = WorkspaceItemUpdate(tool_id=1, group_id=group["id"])
            workspace_service.save_item(self.admin(), wid, body)
            self.assertEqual(len(workspace_service.items(self.get_user(1), wid)), 1)
            workspace_service.save_group(
                self.admin(),
                wid,
                WorkspaceGroupUpdate(name="查询", enabled=False),
                group["id"],
            )
            self.assertEqual(workspace_service.items(self.get_user(1), wid), [])
        workspace_service.save_workspace(
            self.admin(), WorkspaceUpdate(name="停用", enabled=False), wid
        )
        with self.assertRaises(HTTPException):
            workspace_service.items(self.admin(), wid)

    def test_user_and_skill_published_tools_are_always_in_market(self):
        body = MarketPublish(
            name="sample",
            content="from nicegui import ui\n\ndef main():\n    ui.label('test')\n",
        )
        user = self.get_user(1)
        result = market_service.publish(user, body)
        tid = result["tool_id"]
        self.assertEqual(result["project"], "user_1")
        rows = market_service.catalog(user, True)
        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0]["can_run"])
        self.assertFalse(
            next(r for r in market_service.catalog(self.get_user(2)) if r["id"] == tid)[
                "can_run"
            ]
        )
        self.assertEqual(market_service.publish(user, body)["tool_id"], tid)
        self.assertEqual(market_service.source(user, tid)["name"], "sample")
        with self.assertRaises(HTTPException):
            market_service.source(self.get_user(2), tid)
        # Legacy market moderation flags no longer affect published tool discovery.
        with self.session_scope() as session:
            record = session.get(MarketTool, tid)
            record.listed = False
            record.blocked = True
            session.add(record)
        self.assertTrue(any(r["id"] == tid for r in market_service.catalog(user)))
        self.assertEqual(market_service.publish(user, body)["tool_id"], tid)
        # Existing skill-deployed tools without MarketTool records are included too.
        self.assertTrue(any(r["id"] == 1 for r in market_service.catalog(user)))

    def test_publish_rejects_invalid_source_and_foreign_source(self):
        with self.assertRaises(HTTPException):
            market_service.publish(
                self.get_user(1),
                MarketPublish(name="bad", content="print('missing main')"),
            )
        with self.assertRaises(HTTPException):
            market_service.source(self.get_user(1), 2)

    def test_api_requires_admin_and_rechecks_revocation(self):
        cookie = {"Cookie": f"{settings.auth_cookie_name}={self.tokens[1]}"}
        response = self.api.post(
            "/api/workspaces/admin/config", headers=cookie, json={"name": "forbidden"}
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(
            self.api.get("/api/market/tools", headers=cookie).status_code, 200
        )
        with self.session_scope() as session:
            from models.auth import AuthUser

            user = session.get(AuthUser, 1)
            user.is_active = False
            session.add(user)
        self.assertIn(
            self.api.get("/api/market/tools", headers=cookie).status_code, (401, 403)
        )

    def test_default_workspace_idempotent(self):
        first = workspace_service.ensure_default()
        self.assertEqual(first, workspace_service.ensure_default())
        self.assertEqual(len(workspace_service.list_workspaces(self.admin())), 1)

    def test_legacy_menus_migrate_once_and_become_editable(self):
        from models.operations import OperationsMenuUpdate
        from service import operations_service

        operations_service.save_config(
            self.admin(),
            1,
            OperationsMenuUpdate(menu_name="历史查询", group_id=1, sort_order=7),
        )
        wid = workspace_service.migrate_legacy_workspaces()
        rows = workspace_service.items(self.get_user(1), wid)
        self.assertEqual(rows[0]["menu_name"], "历史查询")
        self.assertEqual(rows[0]["sort_order"], 7)
        groups = workspace_service.groups(self.admin(), wid)
        group = groups[0]
        workspace_service.save_group(
            self.admin(), wid, WorkspaceGroupUpdate(name="统一分组"), group["id"]
        )
        workspace_service.remove_item(self.admin(), wid, 1)
        workspace_service.migrate_legacy_workspaces()
        self.assertEqual(workspace_service.items(self.get_user(1), wid), [])
        self.assertEqual(
            workspace_service.groups(self.admin(), wid)[0]["name"], "统一分组"
        )
        self.assertEqual(len(workspace_service.groups(self.admin(), wid)), 2)

    def test_fresh_install_has_no_special_workspace(self):
        from sqlalchemy import delete

        from models.operations import OperationsGroup

        with self.session_scope() as session:
            session.exec(delete(OperationsGroup))
        self.assertIsNone(workspace_service.migrate_legacy_workspaces())
        self.assertEqual(workspace_service.list_workspaces(self.admin()), [])

    def test_group_and_menu_order_edit_move_disable_remove(self):
        wid = self.workspace()
        admin = self.admin()
        first = workspace_service.save_group(
            admin, wid, WorkspaceGroupUpdate(name="后组", sort_order=20)
        )
        second = workspace_service.save_group(
            admin, wid, WorkspaceGroupUpdate(name="前组", sort_order=-10)
        )
        workspace_service.save_item(
            admin,
            wid,
            WorkspaceItemUpdate(
                tool_id=1, group_id=first["id"], name="菜单一", sort_order=8
            ),
            create_only=True,
        )
        workspace_service.save_item(
            admin,
            wid,
            WorkspaceItemUpdate(
                tool_id=2, group_id=first["id"], name="菜单二", sort_order=-2
            ),
            create_only=True,
        )
        self.assertEqual(
            [g["name"] for g in workspace_service.groups(admin, wid)], ["前组", "后组"]
        )
        self.assertEqual(
            [r["tool_id"] for r in workspace_service.items(admin, wid)], [2, 1]
        )
        with self.assertRaises(HTTPException) as duplicate:
            workspace_service.save_item(
                admin,
                wid,
                WorkspaceItemUpdate(tool_id=1, group_id=second["id"], name="不应覆盖"),
                create_only=True,
            )
        self.assertEqual(duplicate.exception.status_code, 409)
        self.assertEqual(
            next(r for r in workspace_service.items(admin, wid) if r["tool_id"] == 1)[
                "menu_name"
            ],
            "菜单一",
        )
        workspace_service.save_item(
            admin,
            wid,
            WorkspaceItemUpdate(
                tool_id=1, group_id=second["id"], name="改名菜单", sort_order=3
            ),
        )
        self.assertEqual(
            [r["tool_id"] for r in workspace_service.items(admin, wid)], [1, 2]
        )
        workspace_service.save_item(
            admin,
            wid,
            WorkspaceItemUpdate(tool_id=1, group_id=second["id"], enabled=False),
        )
        self.assertEqual(
            [r["tool_id"] for r in workspace_service.items(admin, wid)], [2]
        )
        with self.assertRaises(HTTPException):
            workspace_service.get_item(self.get_user(1), wid, 1)
        workspace_service.save_item(
            admin,
            wid,
            WorkspaceItemUpdate(
                tool_id=1, group_id=second["id"], name="恢复菜单", enabled=True
            ),
        )
        workspace_service.save_group(
            admin,
            wid,
            WorkspaceGroupUpdate(name="停用分组", sort_order=-20, enabled=False),
            second["id"],
        )
        self.assertEqual(
            [r["tool_id"] for r in workspace_service.items(admin, wid)], [2]
        )
        workspace_service.save_group(
            admin,
            wid,
            WorkspaceGroupUpdate(name="恢复分组", sort_order=-20),
            second["id"],
        )
        self.assertEqual(
            [r["tool_id"] for r in workspace_service.items(admin, wid)], [1, 2]
        )
        with self.assertRaises(HTTPException) as nonempty:
            workspace_service.delete_group(admin, wid, second["id"])
        self.assertEqual(nonempty.exception.status_code, 409)
        workspace_service.remove_item(admin, wid, 1)
        workspace_service.delete_group(admin, wid, second["id"])
        self.assertEqual(len(workspace_service.groups(admin, wid)), 1)
        with self.assertRaises(HTTPException):
            workspace_service.get_item(admin, wid, 1)

    def test_unpublished_existing_menu_can_be_disabled_and_cross_workspace_delete_denied(
        self,
    ):
        from models.tool import Tool

        wid = self.workspace()
        group = workspace_service.save_group(
            self.admin(), wid, WorkspaceGroupUpdate(name="分组")
        )
        workspace_service.save_item(
            self.admin(), wid, WorkspaceItemUpdate(tool_id=1, group_id=group["id"])
        )
        with self.session_scope() as session:
            tool = session.get(Tool, 1)
            tool.current_version = None
            session.add(tool)
        workspace_service.save_item(
            self.admin(),
            wid,
            WorkspaceItemUpdate(tool_id=1, group_id=group["id"], enabled=False),
        )
        self.assertEqual(workspace_service.items(self.admin(), wid), [])
        with self.assertRaises(HTTPException):
            workspace_service.save_item(
                self.admin(),
                wid,
                WorkspaceItemUpdate(tool_id=1, group_id=group["id"], enabled=True),
            )
        other = self.workspace()
        with self.assertRaises(HTTPException):
            workspace_service.delete_group(self.admin(), other, group["id"])

    def test_integer_sort_input_does_not_truncate(self):
        from public.admin.workspace_management import integer_order

        self.assertEqual(integer_order(-3), -3)
        self.assertEqual(integer_order("12"), 12)
        for value in (1.5, "abc", float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                integer_order(value)

    def test_readonly_tokens_cannot_publish_or_configure(self):
        from core.auth.service import auth_service

        for uid, path, body in (
            (1, "/api/market/tools", {"name": "sample", "content": "def main(): pass"}),
            (3, "/api/workspaces/admin/config", {"name": "forbidden"}),
        ):
            with patch.object(
                auth_service,
                "authenticate_bearer_token_context",
                return_value=(self.get_user(uid), {"tool:read"}),
            ):
                response = self.api.post(
                    path, headers={"Authorization": "Bearer readonly"}, json=body
                )
            self.assertEqual(response.status_code, 403)

    def test_unowned_personal_namespace_cannot_be_claimed(self):
        from models.tool import Tool

        with self.session_scope() as session:
            session.add(Tool(project="user_1", filename="existing.py"))
        with self.assertRaises(HTTPException):
            market_service.publish(
                self.get_user(1),
                MarketPublish(name="existing", content="def main(): pass"),
            )
