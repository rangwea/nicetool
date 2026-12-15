"""Read-only tool discovery commands; no tool execution or archive writes."""

import argparse
from urllib.parse import quote, urlencode

from production_client import request, run


def main():
    parser = argparse.ArgumentParser(description="NiceTool 配置服务工具检索")
    commands = parser.add_subparsers(dest="command", required=True)
    search = commands.add_parser("search")
    search.add_argument("query")
    search.add_argument("--project")
    search.add_argument("--offset", type=int, default=0)
    search.add_argument("--limit", type=int, default=20)
    capability = commands.add_parser("capability")
    capability.add_argument("project")
    capability.add_argument("name")
    args = parser.parse_args()
    if args.command == "search":
        params = {"q": args.query, "offset": args.offset, "limit": args.limit}
        if args.project:
            params["project"] = args.project
        return request("/api/tool-discovery/search?" + urlencode(params))
    return request(
        "/api/tool-discovery/"
        + quote(args.project, safe="")
        + "/"
        + quote(args.name, safe="")
        + "/capability"
    )


if __name__ == "__main__":
    run(main)
