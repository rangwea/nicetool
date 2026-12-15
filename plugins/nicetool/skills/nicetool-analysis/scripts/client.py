"""Configured datasource discovery and bounded read-only queries."""

import argparse
import json
from pathlib import Path
from urllib.parse import quote

from production_client import request, run


def main():
    parser = argparse.ArgumentParser(description="NiceTool 配置服务只读数据分析")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("sources")
    resources = commands.add_parser("resources")
    resources.add_argument("source")
    schema = commands.add_parser("schema")
    schema.add_argument("source")
    schema.add_argument("resource")
    query = commands.add_parser("query")
    query.add_argument("source")
    query.add_argument("--file", required=True, help="结构化查询 JSON 文件")
    args = parser.parse_args()
    if args.command == "sources":
        return request("/api/data-readonly/sources")
    prefix = "/api/data-readonly/" + quote(args.source, safe="")
    if args.command == "resources":
        return request(prefix + "/resources")
    if args.command == "schema":
        return request(prefix + "/schema/" + quote(args.resource, safe=""))
    return request(prefix + "/query", json.loads(Path(args.file).read_text()))


if __name__ == "__main__":
    run(main)
