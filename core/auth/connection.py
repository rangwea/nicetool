"""Shared NiceTool identity resolution for HTTP and WebSocket connections."""

from starlette.requests import HTTPConnection

from core.auth.service import auth_service
from core.settings import settings


def authenticate_connection(connection: HTTPConnection, *, allow_bearer: bool = True):
    header = connection.headers.get("Authorization", "")
    if allow_bearer and header.startswith("Bearer "):
        context = auth_service.authenticate_bearer_token_context(header[7:].strip())
        if context:
            user, scopes = context
            connection.state.auth_token_scopes = scopes
            return user
    context = auth_service.authenticate_web_token_context(
        connection.cookies.get(settings.auth_cookie_name, "")
    )
    if context:
        user, scopes = context
        connection.state.auth_token_scopes = scopes
        return user
    return None
