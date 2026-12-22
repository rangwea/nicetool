<p align="center"><img src="docs/assets/logo.svg" alt="NiceTool logo" width="72" height="72"></p>

# NiceTool Open

English | [简体中文](README.zh-CN.md)

[![AI Harness](https://img.shields.io/badge/AI-Harness-6346D9)](plugins/nicetool/skills/nicetool/SKILL.md)
[![Python](https://img.shields.io/badge/Python-3.13%2B-3776AB?logo=python&logoColor=white)](pyproject.toml)
[![NiceGUI](https://img.shields.io/badge/UI-NiceGUI-5898D4)](https://nicegui.io/)
[![FastAPI](https://img.shields.io/badge/API-FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

**NiceTool is an AI platform for internal tools. Describe what you need, verify it in a browser, and publish it for your team.**

## Why NiceTool?

An AI coding assistant can build an order lookup from a few sentences. Then someone on the support team asks, “Where can I try it?” A developer still has to provision a test environment, connect a data source, and set permissions. Even after support verifies the results, someone has to deploy a service and share its URL.

**As AI speeds up coding, the bottleneck for internal tools shifts to test environments and deployment.**

With NiceTool, teams deploy a shared runtime and configure data sources and project access up front. New tools reuse that setup. Here’s how the AI Harness takes the order lookup from draft to release.

- **Share a preview link.** After static checks pass, the agent creates a preview. Support staff can filter orders and verify details in a browser without installing Python.
- **Retest at the same URL.** If a filter returns the wrong orders, the agent can inspect preview logs, revise the code, and update the same preview. Testers refresh the page and try again.
- **Publish after verification.** Confirm the target project and authorize the release. Members with access can open the published version in the marketplace. Each tool runs on the shared platform, with version history and rollback available.

[AI Harness](#how-the-ai-harness-works) · [Chat](#ai-conversations-inside-a-tool) · [Model settings](#configure-the-shared-ai-model) · [AI workbench](#ai-workbench-for-creators) · [Deployment](#deploy-your-own-platform)

## See NiceTool in action

![NiceTool home page](docs/assets/en/home.png)

### Preview and verify

The [order lookup example](examples/demo/order_lookup.py) generates 47 sample orders in SQLite. Filter by **Flagged** and check that 24 orders match. Open a row to inspect its details.

![Filtered sample orders](docs/assets/en/orders.png)

### Find tools in the marketplace

Search by keyword, project, or tag. Switch between cards and a table, or open My Tools to publish an update. The AI actions appear when a workbench is configured.

![Marketplace with the two sample tools](docs/assets/en/market.png)

### Open tools in a team workspace

Administrators group tools into menus and choose who can see each workspace. Open orders and sales in separate tabs. Switching tabs keeps filters and page numbers. Closing a tab releases its state. Project permissions still control which tools you can run.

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
    A[Describe the task] --> B[Find tools and context] --> C[Write or edit Python]
    C --> D[Static checks] --> E[Preview and verify]
    E -->|Logs and feedback| C
    E -->|Authorized release| F[Tool marketplace]
```

The [NiceTool Skill](plugins/nicetool/skills/nicetool/SKILL.md) gives the agent templates, validation rules, and a [release workflow](plugins/nicetool/skills/nicetool/references/lifecycle.md). A failed check sends the draft back for edits. After a successful check, open the preview, exercise the controls, and use the logs to diagnose failures. Publishing requires separate authorization.

Tools can also include AI features. The [chat module](core/capabilities/ai.py) uses Pydantic AI Harness to compact long conversations and Pydantic AI to limit model requests and tool calls per turn.

### AI conversations inside a tool

In the [sales assistant](examples/demo/ai_chat.py), select December and ask “What were total sales this month?” Then switch to November and ask “How much higher were December sales?” The assistant responds in the selected language. Check the figures against the three stores shown on screen. December totals ¥320,000 and November totals ¥280,000, a difference of ¥40,000.

![Sales assistant with the month selector, store totals, and suggested questions](docs/assets/en/chat.png)

The tool passes the selected month and store totals to `ai.chat_panel` through `context_provider` on each turn. The conversation supports streaming, follow-up questions, cancellation, and clearing history. Only pass data the user may share with the configured model provider.

### Configure the shared AI model

1. Open [Administration](http://127.0.0.1:8000/admin) → **AI models**. Choose DeepSeek or an OpenAI-compatible provider and enter its API base URL and key.
2. Fetch the model list or type a model ID and press Enter. Test the connection with the current form values. Fetching and testing do not save changes.
3. Enable the shared model and save. New requests use the saved settings. The server keeps the provider key encrypted with a key derived from `STORAGE_SECRET`.

![Shared model settings with provider, API base URL, model ID, and connection test](docs/assets/en/model.png)

### AI workbench for creators

The optional [dsh workbench](plugins/dsh-nicetool/README.md) lets creators search for existing tools or draft new ones. From the marketplace, choose **Find with AI** or **Create with AI**. Review the prefilled request before sending it. Search results link to tools and describe their inputs and limitations.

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
- **Shared data resources** — Manage MySQL and MongoDB data sources, platform variables, and enums for tools to reuse.
- **Team access management** — Support built-in accounts, OIDC/OAuth2, personal tokens, and per-user project permissions.
- **Embedded AI** — Add a chat panel to a tool and use a centrally managed model for follow-up questions.

## Try the examples

After setup, open the [marketplace](http://127.0.0.1:8000/user/index) and choose **Publish tool**. Upload [order_lookup.py](examples/demo/order_lookup.py) or [ai_chat.py](examples/demo/ai_chat.py) using its filename stem as the tool ID. Use a test instance because publishing makes the tool available immediately. The order example needs no model. Configure the shared model for sales questions.

## Create your first AI tool

If you already have a NiceTool instance, [install the NiceTool Skill](http://127.0.0.1:8000/docs/install) in your working project and authorize your account. Then describe your requirements to an AI coding assistant that supports Skills.

> Create an order query tool using the configured order data source. Support filtering by order number, date, and status, and display paginated results. Generate a preview first. Do not publish it.

Open the preview URL returned by the assistant, verify the result, and request improvements.

> Add an order amount summary and let me export the current filtered results, up to 1,000 rows.

Once you have verified the tool and the target instance, publish it.

> Publish the verified tool to the orders project and check its published state.

After an administrator grants project access, members can open the tool from the tool center. End users do not need a development environment or programming experience. Publishing requires the appropriate permissions. See [development task examples](plugins/nicetool/skills/nicetool/references/scenes.md) for more prompts.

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

Install Python 3.13, uv, and MySQL 8. As a MySQL administrator, create a database and account. Replace the placeholder with a random hexadecimal password.

```sql
CREATE DATABASE nicetool_open CHARACTER SET utf8mb4;
CREATE USER 'nicetool'@'localhost' IDENTIFIED BY 'REPLACE_WITH_RANDOM_HEX';
GRANT ALL ON nicetool_open.* TO 'nicetool'@'localhost';
```

For a fresh checkout without an existing `.env`, run once

```sh
uv sync --python 3.13 --locked
umask 077
cp -n .env.example .env
uv run --no-sync python -c 'import secrets; print("STORAGE_SECRET=" + secrets.token_urlsafe(48))' >> .env
```

Set `MYSQL_PASSWORD` in `.env` to the password used above. Start the server with

```sh
uv run --no-sync python main.py
```

## Language

NiceTool supports English and Simplified Chinese. The language button on the sign-in page and in the app saves your choice in this browser. If no choice is saved, NiceTool checks your browser preferences and then falls back to `NICEGUI_LANGUAGE` (default `zh-CN`). Switching languages reloads the page. Save unfinished work first.

Tool names, workspace names and business data stay as entered. For new tools, use `tr` from [core.i18n](core/i18n.py) with entries in the [English catalog](core/en.json).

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
- [Tool patterns](plugins/nicetool/skills/nicetool/references/scenes.md) · [Workspace lifecycle](plugins/nicetool/skills/nicetool/references/workspace.md) · [Data sources](plugins/nicetool/skills/nicetool/references/datasources.md)
- [AI workbench](plugins/dsh-nicetool/README.md) · [Chat API](core/capabilities/ai.py) · [Model settings](public/admin/ai_model.py)

## Developer notes

The platform uses Python, NiceGUI, FastAPI, and MySQL. Tool source versions are stored in the database, and `tools/` is a rebuildable runtime cache. Tool code executes within the service process, so publishing permissions should be granted to trusted developers.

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

`python` · `nicegui` · `fastapi` · `ai-tools` · `ai-agent` · `ai-harness` · `internal-tools` · `low-code` · `tool-management` · `self-hosted` · `mysql` · `mongodb` · `developer-tools`

## License

This README adapts [rangwea/nicetool](https://github.com/rangwea/nicetool) under its [MIT license](docs/README-source-license.txt), copyright © 2026 wikia. This distribution has no project-wide license file.
