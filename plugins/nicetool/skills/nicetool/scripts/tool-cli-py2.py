#!/usr/bin/env python2
# -*- coding: utf-8 -*-
"""NiceTool CLI for legacy Python 2.7 environments.

Keep the HTTP contract and commands aligned with tool-cli.py. New development
should use the Python 3.6+ client; this file exists only for legacy hosts.
"""

from __future__ import print_function, unicode_literals

import argparse
import io
import json
import os
import subprocess
import sys
import time
from datetime import datetime
try:
    import __builtin__ as builtins
except ImportError:
    import builtins
try:
    from urllib import urlencode
    from urlparse import urlsplit, urlunsplit
    from urllib2 import HTTPError, Request, URLError, urlopen
except ImportError:  # Allows smoke tests when Python 2 is unavailable.
    from urllib.error import HTTPError, URLError
    from urllib.parse import urlencode, urlsplit, urlunsplit
    from urllib.request import Request, urlopen


SCRIPT_PATH = os.path.realpath(__file__)
SKILL_ROOT = os.path.dirname(os.path.dirname(SCRIPT_PATH))
sys.path.insert(0, os.path.dirname(SCRIPT_PATH))

from nicetool_config import ConfigError, resolve_runtime

PY2 = sys.version_info[0] == 2
try:
    text_type = unicode
except NameError:
    text_type = str

input_func = getattr(builtins, "raw_input", input)


def _text(value):
    if value is None:
        return ""
    if isinstance(value, text_type):
        return value
    try:
        return text_type(value)
    except UnicodeDecodeError:
        return value.decode("utf-8", "replace")


def _print(value="", stream=None):
    stream = stream or sys.stdout
    value = _text(value)
    if PY2:
        stream.write(value.encode("utf-8") + b"\n")
    else:
        stream.write(value + "\n")


def _json_dump(value):
    return json.dumps(value, ensure_ascii=False, indent=2)


class ApiError(Exception):
    def __init__(self, status_code, data, message):
        Exception.__init__(self, message)
        self.status_code = status_code
        self.data = data or {}


class MethodRequest(Request):
    def __init__(self, url, data=None, headers=None, method="GET"):
        self._method = method
        Request.__init__(self, url, data=data, headers=headers or {})

    def get_method(self):
        return self._method


def build_public_url(server, path_or_url):
    if not path_or_url:
        return server.rstrip("/")
    returned = urlsplit(path_or_url)
    if returned.scheme and returned.netloc:
        return path_or_url
    base = urlsplit(server.rstrip("/"))
    base_path = base.path.rstrip("/")
    returned_path = "/" + returned.path.lstrip("/")
    if base_path and (
        returned_path == base_path or returned_path.startswith(base_path + "/")
    ):
        final_path = returned_path
    else:
        final_path = base_path + returned_path
    return urlunsplit(
        (base.scheme, base.netloc, final_path, returned.query, returned.fragment)
    )


def normalize_error_payload(data):
    source = data or {}
    message = (
        source.get("message")
        or source.get("detail")
        or source.get("error")
        or "请求失败"
    )
    result = dict(
        (key, value)
        for key, value in source.items()
        if key
        not in {"success", "code", "message", "detail", "error", "next_action"}
    )
    result.update(
        {
            "success": False,
            "code": source.get("code") or "request_failed",
            "message": message,
            "next_action": source.get("next_action") or "inspect_error",
        }
    )
    return result


def make_request(url, method="GET", data=None, timeout=30):
    headers = {"Content-Type": "application/json"}
    token = getattr(make_request, "token", "")
    if token:
        headers["Authorization"] = "Bearer " + token
    body = None
    if data is not None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
    request = MethodRequest(url, data=body, headers=headers, method=method)
    try:
        response = urlopen(request, timeout=timeout)
        try:
            return json.loads(response.read().decode("utf-8"))
        finally:
            response.close()
    except HTTPError as exc:
        payload = exc.read().decode("utf-8", "replace")
        try:
            normalized = normalize_error_payload(json.loads(payload))
            raise ApiError(exc.code, normalized, normalized["message"])
        except ValueError:
            raise ApiError(exc.code, None, "HTTP {0}: {1}".format(exc.code, payload))
    except URLError as exc:
        raise ApiError(0, None, "连接失败: {0}".format(exc.reason))


def make_raw_request(url, timeout=30):
    headers = {"Accept": "text/plain, */*"}
    token = getattr(make_request, "token", "")
    if token:
        headers["Authorization"] = "Bearer " + token
    try:
        response = urlopen(MethodRequest(url, headers=headers), timeout=timeout)
        try:
            return response.getcode(), response.read().decode("utf-8", "replace")
        finally:
            response.close()
    except HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", "replace")
    except URLError as exc:
        return 0, "连接失败: {0}".format(exc.reason)


