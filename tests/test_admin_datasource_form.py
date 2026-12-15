"""UI 提交校验与数据源模型约定保持一致。"""

from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from public.admin.datasource import DataSourceController


def field(value):
    return SimpleNamespace(value=value)


class DataSourceFormTests(TestCase):
    def test_edit_with_empty_password_can_save_other_fields(self):
        controller = DataSourceController()
        dialog = Mock()
        with (
            patch(
                "public.admin.datasource.datasource_service.update_datasource"
            ) as update,
            patch("public.admin.datasource.ui.notify"),
            patch.object(controller, "refresh_data"),
        ):
            update.return_value = SimpleNamespace(name="local")
            controller.update_datasource(
                dialog,
                1,
                field("local"),
                field("changed"),
                field("localhost"),
                field(3306),
                field("demo"),
                field(""),
                field("preview"),
                None,
                field(False),
            )
            update.assert_called_once()
            payload = update.call_args.args[1]
            self.assertEqual(payload.password, "")
            self.assertEqual(payload.description, "changed")
            dialog.close.assert_called_once()
