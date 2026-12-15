"""枚举完整生命周期及导入解析的隔离回归。"""

from contextlib import contextmanager
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from sqlmodel import Session, create_engine

from models.enum_definition import (
    EnumDefinition,
    EnumDefinitionCreate,
    EnumDefinitionUpdate,
)
from service import enum_service
from service.enum_parser import parse_java_enum, parse_json_values


class EnumServiceTests(TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        EnumDefinition.__table__.create(self.engine)
        self.addCleanup(self.engine.dispose)
        replacement = patch.object(
            enum_service,
            "db_manager",
            SimpleNamespace(session_scope=self.session_scope),
        )
        replacement.start()
        self.addCleanup(replacement.stop)

    @contextmanager
    def session_scope(self):
        with Session(self.engine) as session:
            try:
                yield session
                session.commit()
            except Exception:
                session.rollback()
                raise

    def test_create_search_update_clear_values_and_delete(self):
        created = enum_service.create_enum_definition(
            EnumDefinitionCreate(
                name="status",
                description="业务状态",
                values=[{"key": "READY", "value": "1"}],
            )
        )
        self.assertEqual(
            enum_service.get_enum_definition_by_name("status").id, created.id
        )
        self.assertEqual(len(enum_service.list_enum_definitions(search="业务状态")), 1)
        self.assertEqual(enum_service.list_enum_definitions(skip=1, limit=1), [])
        enum_service.update_enum_definition(
            created.id, EnumDefinitionUpdate(name="state", values=[])
        )
        self.assertIsNone(enum_service.get_enum_definition_by_name("status"))
        self.assertEqual(enum_service.get_enum_definition(created.id).values, [])
        self.assertTrue(enum_service.delete_enum_definition(created.id))
        self.assertFalse(enum_service.delete_enum_definition(created.id))
        self.assertIsNone(enum_service.get_enum_definition(created.id))

    def test_duplicate_names_and_keys_are_rejected_without_partial_records(self):
        enum_service.create_enum_definition(EnumDefinitionCreate(name="existing"))
        with self.assertRaisesRegex(ValueError, "已存在"):
            enum_service.create_enum_definition(EnumDefinitionCreate(name="existing"))
        with self.assertRaisesRegex(ValueError, "不能重复"):
            enum_service.create_enum_definition(
                EnumDefinitionCreate(name="bad", values=[{"key": "A"}, {"key": "A"}])
            )
        self.assertIsNone(enum_service.get_enum_definition_by_name("bad"))

    def test_json_formats_and_invalid_input(self):
        self.assertEqual(parse_json_values('{"A":1}')[0]["value"], "1")
        self.assertEqual(parse_json_values('[{"key":"B","value":"2"}]')[0]["key"], "B")
        for value in ("", "{", "42", "[{}]"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_json_values(value)

    def test_java_enum_and_invalid_input(self):
        values = parse_java_enum(
            'public enum State { READY(1, "就绪"), DONE(2, "完成"); }'
        )
        self.assertEqual(
            [(item["key"], item["value"]) for item in values],
            [("1", "就绪"), ("2", "完成")],
        )
        with self.assertRaises(ValueError):
            parse_java_enum("not an enum")
