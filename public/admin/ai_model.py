"""Administrator-owned shared AI model settings."""

from nicegui import ui
from sqlalchemy.exc import SQLAlchemyError
from starlette.requests import HTTPConnection

from core.auth.connection import authenticate_connection
from core.i18n import tr
from models.ai_model import AiModelUpdate
from public.admin.base_controller import BaseController, Menu
from service import ai_model_service as service


class AiModelController(BaseController):
    def menu(self):
        return Menu(icon="smart_toy", label=tr("AI 模型"), color="primary")

    def render(self):
        user = authenticate_connection(
            HTTPConnection(ui.context.client.request.scope), allow_bearer=False
        )
        with ui.column().classes("admin-workspace admin-workspace-form ai-settings-panel w-full gap-4"):
            ui.label(tr("共享 AI 模型")).classes("text-lg font-semibold")
            ui.label(
                tr("所有登录用户共用。Key 仅保存在服务端；留空表示保留原 Key。")
            ).classes("text-sm text-gray-500")
            try:
                config = service.get_config(user)
            except (SQLAlchemyError, ValueError, PermissionError):
                ui.label(tr("模型配置加载失败，请检查数据库")).classes("text-negative")
                return
            provider = ui.select(
                {
                    "deepseek": tr("DeepSeek（OpenAI 兼容接口）"),
                    "openai-compatible": tr("OpenAI 兼容接口"),
                },
                value=config["provider"],
                label=tr("供应商"),
            ).classes("w-full")
            base = ui.input(
                tr("API 基础地址（含 /v1，如供应商要求）"), value=config["base_url"]
            ).classes("w-full")
            model = ui.select(
                [config["model"]] if config["model"] else [],
                value=config["model"] or None,
                label=tr("模型 ID（可选择或手动输入，输入后按回车确认）"),
                with_input=True,
                new_value_mode="add-unique",
            ).classes("w-full")
            key = ui.input(
                "API Key",
                password=True,
                password_toggle_button=True,
            ).classes("w-full")
            key.set_visibility(not config["key_configured"])

            def replace_key():
                key.value = ""
                key.set_visibility(True)
                key_status.set_visibility(False)

            with ui.row().classes("items-center gap-3") as key_status:
                ui.label(tr("Key 已配置")).classes("text-sm text-gray-500")
                ui.button(tr("更换 Key"), on_click=replace_key).props("outline dense color=grey-7")
            key_status.set_visibility(config["key_configured"])
            enabled = ui.switch(tr("启用共享模型"), value=config["enabled"])

            def current_form():
                return AiModelUpdate(
                    provider=provider.value,
                    base_url=base.value,
                    model=model.value or "",
                    api_key=key.value or None,
                    enabled=enabled.value,
                )

            async def fetch_models():
                fetch_button.disable()
                try:
                    actor = authenticate_connection(
                        HTTPConnection(ui.context.client.request.scope),
                        allow_bearer=False,
                    )
                    result = await service.available_models(actor, current_form())
                    selected = model.value
                    options = result["models"]
                    if selected and selected not in options:
                        options.append(selected)
                    model.set_options(options, value=selected)
                    ui.notify(tr(result["message"]), type="info")
                except service.ModelConfigError as exc:
                    ui.notify(tr(str(exc)), type="negative", timeout=10000)
                except (ValueError, PermissionError):
                    ui.notify(tr("获取失败，请检查管理员权限和填写内容"), type="negative")
                finally:
                    fetch_button.enable()

            fetch_button = ui.button(tr("获取可用模型"), on_click=fetch_models).props(
                "outline color=grey-7"
            )
            ui.label(
                tr("获取与测试使用当前填写内容，不保存配置；Key 留空使用当前地址已保存的 Key。")
            ).classes("ai-settings-help text-xs text-gray-500")

            def save():
                try:
                    actor = authenticate_connection(
                        HTTPConnection(ui.context.client.request.scope),
                        allow_bearer=False,
                    )
                    saved = service.save_config(
                        actor,
                        current_form(),
                    )
                    key.value = ""
                    key.set_visibility(not saved["key_configured"])
                    key_status.set_visibility(saved["key_configured"])
                    ui.notify(tr("已保存，新请求立即生效"), type="positive")
                except (ValueError, PermissionError):
                    key.value = ""
                    ui.notify(tr("保存失败，请检查配置和管理员权限"), type="negative")

            async def test():
                try:
                    actor = authenticate_connection(
                        HTTPConnection(ui.context.client.request.scope),
                        allow_bearer=False,
                    )
                    await service.test_connection(actor, current_form())
                    ui.notify(tr("当前配置测试成功，尚未保存"), type="positive")
                except service.ModelConfigError as exc:
                    ui.notify(tr(str(exc)), type="negative", timeout=10000)
                except (ValueError, PermissionError):
                    ui.notify(tr("连接失败，请检查当前填写内容和权限"), type="negative")

            with ui.row().classes("ai-settings-actions w-full gap-2"):
                ui.button(tr("保存"), on_click=save)
                ui.button(tr("测试当前配置（不保存）"), on_click=test).props("outline color=grey-7")


ai_model_controller = AiModelController()
