# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-29

Initial open-source release of the NiceTool platform.

### Added

- Natural-language internal tool generation via the AI Harness (NiceTool Skill): describe a task, generate a Python tool, run static checks, preview in the browser, and publish for the team.
- Preview → verify → publish workflow with version history, rollback, and preview logs.
- Unified tool center: organize tools by project; search, filter, browse, and run them in one place.
- Shared data resources: MySQL and MongoDB data sources, platform variables, and enums.
- Team access management: built-in accounts, OIDC/OAuth2, personal access tokens, and per-user project permissions.
- Embedded AI chat panel in tools backed by a centrally managed model.
- Bilingual (English / Simplified Chinese) UI and documentation.
- Docker deployment (single container plus MySQL) and local development setup.
- `@nicetool/dsh-plugin` (`plugins/dsh-nicetool`): NiceTool discovery and capability cards and opt-in test previews inside dsh Web.
- Project website (`website/`) deployed to GitHub Pages at nicetool.fjwoo.cn.

[0.1.0]: https://github.com/rangwea/nicetool/releases/tag/v0.1.0
