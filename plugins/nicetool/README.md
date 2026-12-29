# NiceTool Codex Plugin

This plugin packages the repository's NiceTool skill for installation through a Codex plugin marketplace.

## Install from a clone

```bash
codex plugin marketplace add /absolute/path/to/nicetool
codex plugin add nicetool@personal
```

Start a new Codex task after installation so the `nicetool` skill is loaded.

## Install from Git

After this repository is pushed to a Git remote, replace `OWNER/REPOSITORY` with its GitHub location:

```bash
codex plugin marketplace add OWNER/REPOSITORY --ref main
codex plugin add nicetool@personal
```

## Update

Refresh the configured marketplace, reinstall the plugin, and start a new task:

```bash
codex plugin marketplace upgrade personal
codex plugin add nicetool@personal
```

The plugin does not contain NiceTool access tokens or local environment configuration. Each user must initialize their own NiceTool CLI environment and set its referenced token environment variable.


## Independent skills

`skills/nicetool` creates and validates two-file Vue 3 + FastAPI tools. `nicetool-search` provides search and capability
reads; `nicetool-analysis` provides bounded read-only datasource queries.

Both read `~/.config/nicetool/config.toml` (or NICETOOL_CONFIG), using independent
`[nicetool_search]` and `[nicetool_analysis]` sections with `url` and `token_env`.
They never select `environments.prod`, NICETOOL_ENV, or a hardcoded server.
The platform init script fills both sections from its registered production
profile by default; existing configuration is preserved unless explicitly replaced.

Deploy this revision, then download `/api/downloads/nicetool-search-skill.zip` or
`/api/downloads/nicetool-analysis-skill.zip`, unzip into `~/.codex/skills/`, and
start a new task. Add the two configuration sections to existing config files,
or use the platform `/api/init.sh` to initialize a new file. Python 3.9+ is required.
See [connection configuration](../../docs/nicetool-connection-config.md).

The original install.sh still installs the original nicetool skill. Analysis
requires an authenticated administrator (PAT needs tool:admin); no database
schema migration is required. Web UI uses separate deployment URL/token settings.
