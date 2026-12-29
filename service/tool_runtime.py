"""Web tool contract. Validation never imports user code."""
import ast
import json
import re


class ToolEntryPointError(ValueError):
    pass


def unpack(content: str) -> dict[str, str]:
    if len(content.encode()) > 500000:
        raise ToolEntryPointError("工具包超过 500000 字节")
    try:
        files = json.loads(content)
    except ValueError as exc:
        raise ToolEntryPointError("请提交 index.html 和 server.py 的 JSON 包") from exc
    if (not isinstance(files, dict) or set(files) != {"index.html", "server.py"}
            or not all(isinstance(v, str) and v.strip() for v in files.values())):
        raise ToolEntryPointError("工具包必须包含且仅包含非空 index.html 和 server.py")
    return files


def validate_tool_entrypoint(content: str) -> None:
    files = unpack(content)
    if not re.search(r"<html(?:\s|>)", files["index.html"], re.I):
        raise ToolEntryPointError("index.html 需要完整 HTML 文档")
    source = files["server.py"]
    tree = ast.parse(source, "server.py")
    compile(tree, "server.py", "exec")
    for node in tree.body:
        if isinstance(node, (ast.AnnAssign, ast.Assign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            if any(isinstance(t, ast.Name) and t.id == "app" for t in targets):
                if isinstance(node.value, ast.Call):
                    factory = node.value.func
                    if ((isinstance(factory, ast.Name) and factory.id == "FastAPI")
                            or (isinstance(factory, ast.Attribute) and factory.attr == "FastAPI")):
                        return
    raise ToolEntryPointError("server.py 必须定义顶层 app = FastAPI()")
