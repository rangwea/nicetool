from web_fixture import bundle
import unittest
from contextlib import contextmanager
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.dialects.mysql import LONGTEXT
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, create_engine

from core.auth.middleware import AuthMiddleware
from core.auth.service import auth_service
from core.settings import settings
from models.auth import AuthUser, AuthUserResource
from models.operations import (
    OperationsGroup,
    OperationsMenu,
    OperationsMenuGroup,
    OperationsMenuUpdate,
)
from models.tool import Tool, ToolVersion
from public.api.operations_api import router
from service import access_control_service, operations_service


@compiles(LONGTEXT, "sqlite")
def compile_longtext(*args, **kwargs):
    return "TEXT"


class OperationsTests(unittest.TestCase):
    @contextmanager
    def session_scope(self):
        with Session(self.engine) as session:
            try:
                yield session
                session.commit()
            except BaseException:
                session.rollback()
                raise

    def get_user(self, uid):
        with self.session_scope() as session:
            user = session.get(AuthUser, uid)
            if user:
                session.expunge(user)
            return user

    def setUp(self):
        self.engine = create_engine(
            "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
        )
        for model in (
            AuthUser,
            AuthUserResource,
            Tool,
            ToolVersion,
            OperationsMenu,
            OperationsGroup,
            OperationsMenuGroup,
        ):
            model.__table__.create(self.engine)
        with self.session_scope() as session:
            session.add(OperationsGroup(id=1, name="日常运营", updated_by=3))
            session.add(OperationsGroup(id=2, name="财务运营", updated_by=3))
            for uid, project in ((1, "one"), (2, "two"), (3, "admin")):
                session.add(
                    AuthUser(
                        id=uid,
                        subject=str(uid),
                        username=project,
                        role="admin" if uid == 3 else "user",
                    )
                )
                session.add(
                    AuthUserResource(
                        user_id=uid, resource_type="project", resource_name=project
                    )
                )
            for tid, project in ((1, "one"), (2, "two"), (3, "one")):
                session.add(
                    Tool(
                        id=tid,
                        project=project,
                        filename=f"tool_{tid}.nt",
                        display_name=f"工具 {tid}",
                        current_version="v1" if tid != 3 else None,
                    )
                )
                if tid != 3:
                    session.add(
                        ToolVersion(
                            tool_id=tid,
                            version="v1",
                            content=bundle(),
                            content_sha256="a" * 64,
                        )
                    )
        patches = [
            patch.object(operations_service, "db_manager", self),
            patch.object(access_control_service, "db_manager", self),
            patch.object(settings, "auth_enabled", True),
            patch.object(settings, "auth_jwt_secret", "operations-test-" * 4),
            patch.object(auth_service, "get_user", side_effect=self.get_user),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(self.engine.dispose)
        self.tokens = {
            uid: auth_service.issue_web_token(self.get_user(uid)) for uid in (1, 2, 3)
        }
        app = FastAPI()
        app.include_router(router)
        app.add_middleware(AuthMiddleware)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def request(self, method, path, uid=3, **kwargs):
        headers = (
            {"Cookie": f"{settings.auth_cookie_name}={self.tokens[uid]}"} if uid else {}
        )
        return self.client.request(
            method, "/api/operations" + path, headers=headers, **kwargs
        )

    def publish(self, tid=1, **kwargs):
        return self.request(
            "PUT",
            f"/admin/tools/{tid}",
            json={"enabled": True, "group_id": 2 if tid == 2 else 1, **kwargs},
        )

    def test_publish_two_users_only_see_and_open_own_projects(self):
        self.assertEqual(self.publish(1).status_code, 200)
        self.assertEqual(self.publish(2).status_code, 200)
        for uid, own, other in ((1, 1, 2), (2, 2, 1)):
            self.assertEqual(
                [row["tool_id"] for row in self.request("GET", "/menus", uid).json()],
                [own],
            )
            self.assertEqual(self.request("GET", f"/tools/{own}", uid).status_code, 200)
            self.assertEqual(
                self.request("GET", f"/tools/{other}", uid).status_code, 403
            )
            self.assertEqual(
                self.request("PUT", f"/admin/tools/{own}", uid, json={}).status_code,
                403,
            )
            self.assertEqual(
                self.request("GET", f"/admin/tools/{own}", uid).status_code, 403
            )

    def test_unpublish_and_formal_version_deletion_remove_menu_and_direct_access(self):
        self.publish()
        self.assertEqual(self.publish(enabled=False).status_code, 200)
        self.assertEqual(self.request("GET", "/menus", 1).json(), [])
        self.assertEqual(self.request("GET", "/tools/1", 1).status_code, 404)
        self.publish()
        with self.session_scope() as session:
            version = session.get(ToolVersion, 1)
            version.status = "deleted"
            session.add(version)
        self.assertEqual(self.request("GET", "/menus", 1).json(), [])
        self.assertEqual(self.request("GET", "/tools/1", 1).status_code, 404)
        self.assertEqual(self.publish().status_code, 409)

    def test_unpublished_tools_cannot_be_exposed(self):
        self.assertEqual(self.publish(3).status_code, 409)
        self.assertEqual(self.request("GET", "/tools/3", 1).status_code, 404)
        self.assertEqual(self.publish(999).status_code, 404)

    def test_menu_configuration_sort_and_current_version_following(self):
        self.publish(1, menu_name="  数据查询  ", group_id=1, sort_order=5)
        self.publish(2, group_id=1, sort_order=1)
        rows = self.request("GET", "/menus").json()
        self.assertEqual([row["tool_id"] for row in rows], [2, 1])
        self.assertEqual(rows[1]["menu_name"], "数据查询")
        with self.session_scope() as session:
            tool = session.get(Tool, 1)
            tool.current_version = "v2"
            session.add(tool)
            session.add(
                ToolVersion(
                    tool_id=1,
                    version="v2",
                    content=bundle(),
                    content_sha256="b" * 64,
                )
            )
        self.assertEqual(self.request("GET", "/tools/1", 1).json()["version"], "v2")

    def test_login_expiry_disabled_user_and_revoked_project(self):
        self.publish()
        self.assertEqual(self.request("GET", "/menus", None).status_code, 401)
        with patch.object(settings, "auth_jwt_expires_minutes", -1):
            self.tokens[1] = auth_service.issue_web_token(self.get_user(1))
        self.assertEqual(self.request("GET", "/tools/1", 1).status_code, 401)
        self.tokens[1] = auth_service.issue_web_token(self.get_user(1))
        with self.session_scope() as session:
            grant = session.get(AuthUserResource, 1)
            session.delete(grant)
        self.assertEqual(self.request("GET", "/tools/1", 1).status_code, 403)
        with self.session_scope() as session:
            user = session.get(AuthUser, 1)
            user.is_active = False
            session.add(user)
        self.assertEqual(self.request("GET", "/menus", 1).status_code, 403)

    def test_admin_demotion_is_checked_against_database(self):
        stale = self.get_user(3)
        with self.session_scope() as session:
            user = session.get(AuthUser, 3)
            user.role = "user"
            session.add(user)
        with self.assertRaisesRegex(Exception, "管理员"):
            operations_service.save_config(stale, 1, OperationsMenuUpdate())

    def test_group_disable_rename_sort_and_reenable(self):
        self.publish(1)
        self.publish(2)
        changed = self.request(
            "PUT", "/admin/groups/2", json={"name": "财务报表", "sort_order": -1}
        )
        self.assertEqual(changed.status_code, 200)
        rows = self.request("GET", "/menus").json()
        self.assertEqual([r["tool_id"] for r in rows], [2, 1])
        self.assertEqual(rows[0]["menu_group"], "财务报表")
        self.request(
            "PUT", "/admin/groups/2", json={"name": "财务报表", "enabled": False}
        )
        self.assertEqual(self.request("GET", "/menus", 2).json(), [])
        self.assertEqual(self.request("GET", "/tools/2", 2).status_code, 404)
        self.assertEqual(self.publish(2).status_code, 409)
        self.request(
            "PUT", "/admin/groups/2", json={"name": "财务报表", "enabled": True}
        )
        self.assertEqual(self.request("GET", "/tools/2", 2).status_code, 200)

    def test_group_delete_requires_unpublish_or_move_and_does_not_remigrate(self):
        self.publish(1)
        self.assertEqual(self.request("DELETE", "/admin/groups/1").status_code, 409)
        self.publish(1, enabled=False)
        self.assertEqual(self.request("DELETE", "/admin/groups/1").status_code, 200)
        operations_service.migrate_legacy_groups()
        self.assertIsNone(self.request("GET", "/admin/tools/1").json()["group_id"])
        self.assertEqual(self.publish(1).status_code, 404)
        self.assertEqual(self.publish(1, group_id=2).status_code, 200)

    def test_group_creation_validation_and_admin_only(self):
        self.assertEqual(
            self.request("POST", "/admin/groups", 1, json={"name": "运营"}).status_code,
            403,
        )
        self.assertEqual(self.request("GET", "/admin/groups", 2).status_code, 403)
        self.assertEqual(self.request("DELETE", "/admin/groups/1", 1).status_code, 403)
        self.assertEqual(
            self.request(
                "PUT", "/admin/groups/1", 1, json={"name": "不允许"}
            ).status_code,
            403,
        )
        self.assertEqual(
            self.request("POST", "/admin/groups", json={"name": "   "}).status_code, 400
        )
        self.assertEqual(
            self.request(
                "POST", "/admin/groups", json={"name": "日常运营"}
            ).status_code,
            409,
        )
        result = self.request(
            "POST", "/admin/groups", json={"name": "新增菜单", "sort_order": 7}
        )
        self.assertEqual(result.status_code, 200)
        self.assertEqual(self.publish(1, group_id=result.json()["id"]).status_code, 200)
        self.assertEqual(self.publish(2, group_id=None).status_code, 409)

    def test_legacy_groups_migrate_once_preserving_disabled_tools_and_names(self):
        with self.session_scope() as session:
            session.add(
                OperationsMenu(
                    tool_id=1, menu_group="旧分组", enabled=True, updated_by=3
                )
            )
            session.add(
                OperationsMenu(
                    tool_id=2, menu_group="旧分组", enabled=False, updated_by=3
                )
            )
        operations_service.migrate_legacy_groups()
        first = self.request("GET", "/admin/tools/1").json()
        second = self.request("GET", "/admin/tools/2").json()
        self.assertEqual(first["group_id"], second["group_id"])
        self.assertEqual(first["menu_group"], "旧分组")
        self.assertFalse(second["enabled"])
        self.request(
            "PUT", f"/admin/groups/{first['group_id']}", json={"name": "改名后"}
        )
        operations_service.migrate_legacy_groups()
        self.assertEqual(
            self.request("GET", "/admin/tools/1").json()["menu_group"], "改名后"
        )
        self.assertEqual(len(self.request("GET", "/admin/groups").json()), 3)

    def test_deleted_tool_does_not_permanently_block_group_deletion(self):
        self.publish(1)
        with self.session_scope() as session:
            session.delete(session.get(Tool, 1))
        self.assertEqual(self.request("DELETE", "/admin/groups/1").status_code, 200)
        self.assertEqual(self.request("GET", "/menus", 1).json(), [])
        self.assertEqual(self.request("GET", "/tools/1", 1).status_code, 404)
