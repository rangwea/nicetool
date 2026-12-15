"""检查工具源码契约；不导入或执行被检查文件，仅依赖标准库。"""

import argparse
import ast
import re
import tokenize
from pathlib import Path


def is_run_guard(node: ast.AST) -> bool:
    """接受模板的双入口 guard 或常见的 __main__ 等值 guard。"""
    if not isinstance(node, ast.Compare) or len(node.ops) != 1:
        return False
    if not isinstance(node.left, ast.Name) or node.left.id != "__name__":
        return False
    target = node.comparators[0]
    if isinstance(node.ops[0], ast.Eq):
        return isinstance(target, ast.Constant) and target.value == "__main__"
    if isinstance(node.ops[0], ast.In) and isinstance(
        target, (ast.Set, ast.Tuple, ast.List)
    ):
        return all(isinstance(item, ast.Constant) for item in target.elts) and {
            item.value for item in target.elts
        } == {"__main__", "__mp_main__"}
    return False


def validate_source(source: str, *, project=None, name=None) -> list[str]:
    """返回静态契约错误；通过不代表工具能够运行。"""
    try:
        tree = ast.parse(source)
        compile(tree, "<tool>", "exec")  # 编译但绝不执行；补充 return/await 位置检查。
    except (SyntaxError, ValueError) as exc:
        return [f"Python 语法错误：{exc}"]

    errors = []
    metadata = {}
    for line in (ast.get_docstring(tree) or "").splitlines():
        key, separator, value = line.strip().partition(":")
        if separator:
            metadata[key.strip()] = value.strip()
    for key in (
        "project",
        "name",
        "description",
        "creator",
        "created_at",
        "updated_at",
        "tags",
    ):
        if not metadata.get(key):
            errors.append(f"metadata 缺少非空字段：{key}")
    if metadata.get("tags"):
        tags = [
            tag.strip() for tag in re.split(r"[,，]", metadata["tags"]) if tag.strip()
        ]
        if not 2 <= len(tags) <= 5:
            errors.append("metadata tags 必须包含 2–5 个逗号分隔的用途词")

    for key, expected in (("project", project), ("name", name)):
        if expected is not None and metadata.get(key) != expected:
            errors.append(f"metadata {key} 与目标不一致")

    mains = [
        node
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name == "main"
    ]
    if len(mains) != 1:
        errors.append("必须定义且仅定义一个顶层 main 函数")
    elif mains[0].decorator_list:
        errors.append("顶层 main 不得使用装饰器")
    if len(mains) == 1:
        entrypoint = mains[0]
        args = entrypoint.args
        if len(args.posonlyargs) + len(args.args) > len(args.defaults) or any(
            default is None for default in args.kw_defaults
        ):
            errors.append("平台无参调用 main()，入口不得包含必填参数")
        # 嵌套函数和类中的 yield 不会把 main 变成生成器。
        pending = list(entrypoint.body)
        while pending:
            node = pending.pop()
            if isinstance(
                node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)
            ):
                continue
            if isinstance(node, (ast.Yield, ast.YieldFrom)):
                errors.append("main 不得是生成器；平台不会迭代其返回值")
                break
            pending.extend(ast.iter_child_nodes(node))

    guards = [
        node
        for node in tree.body
        if isinstance(node, ast.If) and is_run_guard(node.test)
    ]
    guarded = {
        call for guard in guards for stmt in guard.body for call in ast.walk(stmt)
    }
    for call in ast.walk(tree):
        if isinstance(call, ast.Call) and ast.unparse(call.func) == "ui.open":
            errors.append(
                f"L{call.lineno} NiceGUI 4.1 不提供 ui.open，请使用 ui.navigate.to"
            )
        if (
            isinstance(call, ast.Call)
            and call not in guarded
            and ast.unparse(call.func) in {"ui.run", "ui.run_with"}
        ):
            errors.append(f"L{call.lineno} 不得在本地启动保护之外启动 NiceGUI")
    if not guards:
        errors.append("缺少本地 run guard（参照 quality-gate.md）")
    else:
        for guard in guards:
            calls = [
                stmt.value
                for stmt in guard.body
                if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Call)
            ]
            has_main = any(
                isinstance(call.func, ast.Name) and call.func.id == "main"
                for call in calls
            )
            has_run = any(
                isinstance(call.func, ast.Attribute)
                and isinstance(call.func.value, ast.Name)
                and call.func.value.id == "ui"
                and call.func.attr == "run"
                for call in calls
            )
            if has_main and has_run:
                break
        else:
            errors.append("本地 run guard 必须包含 main() 与 ui.run(...) 调用")
    return errors


