# NiceTool for dsh Web

在 dsh 自带 Web UI 中增加 NiceTool 检索卡片、能力档案卡片、打开工具链接和临时预览结果卡片。插件通过现有 NiceTool API 联动，使用双文件 Web 工具运行时，不增加数据库表。

首版固定适配 **dsh 0.2.2-rc.5**。不是完整管理后台；没有自动业务执行、源码编辑器、iframe 预览或发布按钮。编写工具由对话模型调用专用文件工具完成；预览前强制运行本地静态校验，随后由 NiceTool 服务端创建临时预览。

## 构建与安装

需要 Node.js >=22、npm，以及已有的 dsh 0.2.2-rc.5。安装 dsh 插件时需要 pnpm。以下命令均在本目录执行：

```bash
npm ci --ignore-scripts
npm run check
npm test
npm run build
npm pack --pack-destination /tmp
```

选择一个**新的、单用户专用** dsh home，不要覆盖现有 home：

```bash
export DSH_HOME=/absolute/path/to/nicetool-dsh-home
dsh plugin --profile web add /tmp/nicetool-dsh-plugin-0.1.0.tgz
```

安装包会追加一层 bundle：Host 加载 UI 插件；新增 `nicetool` Agent preset，只有选择该 preset 的会话才获得 NiceTool 工具。安装后重启已运行的 dsh，再创建会话并选择 `nicetool` preset。

开发时可以用 `link:/absolute/path/to/plugins/dsh-nicetool`，但正式安装优先使用构建后的 tgz，让依赖由 dsh profile 解析。升级时重新构建、打包、安装并重启。不要将其他 dsh 版本的插件依赖与此版本混装。

## 凭据与启动

将当前使用者自己的 NiceTool Token 作为 Host 进程环境变量注入，不能放进插件源码、浏览器配置、提示词、URL 或版本库：

- `NICETOOL_SEARCH_URL`：正式服根地址（包含挂载前缀），默认 `https://nicetool.example.com/portal`。
- `NICETOOL_SEARCH_TOKEN`：当前用户正式服 Token，必需。

运行环境需以安全方式提供 Token。插件**不会自动读取** NiceTool CLI 的 `credentials.env`，也不改变现有 CLI 环境配置。

```bash
dsh web --no-open
```

打开 dsh 输出的本机登录地址，配置模型，选择工作区和 `nicetool` preset。启动令牌不可公开。插件自带 NiceTool Skill、模板和校验器，模型可用 `nicetool_reference` 读取。现有 `skill` 工具仍可使用用户安装的 Skill，但完整编写流程不依赖 shell。

dsh 的模型 API 凭据与 NiceTool Token 是两个独立配置。本插件不选择模型、不调用额外检索模型、不引入向量库。

### 隔离工作区与模板

配置 `NICETOOL_WORKSPACE` 为已经存在的专用草稿目录（绝对路径），即可启用文件读写和静态校验。只允许 `tools/<project>/<name>/ 下的 index.html 和 server.py`，不能访问任意宿主机文件；已有文件更新必须携带读取到的 SHA256。模板、规范及校验器随构建包提供，无需 shell。可用 `NICETOOL_SKILL_ROOT` 覆盖为可信 Skill 目录。`NICETOOL_PYTHON` 指向 Python 3.13+ 解释器，默认使用 `python3`；解释器缺失或运行失败不会视为校验通过。

```bash
mkdir -p /absolute/path/to/nicetool-drafts
export NICETOOL_WORKSPACE=/absolute/path/to/nicetool-drafts
export NICETOOL_PYTHON=/absolute/path/to/python3.13
```

工作区是实例级的专用草稿目录，与 dsh 页面当前选中的工作目录独立。工具路径始终相对 `NICETOOL_WORKSPACE`，不是任意当前目录。

### 可选测试服预览

每轮修改的最后一次写入自动校验完整快照，启用测试预览后自动上传。中间写入传 `more_changes=true`，仅本地校验传 `local_only=true`。上传失败可用 `nicetool_preview` 重试。

预览会运行生成的 Python 代码，必须使用隔离的测试实例，不能挂载生产凭据。默认不注册预览工具；启用需同时配置：

- `NICETOOL_ENABLE_PREVIEW=1`
- `NICETOOL_PREVIEW_URL=https://preview.example.com/portal`
- `NICETOOL_PREVIEW_TOKEN`：当前用户测试服 Token，需要 `tool:preview` 权限。

