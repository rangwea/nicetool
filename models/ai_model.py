"""Singleton administrator-owned model configuration; never a tool variable."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, SecretStr
from sqlalchemy import Column, Text
from sqlmodel import Field, SQLModel


class AiModelConfig(SQLModel, table=True):
    __tablename__ = "ai_model_config"
    id: int = Field(default=1, primary_key=True)
    provider: str = Field(default="openai-compatible", max_length=40)
    base_url: str = Field(default="", max_length=1000)
    model: str = Field(default="", max_length=200)
    encrypted_key: str = Field(
        default="", sa_column=Column(Text, nullable=False), repr=False
    )
    enabled: bool = False
    updated_at: datetime = Field(default_factory=datetime.now)


class AiModelUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    provider: str = "openai-compatible"
    base_url: str
    model: str
    api_key: SecretStr | None = None
    enabled: bool = True


class AiModelProbe(AiModelUpdate):
    """Transient connection fields; fetching a catalog needs no model yet."""

    model: str = ""
