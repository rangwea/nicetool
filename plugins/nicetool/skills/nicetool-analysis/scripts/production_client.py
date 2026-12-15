"""Configured authenticated client. Python 3.9+, standard library only."""

import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from nicetool_config import ConfigError, load_config, load_credentials

SECTION = "nicetool_analysis"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def resolve_connection():
    config, _ = load_config()
    profile = config.get(SECTION)
    if not isinstance(profile, dict):
        raise ConfigError("请初始化配置文件中的 " + SECTION + " 地址和 token_env")
    server = profile.get("url", "")
    if not isinstance(server, str):
        raise ConfigError("服务地址必须是字符串")
    parsed = urlsplit(server)
    local = parsed.hostname in {"localhost", "127.0.0.1", "::1"}
    if (
        not parsed.hostname
        or (parsed.scheme != "https" and not (local and parsed.scheme == "http"))
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError(
            "服务地址须为 HTTPS（本地允许 HTTP），不能包含凭据、查询参数或片段"
        )
    key = profile.get("token_env")
    if not isinstance(key, str) or not key:
        raise ValueError("请配置 " + SECTION + ".token_env")
    token = os.environ.get(key) or load_credentials().get(key)
    if not token or "\r" in token or "\n" in token:
        raise ValueError("缺少有效的服务凭据，请检查 " + SECTION + ".token_env")
    return server.rstrip("/"), token


def production_token():
    # Compatibility for callers; resolution no longer depends on prod profiles.
    return resolve_connection()[1]


def request(path, body=None):
    server, token = resolve_connection()
    headers = {
        "Authorization": "Bearer " + token,
        "Accept": "application/json",
    }
    data = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body, ensure_ascii=False).encode()
    req = Request(server + path, data=data, headers=headers)
    try:
        with build_opener(NoRedirect()).open(req, timeout=30) as response:
            return json.load(response)
    except HTTPError as exc:
        # Never emit response bodies: upstream login/gateway pages can contain credentials.
        raise ValueError(
            f"服务 API 返回 HTTP {exc.code}；请检查登录、权限与服务部署"
        ) from None
    except URLError:
        raise ValueError("无法连接配置的 NiceTool 服务") from None


def run(main):
    try:
        print(json.dumps(main(), ensure_ascii=False, indent=2))
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False))
        raise SystemExit(1)