def resolve_project_root():
    configured = os.environ.get("NICETOOL_PROJECT_ROOT")
    if configured:
        return os.path.abspath(os.path.expanduser(configured))
    candidate = os.path.abspath(os.getcwd())
    while True:
        if os.path.isfile(os.path.join(candidate, "main.py")):
            return candidate
        if os.path.isdir(os.path.join(candidate, "logs", "tools")):
            return candidate
        parent = os.path.dirname(candidate)
        if parent == candidate:
            return os.path.abspath(os.getcwd())
        candidate = parent


def resolve_file_path(path):
    return os.path.abspath(os.path.expanduser(path))


def ensure_parent(path):
    parent = os.path.dirname(path)
    if parent and not os.path.isdir(parent):
        os.makedirs(parent)


def read_utf8(path):
    with io.open(path, "r", encoding="utf-8") as handle:
        return handle.read()


def write_utf8(path, content):
    ensure_parent(path)
    with io.open(path, "w", encoding="utf-8") as handle:
        handle.write(_text(content))


def print_table(headers, rows):
    if not rows:
        _print("(无数据)")
        return
    rows = [[_text(cell) for cell in row] for row in rows]
    widths = [len(_text(header)) for header in headers]
    for row in rows:
        for index, cell in enumerate(row):
            widths[index] = max(widths[index], len(cell))
    header_line = " | ".join(
        _text(header).ljust(widths[index]) for index, header in enumerate(headers)
    )
    _print(header_line)
    _print("-" * len(header_line))
    for row in rows:
        _print(" | ".join(cell.ljust(widths[index]) for index, cell in enumerate(row)))


def pack(path):
    if os.path.isdir(path):
        return json.dumps({k: read_utf8(os.path.join(path,k)) for k in ("index.html","server.py")}, ensure_ascii=False)
    return read_utf8(path)


def extract(path, content):
    for key in ("index.html","server.py"):
        write_utf8(os.path.join(path,key), json.loads(content)[key])


def _read_tool_content(args):
    if args.file:
        return pack(resolve_file_path(args.file))
    if args.stdin:
        data = sys.stdin.read()
        return data.decode("utf-8") if isinstance(data, bytes) else data
    raise ApiError(400, None, "必须指定 --file 或 --stdin")


def _local_tool_path(project, name):
    return os.path.join(resolve_project_root(), "tools", project, name)


def _read_publish_content(args):
    if args.file or args.stdin:
        return _read_tool_content(args)
    path = _local_tool_path(args.project, args.name)
    if not os.path.isdir(path):
        raise ApiError(404, None, "本地工具文件不存在: {0}".format(path))
    return pack(path)


def _sidecar_path(path):
    return path + ".nicetool.json"


def _format_size(size):
    if size < 1024:
        return "{0} B".format(size)
    if size < 1024 * 1024:
        return "{0:.1f} KB".format(size / 1024.0)
    return "{0:.1f} MB".format(size / float(1024 * 1024))


def cmd_list(args):
    url = args.server + "/api/tools"
    if args.project:
        url += "?project=" + args.project
    result = make_request(url)
    if args.json:
        _print(_json_dump(result))
        return
    tools = result.get("tools", [])
    _print("共 {0} 个工具\n".format(result.get("total", len(tools))))
    print_table(
        ["项目", "名称", "标题", "描述", "创建时间"],
        [
            [
                item.get("project", ""),
                item.get("name", ""),
                item.get("title", "")[:20],
                item.get("description", "")[:30],
                item.get("created_at", ""),
            ]
            for item in tools
        ],
    )


def cmd_projects(args):
    result = make_request(args.server + "/api/tools/projects")
    if args.json:
        _print(_json_dump(result))
        return
    projects = result.get("projects", [])
    _print("共 {0} 个项目:\n".format(len(projects)))
    for project in projects:
        _print("  - " + _text(project))