def warnings_for(source: str) -> list[str]:
    """Heuristics only. Never run user code or turn ambiguous findings into errors."""
    try:
        tree = ast.parse(source)
    except (ValueError, SyntaxError):
        return []
    warnings = []

    def warn(node, message):
        warnings.append(f"L{node.lineno} {message}")

    for node in tree.body:
        if isinstance(node, (ast.Assign, ast.AnnAssign)) and isinstance(
            node.value, (ast.Dict, ast.List, ast.Set)
        ):
            warn(node, "模块级可变对象，确认没有跨用户共享业务状态")

    class Review(ast.NodeVisitor):
        asynchronous = False

        def visit_FunctionDef(self, node):
            previous = self.asynchronous
            self.asynchronous = isinstance(node, ast.AsyncFunctionDef)
            self.generic_visit(node)
            self.asynchronous = previous

        visit_AsyncFunctionDef = visit_FunctionDef

        def visit_Call(self, node):
            name = ast.unparse(node.func)
            keys = {kw.arg for kw in node.keywords}
            if isinstance(node.func, ast.Attribute) and node.func.attr in {
                "all",
                "fetchall",
            }:
                warn(node, "确认查询在数据源端限制行数")
            if name in {"styled_table", "ui.table"} and "on_page_request" not in keys:
                for kw in node.keywords:
                    if kw.arg == "pagination" and not (
                        isinstance(kw.value, ast.Constant) and kw.value.value is None
                    ):
                        warn(node, "确认数据有明确上限，业务列表优先 paged_table")
            http = re.fullmatch(
                r"(requests|httpx)\.(get|post|put|patch|request|delete)", name
            )
            if http and "timeout" not in keys:
                warn(node, "确认 HTTP 超时策略")
            if self.asynchronous and (
                http
                or name
                in {"time.sleep", "subprocess.run", "session.exec", "session.execute"}
            ):
                warn(node, "异步函数内疑似阻塞调用，检查 run.io_bound 或异步客户端")
            if (
                name.split(".")[-1] in {"execute", "executemany", "text"}
                and node.args
                and isinstance(node.args[0], (ast.JoinedStr, ast.BinOp))
            ):
                warn(node, "检查 SQL 拼接，使用参数绑定和字段白名单")
            if name in {"ui.page_title", "ui.colors", "ui.add_css", "ui.add_head_html"}:
                warn(node, "检查对同一工作台其他标签的影响")
            if name == "ui.timer" and not any(
                k.arg == "once"
                and isinstance(k.value, ast.Constant)
                and k.value.value is True
                for k in node.keywords
            ):
                warn(node, "检查定时器重复注册和标签关闭清理")
            self.generic_visit(node)

    Review().visit(tree)
    return warnings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--project")
    parser.add_argument("--name")
    args = parser.parse_args()
    try:
        with tokenize.open(args.file) as stream:
            source = stream.read()
            errors = validate_source(source, project=args.project, name=args.name)
    except (OSError, UnicodeError, SyntaxError) as exc:
        parser.exit(2, f"无法读取工具源码：{exc}\n")
    if not errors:
        for warning in warnings_for(source):
            print(f"WARNING: {warning}")
    for error in errors:
        print(f"ERROR: {error}")
    if errors:
        return 1
    print("静态检查通过；未执行源码，未验证页面或业务行为。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
