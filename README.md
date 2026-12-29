<p align="center"><img src="docs/assets/logo.svg" alt="NiceTool logo" width="72" height="72"></p>

# NiceTool Open

English | [简体中文](README.zh-CN.md)

[![AI Harness](https://img.shields.io/badge/AI-Harness-6346D9)](plugins/nicetool/skills/nicetool/SKILL.md)
[![Python](https://img.shields.io/badge/Python-3.13%2B-3776AB?logo=python&logoColor=white)](pyproject.toml)
[![Vue 3](https://img.shields.io/badge/UI-Vue_3_+_Element_Plus-42B883)](frontend/package.json)
[![FastAPI](https://img.shields.io/badge/API-FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

**NiceTool is an AI platform for internal tools. Describe what you need, verify it in a browser, and publish it for your team.**

## Why NiceTool?

An AI coding assistant can build an order lookup from a few sentences. Then someone on the support team asks, “Where can I try it?” A developer still has to provision a test environment, connect a data source, and set permissions. Even after support verifies the results, someone has to deploy a service and share its URL.

**As AI speeds up coding, the bottleneck for internal tools shifts to test environments and deployment.**

Deploy one shared runtime. The AI Harness guides an order lookup from a two-file draft through a testable preview to a team workspace.

- **Share a preview link.** After static checks pass, the agent creates a preview. Support staff can filter orders and verify details in a browser without installing Python.
- **Retest at the same URL.** An open preview reloads automatically when either file changes.
- **Publish after verification.** Confirm the target project and authorize the release. Members with access can open the published version in the marketplace. Each tool runs on the shared platform, with version history and rollback available.

[AI Harness](#how-the-ai-harness-works) · [Chat](#ai-chat) · [Model settings](#configure-the-shared-ai-model) · [AI workbench](#ai-workbench-for-creators) · [Deployment](#deploy-your-own-platform)

## See NiceTool in action

![Tool editor and preview](docs/assets/en/home.png)

### Preview and verify

The [order demo](examples/vue-orders/) includes 428 sample orders. Select **To ship** for 51 matches. Inspect an order or export the results as CSV.

![Filtered sample orders](docs/assets/en/orders.png)

### Find tools in the marketplace

Search by project, tool name or tag. Choose **Edit** to revise your own tool.

![Marketplace](docs/assets/en/market.png)

### Open tools in a team workspace

Under **Admin → Workspaces**, create a workspace and a group, then add tools. Switching tabs preserves filters and page numbers. Closing a tab releases its page state. Project access is also required.

![Order lookup in the sales workspace](docs/assets/en/workspace.png)

## From an idea to a working tool

1. **Describe the task** — Tell your AI assistant which data to query, what actions to perform, and how to present the results.
2. **Generate a tool** — The assistant uses project context, configured data sources, and development conventions to build it.
3. **Preview and refine** — Open the preview, request changes in natural language, and let the assistant inspect logs to troubleshoot issues.
4. **Publish and share** — Publish the verified tool to the tool center and grant project access to the members who need it.
5. **Keep improving** — Iterate on feedback and use versions and logs to support ongoing maintenance.

## How the AI Harness works

```mermaid
flowchart LR
    A[Describe the task] --> B[Find tools and context] --> C[Edit HTML and Python]
    C --> D[Static checks] --> E[Preview and verify]
    E -->|Logs and feedback| C
    E -->|Authorized release| F[Tool marketplace]
```

The [NiceTool Skill](plugins/nicetool/skills/nicetool/SKILL.md) gives the agent templates, validation rules, and a [release workflow](plugins/nicetool/skills/nicetool/references/lifecycle.md). A failed check sends the draft back for edits. After a successful check, open the preview, exercise the controls, and use the logs to diagnose failures. Publishing requires separate authorization.

Platform [AI chat](core/capabilities/ai.py) uses Pydantic AI Harness with an administrator-configured model.

### AI chat

Choose **AI chat** in the navigation bar. Share only information approved for the model provider.

The [sales assistant](examples/ai-chat) supports follow-up questions across months, streaming, stopping and clearing a conversation. The [order lookup example](examples/order-lookup) keeps the original 47 sample orders, status filter, pagination and details.

![AI chat](docs/assets/en/chat.png)

### Configure the shared AI model

1. Go to [Admin](http://127.0.0.1:8000/admin) → **Model**. Select DeepSeek or an OpenAI-compatible provider and enter the API base URL and key.
2. Enter the model ID and choose **Test** to verify connectivity.
3. Enable the shared model and save. New requests use the saved settings. The server keeps the provider key encrypted with a key derived from `STORAGE_SECRET`.

![Shared model settings with provider, API base URL, model ID, and connection test](docs/assets/en/model.png)

### AI workbench for creators

In hosted mode, choose **Find with AI** or **Create with AI** in the marketplace to search for tools or create drafts in the [dsh workbench](plugins/dsh-nicetool/README.md).

![New session in the hosted AI workbench](docs/assets/en/workbench.png)

The Docker image includes dsh. To enable hosted mode, add `-e DSH_ENABLED=true -e PUBLIC_URL=http://127.0.0.1:8000 -v nicetool-dsh:/var/lib/nicetool/dsh` before the image name in the application command below. Use your actual public origin. Hosted mode uses the platform login and shared model at the [AI workbench](http://127.0.0.1:8000/ai/). See the plugin guide for search and test-preview configuration. A temporary preview does not publish a tool.

## What can you build?

| Use case | Examples |
| --- | --- |
| Data queries | Filter records by order number, status, and date, with paginated results |
| Business operations | Build maintenance forms, batch processing tools, and everyday admin utilities |
| Analytics | Summarize business metrics, create charts and dashboards, and export reports |
| Team collaboration | Publish tools centrally, assign project permissions, and provide a shared entry point |

## Platform capabilities

- **AI-assisted creation** — Turn natural-language requirements into tools with the NiceTool Skill, then refine and debug them through follow-up requests.
- **Publishing workflow** — Preview and verify tools before publishing, with version history, rollback, and logs.
- **Unified tool center** — Organize tools by project and browse, search, filter, and run them in one place.
- **Resources** — Manage sources, variables and enums. Workers do not inherit platform credentials through the environment.
- **Team access management** — Support built-in accounts, OIDC/OAuth2, personal tokens, and per-user project permissions.
- **AI chat** — Access the shared model from the navigation bar.

### Use managed resources in server.py

Create the data source, variable and enum in Administration. Grant access by project and tool identifier in the platform environment and restart the platform. Access defaults to none. This example covers published demo/orders, including workspace sessions.

```dotenv
WORKER_RESOURCES='{"demo/orders":{"datasources":["sales_ro"],"variables":["REGION"],"enums":["OrderStatus"]}}'
```

```python
from core.datasource_manager import db
from core.variable_manager import variables
from core.enum_config import enum_select_options

region = variables.get("REGION")
options = enum_select_options("OrderStatus")
engine = db["sales_ro"]
```

MySQL returns a SQLAlchemy Engine and supports `with db.get_mysql_session("sales_ro") as session`. MongoDB returns a Database. Changes to managed values take effect on the next tool API request. Preview grants use a separate `preview:<SHA-256 of the source bundle>` key and must be renewed when the content changes.

Granted code can read business credentials, including future releases under the same identifier. Trust the publishers and use read-only accounts where possible. Keep secrets out of responses, logs and model context. Workers share the platform OS account and cannot isolate malicious code.

## Try the examples

Open the [marketplace](http://127.0.0.1:8000/user/index), create a tool named orders, and select [index.html](examples/vue-orders/index.html) and [server.py](examples/vue-orders/server.py) together. Enable **Live preview** and edit either file. After publishing on a test instance, open the tool from the marketplace or add it to a workspace as an administrator.

After each completed edit, the Skill runs the following command to validate both files and upload one snapshot to the configured test preview. Publishing requires separate approval.

```sh
python3 plugins/nicetool/skills/nicetool/scripts/tool-cli.py --env test preview demo orders --file examples/vue-orders
```

## Create your first AI tool

If you already have a NiceTool instance, [install the NiceTool Skill](http://127.0.0.1:8000/docs/install) in your working project and authorize your account. Then describe your requirements to an AI coding assistant that supports Skills.

> Create an order query tool using the configured order data source. Support filtering by order number, date, and status, and display paginated results. Generate a preview first. Do not publish it.

Open the preview URL returned by the assistant, verify the result, and request improvements.

> Add an order amount summary and let me export the current filtered results, up to 1,000 rows.

Once you have verified the tool and the target instance, publish it.

> Publish the verified tool to the orders project and check its published state.

After an administrator grants project access, members can open the tool from the tool center. End users do not need a development environment or programming experience. Publishing requires the appropriate permissions. See [development task examples](plugins/nicetool/skills/nicetool/references/web/) for more prompts.

## Deploy your own platform

Choose Docker or local development. Run commands from the repository root. Both paths create tables on startup.

### Docker

Use Docker and OpenSSL in a POSIX shell. Generate credentials once and keep them in a secret manager. Run the following commands in the same shell.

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

Check that MySQL accepts connections. Retry after a few seconds if it is still initializing.

```sh
docker exec nicetool-db sh -c 'MYSQL_PWD="$MYSQL_PASSWORD" mysql -h127.0.0.1 -u nicetool nicetool_open -e "SELECT 1"'
```

Once the query returns `1`, start NiceTool. The image installs dependencies from `uv.lock` at build time and runs `uv run --no-sync python main.py`.

```sh
docker run -d --name nicetool --network nicetool-net \
  -p 127.0.0.1:8000:8000 -e MYSQL_HOST=nicetool-db \
  -e MYSQL_DATABASE=nicetool_open -e MYSQL_USER=nicetool \
  -e MYSQL_PASSWORD -e STORAGE_SECRET nicetool-open
docker logs -f nicetool
```

Press Ctrl+C to stop following logs. The containers keep running. The `nicetool-mysql` volume persists MySQL data only. Back up any tool files stored in the container before replacing it.

### Local development

Install Node.js, Python 3.13, uv, and MySQL 8. As a MySQL administrator, create a database and account. Replace the placeholder with a random hexadecimal password.

```sql
CREATE DATABASE nicetool_open CHARACTER SET utf8mb4;
CREATE USER 'nicetool'@'localhost' IDENTIFIED BY 'REPLACE_WITH_RANDOM_HEX';
GRANT ALL ON nicetool_open.* TO 'nicetool'@'localhost';
```

For a fresh checkout without an existing `.env`, run once

```sh
uv sync --python 3.13 --locked
npm ci --prefix frontend --ignore-scripts
umask 077
cp -n .env.example .env
uv run --no-sync python -c 'import secrets; print("STORAGE_SECRET=" + secrets.token_urlsafe(48))' >> .env
```

Set `MYSQL_PASSWORD` in `.env` to the password used above. Start the server with

```sh
uv run --no-sync python main.py
```

## Language

NiceTool supports English and Simplified Chinese. The language button on the sign-in page and in the app saves your choice in this browser. If no choice is saved, NiceTool checks your browser preferences and then falls back to `DEFAULT_LANGUAGE` (default `zh-CN`). Switching languages reloads the page. Save unfinished work first.

Business data and tool names stay as entered. Tools can read window.NiceTool.language.

## First sign-in

Keep the service on localhost until setup is complete. Check that [health](http://127.0.0.1:8000/health) returns `OK`, then open [Sign in](http://127.0.0.1:8000/auth/login) to create the first administrator.

[Tool marketplace](http://127.0.0.1:8000/user/index) · [Workspaces](http://127.0.0.1:8000/workspaces) · [Administration](http://127.0.0.1:8000/admin)

## Project website

The [bilingual project website](website/) includes a product tour, the AI Harness workflow and setup instructions. Run this command from the repository root without starting the backend.

Live site: <https://nicetool.fjwoo.cn> · [简体中文](https://nicetool.fjwoo.cn/?lang=zh-CN) · [English](https://nicetool.fjwoo.cn/?lang=en). GitHub Pages deploys the `website/` directory from `main`.

```sh
python3 -m http.server 8088 --bind 127.0.0.1 --directory website
```

[简体中文](http://127.0.0.1:8088/?lang=zh-CN) · [English](http://127.0.0.1:8088/?lang=en)

## Documentation

- [Platform guide](http://127.0.0.1:8000/guide) · [API](http://127.0.0.1:8000/docs) · [Skill installation](http://127.0.0.1:8000/docs/install)
- [Tool patterns](plugins/nicetool/skills/nicetool/references/web/) · [Workspace lifecycle](plugins/nicetool/skills/nicetool/references/workspace.md) · [UI design](plugins/nicetool/skills/nicetool/references/design.md)
- [AI workbench](plugins/dsh-nicetool/README.md) · [Chat API](core/capabilities/ai.py) · [Model settings](public/api/ai_model_api.py)

## Developer notes

This branch runs two-file web tools using Vue 3, Element Plus and FastAPI. MySQL versions both files together. The .nt files in tools/ are rebuildable. Rewrite and republish legacy single-file tools. Python workers use Unix sockets on Linux or macOS and run under the platform OS account. Run trusted code only. See the [runtime contract](design.md).

- Back up `STORAGE_SECRET`. Sessions and AI credential encryption depend on it. Keep secrets out of version control.
- Local accounts are the default. For OIDC or OAuth 2.0, see `AUTH_PROVIDER_PROFILE` in [Settings](core/settings.py) and the [environment template](.env.example).
- Previewing and publishing execute Python code. Restrict these actions to trusted users, isolate the runtime, and grant data source accounts only the permissions they need.
- See the [initial schema](scripts/init.sql). Run tests in a separate environment with loopback networking and a terminal available.

```sh
uv run python -m unittest discover -s tests
```

## Contributing

Issue reports, documentation improvements, and focused code changes are welcome. Include reproduction steps, version information, and sanitized logs when reporting an issue. Add tests and migration notes for behavior changes.

## Topics

`python` · `vue3` · `fastapi` · `ai-tools` · `ai-agent` · `ai-harness` · `internal-tools` · `low-code` · `tool-management` · `self-hosted` · `mysql` · `mongodb` · `developer-tools` · `dsh-plugin`

## License

This project is licensed under the [MIT License](LICENSE), copyright © 2026 wikia. This README text adapts [rangwea/nicetool](https://github.com/rangwea/nicetool) under its own [MIT license](docs/README-source-license.txt), copyright © 2026 wikia.
