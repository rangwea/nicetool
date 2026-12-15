"""UI 回调使用当前连接重新认证，避免复用过期的页面身份。"""

from nicegui import ui

from core.auth.connection import authenticate_connection


def authenticated_user():
    return authenticate_connection(ui.context.client.request, allow_bearer=False)
