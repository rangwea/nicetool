<p align="center"><img src="docs/assets/logo.svg" alt="NiceTool logo" width="72" height="72"></p>

# NiceTool Open

[English](README.md) | 简体中文

[![AI Harness](https://img.shields.io/badge/AI-Harness-6346D9)](plugins/nicetool/skills/nicetool/SKILL.md)
[![Python](https://img.shields.io/badge/Python-3.13%2B-3776AB?logo=python&logoColor=white)](pyproject.toml)
[![NiceGUI](https://img.shields.io/badge/UI-NiceGUI-5898D4)](https://nicegui.io/)
[![FastAPI](https://img.shields.io/badge/API-FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

**NiceTool 是一站式 AI 工具平台。用自然语言描述需求，在浏览器里验证结果，再把工具发布给团队。**

## 为什么要做 NiceTool？

AI 已经能根据几句话写出一个订单查询工具。可当客服同事问“我在哪儿能试？”，开发者往往还得搭测试环境、接入数据源、配置权限。等筛选结果核对完，又要为这个小工具单独部署服务、分发访问地址。

**AI 让编码越来越快，搭建测试环境和部署上线逐渐成为内部工具交付的瓶颈。**

NiceTool 让团队先部署好共享的运行环境，配置好数据源和项目权限，后续工具就能复用这些配置。以订单查询为例，AI Harness 把开发、测试和发布串在一起。

- **发一个链接就能试。** 代码通过静态校验后，AI 生成预览链接，客服同事直接在浏览器里筛选订单、核对明细，无需安装 Python。
- **用同一条链接复测。** 如果筛选结果有误，AI 可以查看预览日志、修改代码并更新原预览。测试人员刷新页面就能重试。
- **验证通过后再发布。** 确认目标项目并授权发布后，成员就能从工具市场打开正式版本。团队无需为每个工具单独部署服务，后续也可以查看历史版本并回滚。

[AI Harness](#ai-harness-如何工作) · [AI 对话](#在工具里进行-ai-对话) · [模型配置](#配置共享-ai-模型) · [AI 工作台](#用-ai-工作台查找和创建工具) · [部署](#部署自己的平台)

## 看看 NiceTool 如何工作

![NiceTool 首页](docs/assets/zh-CN/home.png)

### 预览与验证

[订单查询示例](examples/demo/order_lookup.py)用 SQLite 生成 47 条模拟订单。按「异常」筛选，应匹配 24 条记录。点击「详情」查看单笔订单。

![订单工具的筛选结果](docs/assets/zh-CN/orders.png)

### 在工具市场发现工具

按关键词、项目或标签筛选，切换卡片或表格视图。进入「我的工具」即可更新已发布的工具。配置 AI 工作台后，市场还会显示「AI 找工具」和「AI 创建工具」。

![工具市场中的销售分析助手和订单查询](docs/assets/zh-CN/market.png)

### 从团队工作台打开工具

管理员按团队配置工作台可见范围，把常用工具分组放进左侧菜单。分别打开订单查询和销售分析助手，切换标签时会保留筛选条件和页码，关闭标签后释放页面状态。工具运行权限仍由项目授权控制。

![销售运营工作台中的订单查询](docs/assets/zh-CN/workspace.png)

## 从需求到可用工具

1. **描述需求**　告诉 AI 需要查询哪些数据、完成什么操作、如何展示结果。
2. **生成工具**　AI 结合项目上下文、已配置的数据源和开发规范创建工具。
3. **预览调整**　打开预览页面验证效果，继续用自然语言提出修改。AI 可读取日志排查问题。
4. **发布共享**　确认结果后发布到工具中心，为需要的成员分配项目访问权限。
5. **持续改进**　根据反馈迭代工具，通过版本和日志管理后续维护。

## AI Harness 如何工作

```mermaid
flowchart LR
    A[描述需求] --> B[检索工具与上下文] --> C[生成或修改代码]
    C --> D[静态校验] --> E[预览与验证]
    E -->|日志与反馈| C
    E -->|授权发布| F[工具市场]
```

[NiceTool Skill](plugins/nicetool/skills/nicetool/SKILL.md) 为 AI 提供模板、校验规则和[发布流程](plugins/nicetool/skills/nicetool/references/lifecycle.md)。静态校验失败时，AI 根据错误修改草稿并重新检查。通过后，打开预览实际操作，根据日志排查问题。正式发布需要单独授权。

工具本身也可以接入 AI。[对话模块](core/capabilities/ai.py)用 Pydantic AI Harness 压缩长对话上下文，并通过 Pydantic AI 限制每轮模型请求和工具调用次数。

### 在工具里进行 AI 对话

打开[销售分析助手](examples/demo/ai_chat.py)，选择 12 月，问“本月销售总额是多少？”再切到 11 月，追问“刚才的 12 月比这个月多卖了多少？”你可以用页面上的三家门店数据核对答案。12 月合计 32 万元，11 月合计 28 万元，相差 4 万元。

![销售分析助手中的月份切换、门店销售额和推荐问题](docs/assets/zh-CN/chat.png)

示例通过 `context_provider` 在每轮对话时将当前月份和门店销售额传给 `ai.chat_panel`。用户可以连续追问、查看流式回复、停止生成或清空对话。接入业务数据时，只向模型提供用户有权分享给该供应商的内容。

### 配置共享 AI 模型

1. 进入[管理后台](http://127.0.0.1:8000/admin) → **AI 模型**，选择 DeepSeek 或 OpenAI 兼容接口，填写 API 基础地址和 Key。
2. 点击「获取可用模型」，或手动输入模型 ID 后按回车。点击「测试当前配置（不保存）」验证连接。获取列表和测试都不会保存改动。
3. 打开「启用共享模型」并保存，新请求随即使用新配置。供应商 Key 由服务端加密保存，密钥依赖 `STORAGE_SECRET`。

![共享 AI 模型的供应商、接口地址、模型 ID 与连接测试](docs/assets/zh-CN/model.png)

### 用 AI 工作台查找和创建工具

在工具市场选择「AI 找工具」或「AI 创建工具」，[AI 工作台](plugins/dsh-nicetool/README.md)会将搜索词带入草稿，确认后再发送。查找时可以查看工具卡片、输入参数和使用限制，创建时可以让 AI 编写草稿并按反馈修改。

![托管 AI 工作台的新会话](docs/assets/zh-CN/workbench.png)

Docker 镜像已包含 dsh，托管模式默认关闭。启用时，在下方应用容器启动命令的镜像名前加入 `-e DSH_ENABLED=true -e PUBLIC_URL=http://127.0.0.1:8000 -v nicetool-dsh:/var/lib/nicetool/dsh`，将地址替换为实际站点地址。托管的 [AI 工作台](http://127.0.0.1:8000/ai/) 复用平台登录和共享模型。检索和测试环境预览的配置见插件指南。临时预览不会自动发布工具。

## 可以用 NiceTool 做什么

| 场景 | 示例 |
| --- | --- |
| 数据查询 | 按订单号、状态和日期筛选记录，查看分页明细 |
| 业务操作 | 创建信息维护表单、批量处理和日常管理工具 |
| 统计分析 | 汇总业务指标，生成趋势图、分析面板和导出报表 |
| 团队协作 | 集中发布工具，按项目授权，让成员通过统一入口使用 |

## 平台能力

- **AI 驱动创建**　通过 NiceTool Skill 将自然语言需求转化为工具，支持连续修改和调试。
- **完整发布流程**　从预览验证到正式发布，提供版本记录、回滚和日志查看。
- **统一工具中心**　按项目组织工具，支持浏览、搜索、筛选和直接运行。
- **共享数据能力**　集中管理 MySQL、MongoDB 数据源、平台变量和枚举，供工具复用。
- **团队访问管理**　支持内置账号、OIDC/OAuth2、个人 Token 和用户项目授权。
- **工具内 AI 对话**　使用统一配置的模型，让用户围绕当前页面的数据连续追问。

## 体验示例

部署完成后，进入[工具市场](http://127.0.0.1:8000/user/index)，点击「发布工具」。上传 [order_lookup.py](examples/demo/order_lookup.py) 或 [ai_chat.py](examples/demo/ai_chat.py)，用不带扩展名的文件名作为工具标识。发布后会直接上架，请在测试实例中体验。订单查询无需模型，销售问答需先配置共享模型。

## 创建你的第一个 AI 工具

已有 NiceTool 实例时，先在工作项目中[安装 NiceTool Skill](http://127.0.0.1:8000/docs/install)并完成账号授权，再向支持 Skill 的 AI 编程助手描述需求。

> 创建一个订单查询工具，使用已配置的订单数据源，支持按订单号、日期和状态筛选，分页展示结果。先生成预览，不发布。

打开 AI 返回的预览地址，验证后继续调整。

> 增加订单金额汇总，并支持导出当前筛选结果，最多导出 1000 条。

确认效果和目标实例后发布。

> 将已验证的工具发布到订单项目，并核对正式状态。

管理员为成员分配项目访问权限后，成员即可从工具中心打开使用。普通使用者无需安装开发环境，也无需编写代码。发布需要相应权限。更多示例见[开发任务示例](plugins/nicetool/skills/nicetool/references/scenes.md)。

## 部署自己的平台

选择 Docker 或本地开发方式，在项目根目录执行命令。两种方式都会在启动时自动建表。

### Docker 部署

准备 Docker 和 OpenSSL。以下命令在同一个 POSIX Shell 中执行。首次生成的密码和密钥请保存到密码管理器中，后续复用。

```sh
export MYSQL_PASSWORD="$(openssl rand -hex 24)"
export STORAGE_SECRET="$(openssl rand -hex 48)"
```

```sh
docker build -t nicetool-open .
docker network create nicetool-net
docker run -d --name nicetool-db --network nicetool-net \
  -v nicetool-mysql:/var/lib/mysql \
  -e MYSQL_RANDOM_ROOT_PASSWORD=yes \
  -e MYSQL_DATABASE=nicetool_open -e MYSQL_USER=nicetool \
  -e MYSQL_PASSWORD mysql:8.0
```

检查 MySQL 是否就绪。如果数据库仍在初始化，等几秒再执行一次。

```sh
docker exec nicetool-db sh -c 'MYSQL_PWD="$MYSQL_PASSWORD" mysql -h127.0.0.1 -u nicetool nicetool_open -e "SELECT 1"'
```

查询返回 `1` 后启动 NiceTool。镜像构建时按 `uv.lock` 安装依赖，启动时执行 `uv run --no-sync python main.py`。

```sh
docker run -d --name nicetool --network nicetool-net \
  -p 127.0.0.1:8000:8000 -e MYSQL_HOST=nicetool-db \
  -e MYSQL_DATABASE=nicetool_open -e MYSQL_USER=nicetool \
  -e MYSQL_PASSWORD -e STORAGE_SECRET nicetool-open
docker logs -f nicetool
```

按 Ctrl+C 退出日志查看，容器会继续运行。`nicetool-mysql` 卷只持久化 MySQL 数据。替换容器前，请备份容器内的工具文件。

### 本地开发

准备 Python 3.13、uv 和 MySQL 8。用 MySQL 管理员账号创建数据库和应用账号，将占位符替换为随机十六进制密码。

```sql
CREATE DATABASE nicetool_open CHARACTER SET utf8mb4;
CREATE USER 'nicetool'@'localhost' IDENTIFIED BY 'REPLACE_WITH_RANDOM_HEX';
GRANT ALL ON nicetool_open.* TO 'nicetool'@'localhost';
```

首次配置且项目中尚无 `.env` 时，只执行一次以下命令

```sh
uv sync --python 3.13 --locked
umask 077
cp -n .env.example .env
uv run --no-sync python -c 'import secrets; print("STORAGE_SECRET=" + secrets.token_urlsafe(48))' >> .env
```

在 `.env` 中把 `MYSQL_PASSWORD` 设为上面的数据库密码，然后启动服务。

```sh
uv run --no-sync python main.py
```

## 界面语言

NiceTool 支持简体中文和英文。可在登录页或应用内点击语言按钮切换，选择会保存在当前浏览器。未手动选择时，优先使用浏览器语言，再回退到 `NICEGUI_LANGUAGE`，默认值为 `zh-CN`。切换会重新加载页面，请先保存未完成的工作。

工具名、工作台名称和业务数据保留原文。自定义工具可从 [core.i18n](core/i18n.py) 导入 `tr` 并在[英文词典](core/en.json)中维护翻译。

## 首次登录

初始化完成前，请只允许本机访问。确认[健康检查](http://127.0.0.1:8000/health)返回 `OK` 后，打开[登录页](http://127.0.0.1:8000/auth/login)创建首个管理员。

[工具市场](http://127.0.0.1:8000/user/index) · [工作台导航](http://127.0.0.1:8000/workspaces) · [管理后台](http://127.0.0.1:8000/admin)

## 项目官网

[双语项目官网](website/)包含产品截图、AI Harness 工作流程和部署指南。无需启动后端，在仓库根目录运行以下命令。

线上站点：<https://nicetool.fjwoo.cn> · [简体中文](https://nicetool.fjwoo.cn/?lang=zh-CN) · [English](https://nicetool.fjwoo.cn/?lang=en)。GitHub Pages 从 `main` 分支的 `website/` 目录发布。

```sh
python3 -m http.server 8088 --bind 127.0.0.1 --directory website
```

[简体中文](http://127.0.0.1:8088/?lang=zh-CN) · [English](http://127.0.0.1:8088/?lang=en)

## 文档

- [平台使用指南](http://127.0.0.1:8000/guide) · [API](http://127.0.0.1:8000/docs) · [安装 Skill](http://127.0.0.1:8000/docs/install)
- [工具开发场景](plugins/nicetool/skills/nicetool/references/scenes.md) · [工作台生命周期](plugins/nicetool/skills/nicetool/references/workspace.md) · [数据源](plugins/nicetool/skills/nicetool/references/datasources.md)
- [AI 工作台](plugins/dsh-nicetool/README.md) · [对话接口](core/capabilities/ai.py) · [模型配置](public/admin/ai_model.py)

## 开发者说明

平台底层采用 Python、NiceGUI、FastAPI 和 MySQL。工具源码版本保存在数据库中，`tools/` 是可重建的运行缓存。工具代码在服务进程内执行，因此发布权限应授予可信开发者。

- 妥善备份 `STORAGE_SECRET`，登录会话和 AI 模型凭据加密都依赖它。请勿将密钥提交到版本库。
- 默认使用本地账号。接入 OIDC 或 OAuth 2.0 时，参考 [Settings](core/settings.py) 中的 `AUTH_PROVIDER_PROFILE` 和[环境配置模板](.env.example)。
- 预览和发布会执行 Python 代码。请仅向可信用户开放相关权限，隔离运行环境，并按最小权限配置数据源账号。
- 表结构见[初始化 SQL](scripts/init.sql)。请使用独立测试环境运行测试，部分测试需要本地回环端口和终端。

```sh
uv run python -m unittest discover -s tests
```

## 参与贡献

欢迎提交问题报告、文档改进和聚焦的代码修改。报告问题时提供复现步骤、版本和脱敏日志。行为变更请附测试及迁移说明。

## 项目标签

`python` · `nicegui` · `fastapi` · `ai-tools` · `ai-agent` · `ai-harness` · `internal-tools` · `low-code` · `tool-management` · `self-hosted` · `mysql` · `mongodb` · `developer-tools`

## 许可证

本文档基于 [rangwea/nicetool](https://github.com/rangwea/nicetool) 的 README 改编，原文采用 [MIT 许可证](docs/README-source-license.txt)，Copyright © 2026 wikia。当前副本尚未指定项目整体许可证。
