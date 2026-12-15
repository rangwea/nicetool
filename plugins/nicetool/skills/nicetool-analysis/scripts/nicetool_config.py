import os

try:
    import tomllib
except ImportError:  # pragma: no cover - Python 2 compatibility path
    tomllib = None


DEFAULT_SERVER = "http://localhost:8000"


class ConfigError(ValueError):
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
    raise ConfigError(f"TOML 第 {line_number} 行仅支持字符串或布尔值")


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
                raise ConfigError(f"TOML 第 {line_number} 行 section 无效")
            current = result
            for part in section:
                current = current.setdefault(part, {})
            continue
        if "=" not in line:
            raise ConfigError(f"TOML 第 {line_number} 行缺少 =")
        key, raw_value = line.split("=", 1)
        key = key.strip()
        if not key:
            raise ConfigError(f"TOML 第 {line_number} 行 key 为空")
        current[key] = _parse_legacy_value(raw_value, line_number)
    return result


def load_config(explicit=None, environ=None):
    path, required = resolve_config_path(explicit, environ)
    if not os.path.isfile(path):
        if required:
            raise ConfigError(f"配置文件不存在: {path}")
        return {}, path
    try:
        if tomllib is not None:
            with open(path, "rb") as config_file:
                return tomllib.load(config_file), path
        with open(path, "r", encoding="utf-8") as config_file:
            return _parse_legacy_toml(config_file.read()), path
    except ConfigError:
        raise
    except (OSError, ValueError, TypeError) as error:
        raise ConfigError(f"配置文件解析失败 {path}: {error}")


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
        with open(path, "r", encoding="utf-8") as source:
            for line in source:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                values[key.strip()] = value.strip()
    return values
