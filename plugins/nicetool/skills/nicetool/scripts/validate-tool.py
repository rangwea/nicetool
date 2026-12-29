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


if __name__ == "__main__":
    import sys
    from pathlib import Path
    try:
        path = Path(sys.argv[1])
        data = json.dumps({k: (path/k).read_text(encoding="utf-8")
                           for k in ("index.html", "server.py")}, ensure_ascii=False) if path.is_dir() else (sys.stdin.buffer.read().decode("utf-8") if sys.argv[1] == "-" else path.read_text(encoding="utf-8"))
        validate_tool_entrypoint(data)
    except (IndexError, OSError, ValueError, SyntaxError) as exc:
        sys.exit(str(exc))
    print("OK: index.html + server.py")