检索和公共能力档案始终使用正式服连接。首版拒绝把预览地址配置成与正式服同源的地址。地址来自运维配置，模型无法通过参数改变主机、Token、路径或请求方法。

## 使用

在 `nicetool` preset 的对话中输入：

> 根据快付单号查询对应的履约单号。

模型先调用 `nicetool_search`，结果在对话里显示工具卡片；再调用 `nicetool_capability` 查看输入、输出和限制。点工具名称或“打开工具”在新标签页打开正式工具，登录及业务权限仍由 NiceTool 检查。

> 按月份导出合同 Excel。

应读取能力档案，并说明当前合同导出不支持月份筛选，不能仅凭词面首位候选推荐。

已配置测试预览且已加载 Skill 时：

> 编写一个简单工具，显示“你好”，并在测试服创建预览。

预览结果显示“打开预览”和“查看预览日志”。不会自动加载 iframe，也不会自动执行页面按钮。预览成功仅代表临时版本已创建，不等于运行验证完成。模型可用 `nicetool_preview_log` 读取日志，读回文件后携带 SHA256 修改，重新校验并预览。

## 面向对话编辑的工作台

用户通过对话提出功能调整，不直接编辑代码。会话顶部显示当前工具名称，以及“正在修改、检查中、修改已保存、检查通过、可试用、等待修复”等真实状态。

点击“试用与调整”打开右侧工作台：

- **预览**：试用最新临时版本；旧版本在新修改后停止作为当前预览展示。提供刷新和新窗口打开。
- **工具说明**：展示用途及继续通过对话编辑的提示。
- **修改记录**：展示业务语言的修改摘要与检查/预览记录，日志和静态诊断默认折叠。

`nicetool_write_file` 支持可选 `title` 和 `change_summary`，用于中文工具名称和功能改动说明。前端不展示文件源码或哈希，不提供代码编辑器；写入、校验、预览等结果改用简明卡片。

状态由当前会话的持久化工具事件重建，切换会话不会混用工具；刷新页面不重放写入或创建预览。只有与最新源码版本一致的校验和预览才标为当前，旧请求延迟返回不会认证新修改。

本地 `localhost` 工作台跨站嵌入测试服时，企业登录可能限制 iframe。默认提供“在新窗口试用”，可手动尝试内嵌；不会修改浏览器 Cookie 或登录安全设置。部署到合适的同站环境后可使用侧栏内嵌预览。刷新按钮只刷新已有预览页面，不重新创建预览。

## API 与展示契约

| Agent 工具 | NiceTool API | 展示 |
|---|---|---|
| `nicetool_search` | `GET /api/tool-discovery/search` | 候选卡片、总数和下一页 offset |
| `nicetool_capability` | `GET /api/tool-discovery/{project}/{name}/capability` | 用途、输入、输出、限制、档案有效状态 |
| `nicetool_reference` | 本地只读 Skill/模板 | 规范内容 |
| `nicetool_read_file` / `nicetool_write_file` | 专用工作区 | 草稿内容/修订哈希 |
| `nicetool_validate` | 受控 Python 静态校验器 | 通过/失败及诊断 |
| `nicetool_preview`（默认关闭） | 重新校验文件，再 `POST /api/tools/preview` | 预览和日志链接，尚未验证提示 |
| `nicetool_preview_log` | `GET /api/tools/preview/log/{key}` | 最近 100 行日志 |

前端通过官方 `tool.call.toolview` keyed Slot 注册，读取会话中持久化的工具结果。刷新/重放不再次调用 API、不重新创建预览。服务端只返回可信同源路径的链接，浏览器拒绝非 HTTPS 和含账号密码的链接，React 转义文本。请求不跟随重定向，传递取消信号，设置 30 秒超时；出错不向会话复制原始响应体或底层连接错误。

HTTP 401/403：核对 Token 和项目权限。503：检查 NiceTool 服务及数据库。只读请求可在故障排除后重试；预览 POST 出错时不要自动重试，先核对结果。预览返回的链接可能失效，需要重新创建；历史链接不代表当前权限或版本仍然有效。

## 部署边界

托管模式根据 NiceTool 登录用户 ID 为每个用户启动独立 dsh 进程，隔离会话、工作区、草稿和内部认证。平台检索和测试预览 API 凭据仍由部署者配置，应使用相应环境的最小权限账号。

