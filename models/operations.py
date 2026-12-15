"""运营菜单配置，与工具正式版本发布独立。"""

from datetime import datetime

from sqlmodel import Field, SQLModel


class OperationsMenu(SQLModel, table=True):
    __tablename__ = "operations_menus"

    tool_id: int = Field(primary_key=True)
    menu_name: str = Field(default="", max_length=200)
    menu_group: str = Field(default="", max_length=100)
    sort_order: int = Field(default=0)
    enabled: bool = Field(default=True)
    updated_by: int = Field()
    updated_at: datetime = Field(default_factory=datetime.now)


class OperationsMenuUpdate(SQLModel):
    menu_name: str = Field(default="", max_length=200)
    group_id: int | None = Field(default=None, gt=0)
    sort_order: int = Field(default=0, ge=-100000, le=100000)
    enabled: bool = True


class OperationsGroup(SQLModel, table=True):
    __tablename__ = "operations_groups"

    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(max_length=100, unique=True)
    sort_order: int = Field(default=0)
    enabled: bool = Field(default=True)
    updated_by: int
    updated_at: datetime = Field(default_factory=datetime.now)


class OperationsMenuGroup(SQLModel, table=True):
    """独立归属表，不需要 ALTER 已有运营菜单表。"""

    __tablename__ = "operations_menu_groups"

    tool_id: int = Field(primary_key=True)
    group_id: int | None = Field(default=None, index=True)


class OperationsGroupUpdate(SQLModel):
    name: str = Field(min_length=1, max_length=100)
    sort_order: int = Field(default=0, ge=-100000, le=100000)
    enabled: bool = True
