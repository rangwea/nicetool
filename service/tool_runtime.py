"""NiceTool 工具入口校验与加载。"""

import ast
import importlib.util
import inspect
from collections.abc import Callable
from functools import lru_cache
from typing import Any


class ToolEntryPointError(ValueError):
    """工具没有有效的顶层 ``main()`` 入口。"""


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


def _check_entrypoint(tree: ast.Module) -> bool:
    mains = [
        node
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name == "main"
    ]
    if not mains:
        raise ToolEntryPointError("工具必须定义顶层 main() 函数")
    guarded = {
        call
        for node in tree.body
        if isinstance(node, ast.If) and is_run_guard(node.test)
        for statement in node.body
        for call in ast.walk(statement)
        if isinstance(call, ast.Call)
    }
    for call in ast.walk(tree):
        if (
            isinstance(call, ast.Call)
            and call not in guarded
            and ast.unparse(call.func) in {"ui.run", "ui.run_with"}
        ):
            raise ToolEntryPointError("不得在本地启动保护之外启动 NiceGUI")
    if len(mains) != 1:
        raise ToolEntryPointError("工具只能定义一个顶层 main()")
    main = mains[0]
    if main.decorator_list:
        raise ToolEntryPointError("顶层 main 不得使用装饰器")
    args = main.args
    if (
        len(args.posonlyargs) + len(args.args) > len(args.defaults)
        or None in args.kw_defaults
    ):
        raise ToolEntryPointError("平台无参调用 main()，入口不得包含必填参数")
    pending = list(main.body)
    while pending:
        node = pending.pop()
        if isinstance(
            node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)
        ):
            continue
        if isinstance(node, (ast.Yield, ast.YieldFrom)):
            raise ToolEntryPointError("main 不得是生成器")
        pending.extend(ast.iter_child_nodes(node))
    return isinstance(main, ast.AsyncFunctionDef)


def validate_tool_entrypoint(content: str) -> bool:
    """校验工具源码并返回入口是否为异步函数。"""
    tree = ast.parse(content)
    compile(tree, "<tool>", "exec")
    return _check_entrypoint(tree)


@lru_cache(maxsize=64)
def compile_tool(content: str, filepath: str):
    # Exact source + traceback path. Never share modules or user objects.
    tree = ast.parse(content, filename=filepath)
    _check_entrypoint(tree)
    return compile(tree, filepath, "exec")


def load_tool_entrypoint(
    module_name: str, filepath: str
) -> tuple[Callable[..., Any], bool]:
    """从工具文件加载可调用的同步或异步 ``main()``。"""
    with open(filepath, encoding="utf-8") as source:
        content = source.read()
    return load_tool_source(module_name, content, filepath)


def load_tool_source(
    module_name: str, content: str, filepath: str
) -> tuple[Callable[..., Any], bool]:
    """执行指定源码快照；不读取可能过期的磁盘文件或字节码缓存。"""
    code = compile_tool(content, filepath)

    spec = importlib.util.spec_from_file_location(module_name, filepath)
    if spec is None or spec.loader is None:
        raise ToolEntryPointError("无法创建工具模块加载器")
    module = importlib.util.module_from_spec(spec)
    exec(code, module.__dict__)  # noqa: S102 - trusted internal tools

    main = getattr(module, "main", None)
    if not callable(main):
        raise ToolEntryPointError("工具的 main 必须是可调用函数")
    return main, inspect.iscoroutinefunction(main)