dsh 应作为单独进程/容器部署，接入平台入口时使用反向代理，按官方文档处理路径前缀、Cookie、Host 和 WebSocket。不要把 NiceTool 主服务源码、`.env` 或 Docker socket 暴露给 Agent。当前版本是开发者预览，升级时重新做插件加载、卡片重放和权限测试。

## 验证

```bash
npm run check
npm test
npm run build
# 仅在明确提供当前用户正式服环境变量后，执行只读真实联调：
npm run smoke
```

自动测试还覆盖工作台会话隔离、历史重放、旧预览失效、延迟校验防串版、无代码编辑入口与本地登录降级。自动测试覆盖调用参数校验、分页、能力限制、无结果/失败展示、取消、错误脱敏、链接校验、预览默认关闭、工具注册、结果卡片及历史重放，以及路径穿越/符号链接拒绝、草稿修订冲突、模板读取、静态校验不执行源码、校验失败禁止上传和上传快照一致性。`smoke` 只查询“快付单→履约单号”并读取档案，不调用模型、创建预览或执行业务工具。

验证记录见仓库 `docs/dsh-nicetool-plugin.md`。

### 查找与创建模式

输入框上方可切换“查找工具 / 创建工具”。`nicetool` 预设为检索模式，只挂载正式服搜索和能力档案读取；`nicetool-create` 保留工具编写、校验和测试服预览能力。将 dsh 的默认 Agent 预设设置为 `nicetool`，新会话即可默认检索。

dsh 已开始的会话不能重组预设，因此切换会进入对应模式的新会话，原会话保留，未发送需求追加到目标草稿。“根据这个需求创建工具”同样只填入草稿，不自动发送或创建。部署升级后应新建会话，旧会话可能保留原预设的能力配置。

### 接入现有 NiceTool 工具中心

NiceTool 服务配置：

```dotenv
AI_WORKBENCH_URL=http://localhost:3088
PUBLIC_URL=http://localhost:8000
```

部署时两个地址使用实际 HTTPS 地址。`PUBLIC_URL` 是站点根地址，不含 `/portal` 等挂载前缀；前缀由现有 `PROJECT_PATH` 自动补齐。未配置 `AI_WORKBENCH_URL` 时隐藏入口。

工具中心的“AI 找工具”“创建工具”将搜索词带入对应预设的未发送草稿。工作台使用片段协议 `#nicetool?mode=...&prompt=...&center=...`，等待目录加载后消费片段，刷新不会重复带入；目标已有草稿时追加，避免覆盖。返回链接在当前浏览器标签页中保存，检索模式自动收起右侧面板。需求不会自动发送，链接不携带平台令牌。

托管模式已复用 NiceTool 登录；正式工具导入编辑、草稿版本回流或发布仍未接入。独立部署 dsh 时仍由部署方负责其访问认证。

### 由 NiceTool 托管（单容器、单外部端口）

```dotenv
DSH_ENABLED=true
PUBLIC_URL=http://localhost:8000
DSH_COMMAND=dsh
DSH_HOME=/var/lib/nicetool/dsh
DSH_PORT=3088
```

此时无需 `AI_WORKBENCH_URL`，平台自动使用 `/ai/`，有 `PROJECT_PATH=/portal` 时使用 `/portal/ai/`。`PUBLIC_URL` 不含路径前缀，生产使用 HTTPS。仅开放 NiceTool 的 8000；dsh 固定监听 `127.0.0.1`，3088 不对外映射。

`python main.py` 在 FastAPI 生命周期中启动 dsh，等待就绪，退出时回收进程组；异常退出最多重启三次，超限后 AI 路由返回不可用，原有工具页面继续服务。Uvicorn 长连接优雅退出最多等待 10 秒，再执行清理。不要用多个 Uvicorn worker 同时启动同一个托管端口；横向扩容使用独立容器及独立持久化目录。

Dockerfile 已包含 Node 24、固定版本 dsh CLI、构建后的插件和初始化 profile。首次运行将镜像内的 profile 模板复制到持久化 `DSH_HOME`，不会覆盖已有配置。升级已有卷时仍需按插件更新步骤更新 profile。模型提供方配置和 `NICETOOL_SEARCH_TOKEN`、测试服预览凭证由运行环境/profile 注入，不在镜像中配置。

