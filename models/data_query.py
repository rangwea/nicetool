"""Closed, read-only query vocabulary; no SQL or Mongo expressions from callers."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Scalar = str | int | float | bool | None


class DataFilter(BaseModel):
    model_config = ConfigDict(extra="forbid")
    field: str = Field(min_length=1, max_length=128)
    op: Literal["eq", "ne", "gt", "gte", "lt", "lte", "in"] = "eq"
    value: Scalar | list[Scalar]


class DataQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    resource: str = Field(min_length=1, max_length=128)
    fields: list[str] = Field(default_factory=list, max_length=50)
    filters: list[DataFilter] = Field(default_factory=list, max_length=20)
    order_by: str | None = None
    descending: bool = False
    operation: Literal["select", "count"] = "select"
    limit: int = Field(default=100, ge=1, le=500)
    offset: int = Field(default=0, ge=0, le=10000)
