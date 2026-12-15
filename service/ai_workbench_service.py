"""平台与独立 AI 工作台的无凭证跳转协议。"""

from urllib.parse import urlencode, urlsplit, urlunsplit


def _web_url(value: str) -> str:
    parts = urlsplit(value)
    local = parts.hostname in {"localhost", "127.0.0.1", "::1"}
    if (
        not parts.hostname
        or parts.username
        or parts.password
        or (parts.scheme != "https" and not (local and parts.scheme == "http"))
        or parts.query
        or parts.fragment
    ):
        raise ValueError(
            "工作台地址须为 HTTPS 地址，本地允许 HTTP；不能包含凭证、查询参数或片段"
        )
    return value.rstrip("/")


def workbench_url(
    base: str, mode: str, prompt: str, public_url: str, center_path: str
) -> str:
    if mode not in {"search", "create"}:
        raise ValueError("不支持的工作台模式")
    base = _web_url(base)
    if not public_url:
        raise ValueError("请配置 PUBLIC_URL，以便从 AI 工作台返回工具中心")
    center = _web_url(public_url) + center_path
    parts = urlsplit(base)
    fragment = "nicetool?" + urlencode(
        {"mode": mode, "prompt": prompt[:2000], "center": center}
    )
    return urlunsplit(
        (parts.scheme, parts.netloc, parts.path.rstrip("/") + "/", "", fragment)
    )
