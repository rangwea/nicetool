"""
NiceTool 公共模块
按功能分为 admin、user、client 和 agent 四个包
"""

# 导入管理员功能
from .admin import admin_index

# 导入客户端功能（临时/固定工具预览）
from .client import fixed_preview_handler, preview_handler

# 导入首页
from .index import index

# 导入安装指南
from .install_guide import install_guide
from .documentation import documentation
from .operations import operations, operations_tool

# 导入用户功能
from .user import tools_handler, user_dashboard

__all__ = [
    # 管理员功能
    "admin_index",
    # 用户功能
    "user_dashboard",
    "tools_handler",
    # 客户端功能
    "fixed_preview_handler",
    "preview_handler",
    # 首页
    "index",
    # 安装指南
    "install_guide",
    "documentation",
    "operations",
    "operations_tool",
]
