"""Bounded data access using a closed query vocabulary and configured connections."""

import json
import re
from contextlib import contextmanager

from sqlalchemy import inspect, text

from models.data_query import DataQuery

IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
MAX_RESPONSE_BYTES = 2_000_000
TIMEOUT_MS = 5000


class QueryError(ValueError):
    pass


def identifier(value):
    if not isinstance(value, str) or not IDENTIFIER.fullmatch(value):
        raise QueryError("表、集合及字段名只能包含字母、数字和下划线，且不能以数字开头")
    return value


def manager():
    from core.datasource_manager import datasource_manager

    if datasource_manager is None:
        raise QueryError("数据源管理器不可用")
    return datasource_manager


def sources():
    # Config service exposes connection secrets; intentionally return an explicit projection.
    from service.datasource_service import list_datasources

    return [{"name": s.name, "type": s.type} for s in list_datasources(is_active=True)]


def wrapper(name):
    result = manager().get_datasource(name)
    if result is None or not result.config.is_active:
        raise QueryError("数据源不存在、未启用或连接不可用")
    if result.config.type not in {"mysql", "mongodb"}:
        raise QueryError("仅支持 MySQL 和 MongoDB")
    return result


@contextmanager
def readonly_connection(source):
    with source.get_client().connect() as connection:
        try:
            connection.execute(text("START TRANSACTION READ ONLY"))
            yield connection
        finally:
            connection.rollback()


def resources(name):
    source = wrapper(name)
    if source.config.type == "mysql":
        with readonly_connection(source) as connection:
            names = inspect(connection).get_table_names()
    else:
        names = source.get_database().list_collection_names(maxTimeMS=TIMEOUT_MS)
    return {"resources": sorted(n for n in names if IDENTIFIER.fullmatch(n))}


def ensure_resource(source, resource):
    identifier(resource)
    if source.config.type == "mysql":
        # Only the configured database is accessible; no schema-qualified names or views.
        with readonly_connection(source) as connection:
            if resource not in inspect(connection).get_table_names():
                raise QueryError("表不存在")
    elif resource not in source.get_database().list_collection_names(
        maxTimeMS=TIMEOUT_MS
    ):
        raise QueryError("集合不存在")


def schema(name, resource):
    source = wrapper(name)
    ensure_resource(source, resource)
    if source.config.type == "mysql":
        with readonly_connection(source) as connection:
            columns = inspect(connection).get_columns(resource)
        return {
            "fields": [
                {"name": c["name"], "type": str(c["type"]), "nullable": c["nullable"]}
                for c in columns
            ]
        }
    # Mongo has no fixed schema; report sampled field names/types, never values.
    documents = (
        source.get_database()[resource].find({}).limit(20).max_time_ms(TIMEOUT_MS)
    )
    fields = {}
    for document in documents:
        for key, value in document.items():
            if IDENTIFIER.fullmatch(key):
                fields.setdefault(key, set()).add(type(value).__name__)
    return {
        "sampled": True,
        "sample_size_limit": 20,
        "fields": [{"name": k, "types": sorted(v)} for k, v in sorted(fields.items())],
    }


def validate_query(query):
    identifier(query.resource)
    for field in query.fields:
        identifier(field)
    if query.order_by:
        identifier(query.order_by)
    for condition in query.filters:
        identifier(condition.field)
        if condition.op == "in":
            if (
                not isinstance(condition.value, list)
                or not 1 <= len(condition.value) <= 100
            ):
                raise QueryError("in 必须提供 1 至 100 个标量值")
        elif isinstance(condition.value, list):
            raise QueryError("仅 in 运算支持列表")
        if condition.value is None and condition.op not in {"eq", "ne"}:
            raise QueryError("null 仅支持 eq/ne")
        if len(json.dumps(condition.value, ensure_ascii=False)) > 10000:
            raise QueryError("筛选值过长")


def mysql_query(source, query):
    with readonly_connection(source) as connection:
        columns = {c["name"] for c in inspect(connection).get_columns(query.resource)}
        requested = set(query.fields) | {f.field for f in query.filters}
        if query.order_by:
            requested.add(query.order_by)
        if not requested <= columns:
            raise QueryError("查询包含不存在的字段")
        projection = (
            "COUNT(*) AS count"
            if query.operation == "count"
            else ", ".join(f"`{f}`" for f in query.fields) or "*"
        )
        sql = f"SELECT /*+ MAX_EXECUTION_TIME({TIMEOUT_MS}) */ {projection} FROM `{query.resource}`"
        params = {}
        clauses = []
        operators = {
            "eq": "=",
            "ne": "!=",
            "gt": ">",
            "gte": ">=",
            "lt": "<",
            "lte": "<=",
        }
        for index, condition in enumerate(query.filters):
            field = f"`{condition.field}`"
            key = f"p{index}"
            if condition.value is None:
                clauses.append(
                    f"{field} IS {'NOT ' if condition.op == 'ne' else ''}NULL"
                )
            elif condition.op == "in":
                keys = [f"{key}_{i}" for i in range(len(condition.value))]
                params.update(zip(keys, condition.value))
                clauses.append(f"{field} IN ({', '.join(':' + k for k in keys)})")
            else:
                clauses.append(f"{field} {operators[condition.op]} :{key}")
                params[key] = condition.value
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        if query.operation == "select":
            if query.order_by:
                sql += f" ORDER BY `{query.order_by}` {'DESC' if query.descending else 'ASC'}"
            sql += " LIMIT :row_limit OFFSET :row_offset"
            params.update(row_limit=query.limit, row_offset=query.offset)
        result = connection.execute(text(sql), params).mappings()
        return bounded_rows(result)


def bounded_rows(rows):
    output = []
    size = 0
    for row in rows:
        item = dict(row)
        size += len(json.dumps(item, default=str, ensure_ascii=False).encode())
        if size > MAX_RESPONSE_BYTES:
            raise QueryError("结果超过 2MB，请缩小字段或查询范围")
        output.append(item)
    return output


def mongo_query(source, query):
    collection = source.get_database()[query.resource]
    conditions = []
    for condition in query.filters:
        # Every value is scalar or a list of scalars: Mongo expressions cannot be injected.
        conditions.append({condition.field: {"$" + condition.op: condition.value}})
    predicate = {"$and": conditions} if conditions else {}
    if query.operation == "count":
        return [{"count": collection.count_documents(predicate, maxTimeMS=TIMEOUT_MS)}]
    projection = {f: 1 for f in query.fields} if query.fields else None
    cursor = (
        collection.find(predicate, projection)
        .skip(query.offset)
        .limit(query.limit)
        .max_time_ms(TIMEOUT_MS)
    )
    if query.order_by:
        cursor = cursor.sort(query.order_by, -1 if query.descending else 1)
    return bounded_rows(cursor)


def query(name, body: DataQuery):
    validate_query(body)
    source = wrapper(name)
    ensure_resource(source, body.resource)
    rows = (
        mysql_query(source, body)
        if source.config.type == "mysql"
        else mongo_query(source, body)
    )
    # BSON/Decimal/datetime must be serializable without leaking driver internals.
    rows = json.loads(json.dumps(rows, default=str, ensure_ascii=False))
    return {
        "source": name,
        "resource": body.resource,
        "operation": body.operation,
        "rows": rows,
        "returned": len(rows),
        "limit": body.limit,
        "offset": body.offset,
        "possibly_more": body.operation == "select" and len(rows) == body.limit,
    }
