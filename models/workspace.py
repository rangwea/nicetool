"""工作台及市场配置；独立表避免修改已有工具表。"""

from pydantic import BaseModel
from pydantic import Field as ApiField
from sqlmodel import Field, SQLModel


class Workspace(SQLModel, table=True):
    __tablename__ = "workspaces"
    id: int | None = Field(default=None, primary_key=True)
    legacy_key: str | None = Field(default=None, max_length=40, unique=True)
    name: str = Field(max_length=100)
    description: str = Field(default="", max_length=1000)
    icon: str = Field(default="dashboard", max_length=50)
    enabled: bool = True
    public: bool = True
    sort_order: int = 0


class WorkspaceMember(SQLModel, table=True):
    __tablename__ = "workspace_members"
    workspace_id: int = Field(primary_key=True)
    user_id: int = Field(primary_key=True)


class WorkspaceGroup(SQLModel, table=True):
    __tablename__ = "workspace_groups"
    id: int | None = Field(default=None, primary_key=True)
    workspace_id: int = Field(index=True)
    name: str = Field(max_length=100)
    sort_order: int = 0
    enabled: bool = True


class WorkspaceItem(SQLModel, table=True):
    __tablename__ = "workspace_items"
    workspace_id: int = Field(primary_key=True)
    tool_id: int = Field(primary_key=True)
    group_id: int = Field(index=True)
    name: str = Field(default="", max_length=200)
    sort_order: int = 0
    enabled: bool = True


class MarketTool(SQLModel, table=True):
    """历史表名保留兼容，现行业务仅使用真实所有者记录。"""

    __tablename__ = "market_tools"
    tool_id: int = Field(primary_key=True, sa_column_kwargs={"autoincrement": False})
    owner_id: int | None = Field(default=None, index=True)
    # Legacy non-null columns retained for existing databases; never gate discovery.
    listed: bool = True
    blocked: bool = False


class WorkspaceUpdate(SQLModel):
    name: str = Field(min_length=1, max_length=100)
    description: str = Field(default="", max_length=1000)
    icon: str = Field(default="dashboard", max_length=50)
    enabled: bool = True
    public: bool = True
    sort_order: int = 0
    user_ids: list[int] = Field(default_factory=list)


class WorkspaceGroupUpdate(SQLModel):
    name: str = Field(min_length=1, max_length=100)
    sort_order: int = 0
    enabled: bool = True


class WorkspaceItemUpdate(SQLModel):
    tool_id: int = Field(gt=0)
    group_id: int = Field(gt=0)
    name: str = Field(default="", max_length=200)
    sort_order: int = 0
    enabled: bool = True


class MarketPublish(BaseModel):
    expected_version: str | None = ApiField(default=None, max_length=50)
    name: str = ApiField(pattern=r"^[a-z][a-z0-9_]{0,79}$")
    content: str = ApiField(min_length=1, max_length=500000)
