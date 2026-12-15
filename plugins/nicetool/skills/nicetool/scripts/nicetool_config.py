from __future__ import unicode_literals

import io
import os

try:
    import tomllib
except ImportError:  # pragma: no cover - Python 2 compatibility path
    tomllib = None


DEFAULT_SERVER = "http://localhost:8000"


class ConfigError(Exception):
    pass


def default_config_path(environ=None):
    if environ is None:
        environ = os.environ
    config_home = environ.get("XDG_CONFIG_HOME")
    if config_home:
        return os.path.join(os.path.expanduser(config_home), "nicetool", "config.toml")
    return os.path.join(os.path.expanduser("~"), ".config", "nicetool", "config.toml")


def resolve_config_path(explicit=None, environ=None):
    if environ is None:
        environ = os.environ
    configured = explicit or environ.get("NICETOOL_CONFIG")
    if configured:
        return os.path.abspath(os.path.expanduser(configured)), True
    return default_config_path(environ), False


def _strip_comment(line):
    quote = None
    escaped = False
    result = []
    for char in line:
        if escaped:
            result.append(char)
            escaped = False
            continue
        if char == "\\" and quote == '"':
            result.append(char)
            escaped = True
            continue
        if char in ("'", '"'):
            if quote == char:
                quote = None
            elif quote is None:
                quote = char
            result.append(char)
            continue
        if char == "#" and quote is None:
            break
        result.append(char)
    return "".join(result).strip()


def _parse_legacy_value(raw, line_number):
    raw = raw.strip()
    if raw in ("true", "false"):
        return raw == "true"
    if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in ("'", '"'):
        value = raw[1:-1]
        if raw[0] == '"':
            value = value.replace('\\"', '"').replace("\\\\", "\\")
        return value
    raise ConfigError("TOML 第 {0} 行仅支持字符串或布尔值".format(line_number))


def _parse_legacy_toml(text):
    result = {}
    current = result
    for line_number, original in enumerate(text.splitlines(), 1):
        line = _strip_comment(original)
        if not line:
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].strip().split(".")
            if not section or any(not part for part in section):
                raise ConfigError("TOML 第 {0} 行 section 无效".format(line_number))
            current = result
            for part in section:
                current = current.setdefault(part, {})
            continue
        if "=" not in line:
            raise ConfigError("TOML 第 {0} 行缺少 =".format(line_number))
        key, raw_value = line.split("=", 1)
        key = key.strip()
        if not key:
            raise ConfigError("TOML 第 {0} 行 key 为空".format(line_number))
        current[key] = _parse_legacy_value(raw_value, line_number)
    return result


def load_config(explicit=None, environ=None):
    path, required = resolve_config_path(explicit, environ)
    if not os.path.isfile(path):
        if required:
            raise ConfigError("配置文件不存在: {0}".format(path))
        return {}, path
    try:
        if tomllib is not None:
            with open(path, "rb") as config_file:
                return tomllib.load(config_file), path
        with io.open(path, "r", encoding="utf-8") as config_file:
            return _parse_legacy_toml(config_file.read()), path
    except ConfigError:
        raise
    except Exception as error:
        raise ConfigError("配置文件解析失败 {0}: {1}".format(path, error))


def load_credentials(environ=None):
    if environ is None:
        environ = os.environ
    path = environ.get("NICETOOL_CREDENTIALS")
    if not path:
        config_home = environ.get("XDG_CONFIG_HOME") or os.path.join("~", ".config")
        path = os.path.join(config_home, "nicetool", "credentials.env")
    path = os.path.abspath(os.path.expanduser(path))
    values = {}
    if os.path.isfile(path):
        with io.open(path, "r", encoding="utf-8") as source:
            for line in source:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                values[key.strip()] = value.strip()
    return values


def resolve_runtime(
    explicit_environment=None,
    explicit_config=None,
    explicit_server=None,
    explicit_token=None,
    environ=None,
):
    if environ is None:
        environ = os.environ
    config, config_path = load_config(explicit_config, environ)
    requested_environment = explicit_environment or environ.get("NICETOOL_ENV")
    environment = requested_environment
    if not environment and not explicit_server:
        environment = config.get("default_environment")
    profile = None
    if environment:
        environments = config.get("environments") or {}
        profile = environments.get(environment)
        if not isinstance(profile, dict):
            raise ConfigError("环境不存在: {0}".format(environment))

    profile_url = profile.get("url") if profile else None
    if profile is not None and not profile_url:
        raise ConfigError("环境 {0} 未配置 url".format(environment))
    server = (
        explicit_server
        or profile_url
        or environ.get("NICETOOL_URL")
        or DEFAULT_SERVER
    ).rstrip("/")

    token = explicit_token
    token_env = profile.get("token_env") if profile else None
    if token is None and token_env:
        token = environ.get(token_env) or load_credentials(environ).get(token_env)
        if not token:
            raise ConfigError(
                "环境 {0} 的 Token 未设置: {1}".format(environment, token_env)
            )
    if token is None:
        token = environ.get("NICETOOL_TOKEN", "")

    return {
        "config_path": config_path,
        "environment": "custom" if explicit_server else environment,
        "selected_environment": environment,
        "production": bool(profile and profile.get("production", False)),
        "server": server,
        "token": token,
    }
