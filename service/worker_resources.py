"""Resolve only the business resources explicitly granted to a trusted tool."""

import json

from core.settings import settings


def resolve(scope: str) -> bytes:
    grant = settings.worker_resources.get(scope)
    if not grant:
        return b"{}"
    from service import datasource_service, enum_service, variable_service

    values = {}
    for key in grant.variables:
        value = variable_service.get_variable_value(key)
        if value is not None:
            values[key] = value
    enums = {}
    for name in grant.enums:
        record = enum_service.get_enum_definition_by_name(name)
        if record and record.name == name:
            enums[name] = record.model_dump(mode="json")
    sources = {}
    for name in grant.datasources:
        record = datasource_service.get_datasource_by_name(name)
        if record and record.name == name and record.is_active:
            sources[name] = record.model_dump(mode="json")
    return json.dumps(
        dict(variables=values, enums=enums, datasources=sources), sort_keys=True
    ).encode()