```bash
docker build -t nicetool-dsh .
docker run --name nicetool --init -p 8000:8000 \
  --env-file .env.runtime \
  -v nicetool-data:/var/lib/nicetool \
  nicetool-dsh
```

`.env.runtime` 除数据库等现有配置外，还需设置 `PUBLIC_URL`、`NICETOOL_SEARCH_TOKEN` 和模型配置；如启用测试预览，再提供 `NICETOOL_ENABLE_PREVIEW=1`、`NICETOOL_PREVIEW_URL`、`NICETOOL_PREVIEW_TOKEN`。未配置平台检索凭证时 NiceTool 插件不能提供检索能力。

工作台现在复用 NiceTool 登录：必须设置 `AUTH_ENABLED=true`。未登录访问页面会进入 NiceTool 登录流程，API 返回 401，WebSocket 握手拒绝；账号禁用、临时密码未修改或登录失效不能进入工作台。CLI/PAT 令牌不作为网页登录身份放行。

服务端在校验 NiceTool 身份后，自动完成内部 dsh 启动令牌交换，认证 Cookie 仅留在服务端内存；浏览器不会收到 dsh Cookie 或启动 token，也不再生成 `nicetool-login-url.txt`。不要再使用历史 token 登录链接。HTTP 流按检查间隔复核身份，WebSocket 在握手、每次上行及定期检查时复核身份；默认 `DSH_AUTH_CHECK_INTERVAL=15` 秒，可配置 0.1–60 秒。身份失效会中断连接，刷新页面可重新登录。此行为沿用 NiceTool 现有 JWT/企业网关校验语义，未新增全局 JWT 注销名单。

代理保留原有来源校验，屏蔽 NiceTool Bearer、网关凭证和浏览器 Cookie，只向 dsh 注入内部认证；上游 Set-Cookie 不会转发给浏览器。

托管模式已复用 NiceTool 登录并启用每用户独立 dsh 实例。手动运行独立 `dsh web` 不经过 NiceTool 的用户路由和隔离管理。


### 托管模式的用户隔离

- `DSH_HOME/users/<NiceTool用户ID>/data/`（Linux）分别保存 profiles、会话存储、workspace、home 和 tmp。首次仅复制 `DSH_TEMPLATE_HOME/profiles`，不复制旧共享会话或 storages。
- HTTP、WebSocket 均由服务端验证 NiceTool 登录并选择实例；客户端提供的用户 ID 不参与实例选择。已连接的实例检测到身份不匹配会拒绝访问。
- 用户默认工作区通过独立 `tenant.patch.yml` 配置，生成工具固定写入该用户的 `workspace`。
- 实例懒启动，默认最多 8 个（`DSH_MAX_INSTANCES`），无活动请求/连接 1800 秒后回收进程（`DSH_IDLE_TIMEOUT`）；会话和文件保留在磁盘。持续连接的页面占用一个实例名额。当前按单个 NiceTool worker 部署。
- Linux 使用每用户独立系统 UID/GID 和目录权限，不再要求 Landlock。主进程须以 root 运行，具备创建系统账号、chown、setuid/setgid 的权限；dsh 启动时降权、清空附加组和 capabilities，并设置 no_new_privs。macOS 继续使用系统 sandbox-exec。运行时及插件依赖由 root 持有，用户不可写。
- 子进程只接收运行所需的环境变量，不继承 NiceTool 数据库、JWT 和存储密钥。模型与 NiceTool 插件 API 凭据是服务部署级配置。
- 浏览器草稿和视图缓存按用户 ID 加前缀，HTML 禁止缓存，避免切换账号后混用上一个用户的草稿。
- 旧 `DSH_HOME` 下的共享数据保留，不自动归属或迁移给任何用户。无需增删数据库表。

这是会话、工作区与文件访问隔离；不替代后续针对不可信代码的网络、进程和资源沙箱设计。Linux 部署前执行双账号隔离冒烟测试。

### 独立工具检索对话页

托管模式新增 `/tool-search/`（有 `PROJECT_PATH` 时自动带前缀）。工具中心的
“AI 找工具”进入该页面，“创建工具”继续进入原 `/ai/` 工作台。