def cmd_get(args):
    url = "{0}/api/tools/{1}/{2}?content=true".format(
        args.server, args.project, args.name
    )
    result = make_request(url)
    meta = result.get("meta", {})
    content = result.get("content", "")
    if args.output:
        path = resolve_file_path(args.output)
        extract(path, content)
        sidecar = _sidecar_path(path)
        write_utf8(
            sidecar,
            _json_dump(
                {
                    "project": args.project,
                    "name": args.name,
                    "revision": meta.get("revision"),
                    "server": args.server,
                }
            ),
        )
        payload = {"success": True, "output": path, "sidecar": sidecar}
        _print(_json_dump(payload) if args.json else "✓ 已写入: " + path)
        return
    if args.json:
        _print(_json_dump(result))
        return
    for label, key in (
        ("项目", "project"),
        ("名称", "name"),
        ("标题", "title"),
        ("描述", "description"),
        ("创建者", "creator"),
        ("标签", "tags"),
        ("创建时间", "created_at"),
        ("更新时间", "updated_at"),
        ("Revision", "revision"),
        ("路径", "path"),
    ):
        _print("{0}: {1}".format(label, _text(meta.get(key, ""))))
    _print("\n" + "=" * 60 + "\n代码内容:\n" + "=" * 60)
    _print(content)


def cmd_create(args):
    if args.file or args.stdin:
        content = _read_tool_content(args)
    else:
        content = pack(os.path.join(os.path.dirname(__file__), "..", "references", "web"))
    path = _local_tool_path(args.project, args.name)
    if os.path.exists(path):
        raise ApiError(409, None, "工具已存在: {0}".format(path))
    extract(path, content)
    result = {"success": True, "project": args.project, "name": args.name, "path": path}
    _print(_json_dump(result) if args.json else "✓ 本地创建成功: {0}/{1}\n  路径: {2}".format(args.project, args.name, path))


def cmd_publish(args):
    _confirm_production_write(args, "publish")
    url = "{0}/api/tools/{1}/{2}/publish".format(args.server, args.project, args.name)
    result = make_request(url, method="POST", data={"content": _read_publish_content(args)})
    if args.json:
        _print(_json_dump(result))
        return
    if not result.get("success"):
        raise ApiError(400, result, result.get("message") or "发布失败")
    public_url = build_public_url(
        args.server,
        result.get("url") or "/user/tools/{0}/{1}".format(args.project, args.name),
    )
    _print("✓ 发布成功: {0}/{1}\n  正式地址: {2}".format(args.project, args.name, public_url))


def cmd_status(args):
    url = "{0}/api/tools/{1}/{2}/state".format(args.server, args.project, args.name)
    result = make_request(url)
    if args.json:
        _print(_json_dump(result))
        return
    tool = result.get("tool", {})
    state = result.get("state", {})
    _print("✓ 工具状态: {0}/{1}".format(args.project, args.name))
    _print("  当前版本: {0}".format(tool.get("current_version") or "未发布"))
    _print("  已发布: {0}".format("是" if state.get("published") else "否"))
    _print("  更新时间: {0}".format(tool.get("updated_at") or "-"))


def cmd_delete(args):
    _confirm_production_write(args, "delete")
    if not getattr(args, "production", False) and not args.yes:
        prompt = "确定要删除 {0}/{1}? [y/N] ".format(args.project, args.name)
        answer = input_func(prompt.encode("utf-8") if PY2 else prompt)
        if answer.lower() != "y":
            _print("已取消")
            return
    url = "{0}/api/tools/{1}/{2}".format(args.server, args.project, args.name)
    result = make_request(url, method="DELETE")
    _print(_json_dump(result) if args.json else "✓ 删除成功: {0}/{1}".format(args.project, args.name))


def _print_write_target(args, action):
    _print("环境: {0}".format(getattr(args, "environment", None) or "custom"))
    _print("服务: {0}".format(args.server))
    _print("工具: {0}/{1}".format(args.project, args.name))
    _print("动作: {0}".format(action))


def _confirm_production_write(args, action):
    if not getattr(args, "production", False):
        return
    if getattr(args, "yes", False):
        if not getattr(args, "json", False):
            _print_write_target(args, action)
        return
    if getattr(args, "json", False) or not sys.stdin.isatty():
        raise ApiError(
            400,
            {
                "success": False,
                "code": "production_confirmation_required",
                "message": "拒绝非交互式生产操作，请显式传入 --yes",
                "next_action": "confirm_production_action",
            },
            "拒绝非交互式生产操作，请显式传入 --yes",
        )
    _print_write_target(args, action)
    prompt = "确认继续? [y/N] "
    answer = input_func(prompt.encode("utf-8") if PY2 else prompt)
    if answer.lower() != "y":
        _print("已取消")
        raise SystemExit(0)


