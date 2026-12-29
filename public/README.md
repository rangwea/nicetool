# NiceTool Web 路由

主入口在 [main.py](../main.py)，统一挂载 FastAPI 路由及路径前缀。浏览器界面使用 [Vue 与 Element Plus](../frontend/index.html)。

| 路径 | 处理模块 | 用途 |
| --- | --- | --- |
| /user/index、/workspaces、/admin | web.py | 工具市场、工作台和管理 |
| /client/tool/{token}、/client/tool/{project}/{name} | web.py | 临时预览和自动刷新的固定预览 |
| /user/tools/{project}/{name} | web.py | 运行正式版本 |
| /workspaces/{wid}/run/{tid} | web.py | 在授权工作台运行 |
| /api/web/run/… | web.py | 校验权限和版本，向 Worker 转发工具 API 请求 |
| /api/tools | api/tool_api.py | CLI 预览、日志、发布和状态 |
| /api/market、/api/workspaces | api/workspace_api.py | 用户发布、菜单和权限 |
| /api/web/admin | api/web_admin.py | 资源、成员和历史版本管理 |
| /api/downloads/nicetool-skill.zip | skill_download.py | 下载包含模板和校验器的 Skill |

[工具契约与隔离边界](../design.md)