检索页仅保留新建对话、历史会话、需求输入、停止和检索结果卡片。它不显示插件、
自动化、更多、工作区选择、模式选择、权限选择或代码面板。默认工作区由 dsh
自动初始化；固定 `standard` 预设，其能力被独立的 `search.patch.yml` 收窄为
`nicetool_search` 和 `nicetool_capability`，只连接正式服。模型使用管理员配置的
默认模型，不要求用户在检索页配置模型。

检索入口复用 NiceTool 登录，HTTP/WebSocket 均经过相同校验。每用户检索实例的
profiles、sessions、storages 和 workspace 保存于
`DSH_HOME/search/users/<用户ID>/`，与原编辑工作台独立。实例按需启动和空闲回收；
`DSH_MAX_INSTANCES` 分别限制两个入口的实例池。

需部署本次服务端代码，并重新构建现有 dsh 接入包。通过镜像部署时 Dockerfile
会执行构建；已有独立安装的包需更新后重启。管理员通过模板 profile 配置模型和
`agent-default-model`，并以进程环境变量提供所引用的模型密钥；不会复制其他用户
的会话或凭据。正式服检索凭据继续使用 `NICETOOL_SEARCH_TOKEN`。检索实例固定正式服
地址、只读工作区权限，并且不继承测试预览令牌。

### 在右侧打开检索工具

独立检索页中，结果卡片或 AI 回复里的正式服工具链接会在右侧工具面板打开，
保留当前对话。面板提供刷新、关闭及新窗口打开；Ctrl/Command 点击仍沿用浏览器
原生行为。只有用户点击才加载工具页面，检索结果返回时不会自动执行工具。

面板直接加载正式工具 URL，不添加 Token、不代理为服务账号，也不替换成本地或
测试服工具。正式部署时检索页与工具页位于同一个 NiceTool 域名，浏览器复用已有
HttpOnly 登录 Cookie，项目权限校验保持不变。登录过期或无项目权限时仍会被拒绝。
本地 localhost 与正式服跨域，面板会说明这一限制；浏览器可能仍要求正式服 SSO
登录。不要通过放宽 Cookie、停用登录检查或传递管理员 Token 规避该限制。


## 独立服务地址配置（当前实现）

下载的 `nicetool-search` 和 `nicetool-analysis` 仅读取用户配置文件中的
`[nicetool_search]` / `[nicetool_analysis]`：每项包含 `url`、`token_env`。
初始化脚本默认以平台登记的正式环境填入这两项；客户端不读取 `environments.prod`，
也不在代码内固定域名。已有配置不自动覆盖，可手动补充两节。

Web 托管进程使用 `NICETOOL_SEARCH_URL`、`NICETOOL_SEARCH_TOKEN` 和
`NICETOOL_ANALYSIS_URL`、`NICETOOL_ANALYSIS_TOKEN`。地址留空时默认当前
`PUBLIC_URL + PROJECT_PATH`；凭据须由部署者提供对应环境的有效 Token，不回退
正式服或其他环境。每用户工作区内生成同样的独立配置节，仅写地址和凭据变量名，
Token 只注入进程环境。分析配置供分析 skill 使用，不表示新增分析对话页面。

各环境允许查询本环境的已发布工具、能力档案和只读数据；公共档案编辑仍只在正式服
开放。右侧面板仅打开配置的检索服务下的工具路由，不将工具重映射到其他环境。
HTTPS 为默认要求；仅本地回环地址允许 HTTP。配置示例见 docs/nicetool-connection-config.md。


Linux 系统账号按 `DSH_UID_BASE`（默认 200000）加平台用户 ID 派生；编写和检索进程使用不同账号。已有账号冲突时拒绝启动，持久化部署后不要随意修改 UID 基数。用户目录外层由 root 持有并设置 0710，内部 data 由对应账号持有；即使内部目录被改成全员可读，其他账号仍不能穿过外层目录。旧的每用户数据会移动至其 data 子目录；旧共享数据不分配给用户。无需修改数据库表。Docker 仍只有一个容器、一个对外端口，无需 privileged 模式。

可重复验收：构建镜像后执行 `docker run --rm -i --entrypoint python -e ENV_TYPE=dev <image> - < tests/integration_dsh_accounts.py`。脚本使用临时 SQLite 的两个真实本地登录账号，禁止 Landlock 系统调用，验证 HTTP/WS、会话和工作区 ID、跨用户文件读取、目录穿越、符号链接、权限放宽、capabilities/no_new_privs 及实例重启。脚本不查询业务数据库或调用外部模型。