def cmd_preview(args):
    if bool(args.project) != bool(args.name):
        raise ApiError(400, None, "固定预览必须同时提供 project 和 name")
    if args.project:
        url = "{0}/api/tools/preview/{1}/{2}".format(args.server, args.project, args.name)
    else:
        url = args.server + "/api/tools/preview"
    content = _read_tool_content(args)
    validator = os.path.join(os.path.dirname(os.path.abspath(__file__)), "validate-tool.py")
    python = sys.executable if sys.version_info[0] == 3 else "python3"
    check = subprocess.Popen([python, "-I", validator, "-"], stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    _, error = check.communicate(content.encode("utf-8"))
    if check.returncode:
        raise ApiError(422, None, error.decode("utf-8", "replace").strip())
    result = make_request(url, method="POST", data={"content": content})
    result["preview_url"] = build_public_url(
        args.server, result.get("preview_url") or result.get("url", "")
    )
    if result.get("log_url"):
        result["log_url"] = build_public_url(args.server, result["log_url"])
    if args.json:
        _print(_json_dump(result))
        return
    _print("✓ 预览地址: " + result["preview_url"])
    if result.get("log_url"):
        _print("  日志地址: " + result["log_url"])


def cmd_databases(args):
    url = args.server + "/api/datasources"
    if args.type:
        url += "?type=" + args.type
    result = make_request(url)
    if args.json:
        _print(_json_dump(result))
        return
    items = result.get("datasources", [])
    _print("共 {0} 个数据源\n".format(result.get("total", len(items))))
    print_table(
        ["名称", "类型", "主机", "端口", "数据库", "状态", "描述"],
        [
            [
                item.get("name", ""),
                item.get("type", "").upper(),
                item.get("host", ""),
                item.get("port", ""),
                item.get("database", ""),
                "启用" if item.get("is_active") else "禁用",
                (item.get("description") or "")[:30],
            ]
            for item in items
        ],
    )


def cmd_variables(args):
    url = args.server + "/api/variables"
    if args.search:
        url += "?" + urlencode({"search": args.search})
    result = make_request(url)
    if args.json:
        _print(_json_dump(result))
        return
    items = result.get("variables", [])
    _print("共 {0} 个变量\n".format(result.get("total", len(items))))
    print_table(
        ["Key", "备注"],
        [[item.get("key", ""), item.get("remark", "")] for item in items],
    )


def cmd_toollog(args):
    base = os.path.join(resolve_project_root(), "logs", "tools")
    if args.project and args.name:
        path = os.path.join(base, args.project, args.name, "tool.log")
        if not os.path.isfile(path):
            raise ApiError(404, None, "日志文件不存在: " + path)
        lines = args.lines or 50
        if args.follow:
            subprocess.call(["tail", "-f", "-n", str(lines), path])
        elif args.grep:
            subprocess.call(["grep", "--color=auto", "-n", args.grep, path])
        else:
            subprocess.call(["tail", "-n", str(lines), path])
        return
    rows = []
    if os.path.isdir(base):
        for project in sorted(os.listdir(base)):
            project_dir = os.path.join(base, project)
            if not os.path.isdir(project_dir):
                continue
            for name in sorted(os.listdir(project_dir)):
                path = os.path.join(project_dir, name, "tool.log")
                if os.path.isfile(path):
                    stat = os.stat(path)
                    rows.append([project, name, _format_size(stat.st_size), datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S")])
    print_table(["项目", "名称", "日志大小", "最后修改"], rows)


def cmd_prelog(args):
    if getattr(args, "json", False):
        from preview_log import snapshot

        result = snapshot(args, make_request, make_raw_request)
        _print(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
        if not result["success"]:
            sys.exit(1)
        return
    lines = args.lines or 50
    if args.target:
        if args.name:
            url = "{0}/api/tools/preview/log/fixed/{1}/{2}".format(args.server, args.target, args.name)
            label = args.target + "/" + args.name
        else:
            url = "{0}/api/tools/preview/log/{1}".format(args.server, args.target)
            label = args.target[:16] + "..."
        status, content = make_raw_request(url + "?lines=" + str(lines))
        if status != 200:
            raise ApiError(status, None, "获取预览日志失败: " + label)
        if args.grep:
            for index, line in enumerate(content.splitlines(), 1):
                if args.grep.lower() in line.lower():
                    _print("{0}: {1}".format(index, line))
        elif args.follow:
            _print(content)
            seen = len(content.splitlines())
            try:
                while True:
                    time.sleep(1)
                    status, latest = make_raw_request(url + "?lines=1000")
                    latest_lines = latest.splitlines()
                    if status == 200 and len(latest_lines) > seen:
                        for line in latest_lines[seen:]:
                            _print(line)
                        seen = len(latest_lines)
            except KeyboardInterrupt:
                pass
        else:
            _print(content)
        return
    result = make_request(args.server + "/api/tools/preview/list")
    rows = []
    for item in result.get("tools", []):
        rows.append([item["token"][:16] + "...", item.get("title") or "-", _format_size(item["log_size"]) if item["has_log"] else "(无日志)", item["created_at"]])
    print_table(["Token", "名称", "日志大小", "最后修改"], rows)


def build_parser():
    parser = argparse.ArgumentParser(description="NiceTool CLI (Python 2.7 legacy)")
    parser.add_argument("--server", default=None)
    parser.add_argument("--token", default=None)
    parser.add_argument("--env", dest="environment")
    parser.add_argument("--config")
    parser.add_argument("--skill-root", action="store_true")
    parser.add_argument("--json", action="store_true")
    sub = parser.add_subparsers(dest="command")
    command = sub.add_parser("list"); command.add_argument("--project", "-p"); command.set_defaults(func=cmd_list)
    command = sub.add_parser("projects"); command.set_defaults(func=cmd_projects)
    command = sub.add_parser("get"); command.add_argument("project"); command.add_argument("name"); command.add_argument("--output", "-o"); command.set_defaults(func=cmd_get)
    command = sub.add_parser("create"); _tool_args(command); command.add_argument("--title"); command.add_argument("--description"); command.add_argument("--creator"); command.add_argument("--tags"); command.set_defaults(func=cmd_create)
    command = sub.add_parser("publish"); _tool_args(command); command.add_argument("--yes", "-y", action="store_true"); command.set_defaults(func=cmd_publish)
    command = sub.add_parser("status"); command.add_argument("project"); command.add_argument("name"); command.set_defaults(func=cmd_status)
    command = sub.add_parser("delete"); command.add_argument("project"); command.add_argument("name"); command.add_argument("--yes", "-y", action="store_true"); command.set_defaults(func=cmd_delete)
    command = sub.add_parser("preview"); command.add_argument("project", nargs="?"); command.add_argument("name", nargs="?"); _content_args(command); command.set_defaults(func=cmd_preview)
    command = sub.add_parser("databases"); command.add_argument("--type", "-t"); command.set_defaults(func=cmd_databases)
    command = sub.add_parser("variables"); command.add_argument("--search", "-s"); command.set_defaults(func=cmd_variables)
    command = sub.add_parser("toollog"); _log_args(command, project_name=True); command.set_defaults(func=cmd_toollog)
    command = sub.add_parser("prelog"); command.add_argument("target", nargs="?"); command.add_argument("name", nargs="?"); _log_args(command, project_name=False); command.add_argument("--max-chars", type=int, default=8000, help="JSON 日志末尾字符数"); command.set_defaults(func=cmd_prelog)
    return parser


def _content_args(parser):
    parser.add_argument("--file", "-f")
    parser.add_argument("--stdin", action="store_true")


def _tool_args(parser):
    parser.add_argument("project")
    parser.add_argument("name")
    _content_args(parser)


def _log_args(parser, project_name):
    if project_name:
        parser.add_argument("project", nargs="?")
        parser.add_argument("name", nargs="?")
    parser.add_argument("--follow", "-f", action="store_true")
    parser.add_argument("--lines", "-n", type=int)
    parser.add_argument("--grep", "-g")


def main():
    parser = build_parser()
    args = parser.parse_args()
    if args.skill_root:
        _print(SKILL_ROOT)
        return 0
    if not getattr(args, "command", None):
        parser.print_help()
        return 1
    if args.command == "create":
        args.func(args)
        return 0
    try:
        runtime = resolve_runtime(
            explicit_environment=args.environment,
            explicit_config=args.config,
            explicit_server=args.server,
            explicit_token=args.token,
        )
    except ConfigError as error:
        parser.error(_text(error))
    args.server = runtime["server"]
    args.environment = runtime["environment"]
    args.production = runtime["production"]
    make_request.token = runtime["token"]
    try:
        args.func(args)
        return 0
    except ApiError as exc:
        if args.json and exc.data:
            _print(_json_dump(exc.data))
        else:
            message = exc.args[0] if exc.args else "请求失败"
            _print("错误: " + _text(message), stream=sys.stderr)
        return 1
    except KeyboardInterrupt:
        _print("已取消", stream=sys.stderr)
        return 130
    except Exception as exc:
        message = exc.args[0] if exc.args else "请求失败"
        if args.json:
            _print(_json_dump(normalize_error_payload({"error": _text(message)})))
        else:
            _print("错误: " + _text(message), stream=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
