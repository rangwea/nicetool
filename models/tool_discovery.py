"""Version-bound tool descriptions and explicit search feedback."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, field_validator, model_validator
from pydantic import Field as PayloadField
from sqlalchemy import Column, Text
from sqlalchemy.dialects.mysql import LONGTEXT
from sqlmodel import Field, SQLModel


class VerifiedRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    requirement: str = PayloadField(min_length=1, max_length=300)
    conditions: str = PayloadField(default="", max_length=500)
    evidence: str = PayloadField(min_length=1, max_length=1000)


class CapabilityPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_sha256: str = PayloadField(pattern=r"^[a-f0-9]{64}$")
    summary: str = PayloadField(min_length=1, max_length=500)
    use_cases: list[str] = PayloadField(default_factory=list, max_length=20)
    inputs: list[str] = PayloadField(default_factory=list, max_length=20)
    outputs: list[str] = PayloadField(default_factory=list, max_length=20)
    limitations: list[str] = PayloadField(default_factory=list, max_length=20)
    example_requests: list[str] = PayloadField(default_factory=list, max_length=20)
    verified_requests: list[VerifiedRequest] = PayloadField(
        default_factory=list, max_length=50
    )
    expected_revision: str = PayloadField(
        default="missing", pattern=r"^(missing|[a-f0-9]{64})$"
    )

    @field_validator("summary")
    @classmethod
    def clean_summary(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("summary 不能为空")
        return value.strip()

    @field_validator(
        "use_cases", "inputs", "outputs", "limitations", "example_requests"
    )
    @classmethod
    def clean_items(cls, values: list[str]) -> list[str]:
        if any(not value.strip() or len(value) > 300 for value in values):
            raise ValueError("每项必须为 1–300 字符")
        return list(dict.fromkeys(value.strip() for value in values))


class ContributionPayload(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    source_sha256: str = PayloadField(pattern=r"^[a-f0-9]{64}$")
    kind: Literal["use_case", "limitation", "verified_request"]
    text: str = PayloadField(min_length=1, max_length=300)
    conditions: str = PayloadField(default="", max_length=500)
    evidence: str = PayloadField(min_length=1, max_length=1000)

    @model_validator(mode="after")
    def validate_conditions(self):
        if self.kind != "verified_request" and self.conditions:
            raise ValueError(
                "用途和限制的适用条件请直接写入 text；conditions 仅用于已验证需求"
            )
        return self


class ReviewPayload(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    decision: Literal["approve", "reject"]
    expected_revision: str = PayloadField(pattern=r"^(missing|[a-f0-9]{64})$")
    reason: str = PayloadField(min_length=1, max_length=1000)


class ToolCapability(SQLModel, table=True):
    __tablename__ = "tool_capabilities"

    id: int | None = Field(default=None, primary_key=True)
    tool_id: int = Field(unique=True, index=True)
    source_sha256: str = Field(max_length=64)
    description_json: str = Field(
        sa_column=Column(Text().with_variant(LONGTEXT(), "mysql"), nullable=False)
    )
    updated_by: str = Field(max_length=160)
    updated_at: datetime = Field(default_factory=datetime.now)


class ToolContribution(SQLModel, table=True):
    __tablename__ = "tool_discovery_contributions"
    id: int | None = Field(default=None, primary_key=True)
    tool_id: int = Field(index=True)
    source_sha256: str = Field(max_length=64)
    payload_json: str = Field(sa_column=Column(Text, nullable=False))
    status: str = Field(default="pending", max_length=20)
    created_by: str = Field(max_length=160)
    created_at: datetime = Field(default_factory=datetime.now)
    reviewed_by: str = Field(default="", max_length=160)
    reviewed_at: datetime | None = None
    review_reason: str = Field(default="", max_length=1000)


class ToolDiscoveryRevision(SQLModel, table=True):
    __tablename__ = "tool_discovery_revisions"
    id: int | None = Field(default=None, primary_key=True)
    tool_id: int = Field(index=True)
    action: str = Field(max_length=50)
    actor: str = Field(max_length=160)
    contribution_id: int | None = None
    before_json: str = Field(
        sa_column=Column(Text().with_variant(LONGTEXT(), "mysql"), nullable=False)
    )
    after_json: str = Field(
        sa_column=Column(Text().with_variant(LONGTEXT(), "mysql"), nullable=False)
    )
    reason: str = Field(max_length=1000)
    created_at: datetime = Field(default_factory=datetime.now)
