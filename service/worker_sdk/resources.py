"""Adapters for the shared enum and variable helpers inside a worker."""

from types import SimpleNamespace

resources = {}


class Enum(SimpleNamespace):
    def model_dump(self):
        from copy import deepcopy

        return deepcopy(vars(self))


class enum_service:
    @staticmethod
    def get_enum_definition_by_name(name):
        record = resources.get("enums", {}).get(name)
        return Enum(**record) if record else None


class variable_service:
    @staticmethod
    def get_variable_value(key):
        return resources.get("variables", {}).get(key)
