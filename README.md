> [!IMPORTANT]
> **This repository is archived. The main repository has moved to [github.com/lingdawork/LingDaWork](https://github.com/lingdawork/LingDaWork).**
> Install, upgrade and release instructions there supersede this page; Gitee and `ghcr.io/lingda-ai` references here are historical.

<p align="center">
  <img src="docs/assets/readme-banner.png" alt="LingDaWork Banner" width="600" />
</p>

<p align="center">
  <strong>A smarter, self-hosted AI assistant — multi-user, multi-agent.</strong>
</p>

<p align="center">
  <a href="https://www.python.org/downloads/"><img alt="Python 3.12+" src="https://img.shields.io/badge/python-3.12%2B-blue?logo=python&logoColor=white" /></a>
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-green" /></a>
  <a href="releases"><img alt="Version" src="https://img.shields.io/badge/version-0.1.0-orange" /></a>
  <a href="https://github.com/astral-sh/ruff"><img alt="Code Style: Ruff" src="https://img.shields.io/badge/code%20style-ruff-000000?logo=ruff&logoColor=white" /></a>
</p>

<p align="center">
  <a href="#-highlights">Highlights</a> ·
  <a href="#-overview">Overview</a> ·
  <a href="#-core-technology">Core Technology</a> ·
  <a href="#-features">Features</a> ·
  <a href="#-roadmap">Roadmap</a> ·
  <a href="#-quick-start">Quick Start</a> ·
  <a href="#-contents">Contents</a>
</p>

<p align="center">
  <b>English</b> · <a href="README_CN.md">中文</a>
</p>

---

**LingDaWork** is an open-source, self-hosted AI assistant. It's not just a tool — it's a digital life form that can operate in parallel. Through its multi-agent architecture, it builds an intelligent environment that is both independent and collaborative for teams, families, and individuals. Best of all, it runs entirely on your machine — the fully self-hosted design means privacy is never a compromise, while single-process startup makes the powerful web console, CLI, and IM integrations readily accessible.

Chat through the Web Dashboard, Feishu, DingTalk, QQ, WeChat, Telegram, Discord, WeCom, or programmatic HTTP/SSE/WebSocket. Extend capabilities with the **expert library**, **Connectors** (OAuth + MCP), and **ACP** integration for IDE workflows.

> **Derivative notice**: LingDaWork is an independent project by a solo developer (LingDa), built on top of Tencent Cloud's open-source [Octop](https://github.com/TencentCloud/Octop) (MIT License). The original copyright notice is retained in [LICENSE](LICENSE) and [NOTICE](NOTICE). The agent runtime keeps using the upstream octop-harness / octop-memory / octop-gateway / octop-browser libraries.

> **Editions**: this repository is the MIT community edition. The commercial enterprise edition (multi-tenant, tenant-bound SAML/OIDC, SCIM, resource ACL, audit export) is a separate private package built on the same core. DLP and HA worker adapters are on the roadmap, not current paid commitments. See [docs/editions.md](docs/editions.md) for the boundary.

## ✨ Highlights

| | Feature | Description |
|---|---------|-------------|
| 👥 | **Multi-user expert team** | One admin, shared household; built-in expert library and expert market — switch specialists per scenario |
| 🤝 | **Cloud collaboration** | Link this LingDaWork to another instance to browse peer experts and chat across instances; history stays on the expert's side |
| 🎭 | **MBTI personas** | 16 personality templates plus an interactive quiz — give each agent a distinct character |
| 🎯 | **AgentTeams** *(Beta)* | A coordinator schedules multiple experts on multi-step work; [details](docs/expert-teams.md) |
| 🔒 | **Security built-in** | JWT multi-user isolation, tool approval, shell command guardrails, and PII redaction — data stays local |
| 🔌 | **Connector ecosystem** | Built-in OAuth / MCP connectors (Tencent Docs, Tencent Meeting, Notion, TickTick, Feishu, …) plus custom MCP servers — [supported connectors](docs/connectors.md) |
| 💾 | **Pluggable workspace backends** | Local disk, Docker sandbox, PostgreSQL, or COS/S3 for agent files — separate from the control-plane DB |
| 🧠 | **Portable memory** | Powered by [Octop Memory](https://github.com/TencentCloud/octop-memory); memory migrates with the workspace |
| 📚 | **Knowledge base** | RAG over your documents; share corpora within a deployment and ground answers in your private data — [retrieval debugger](docs/knowledge-retrieval.md) |
| 🧩 | **Plugins** | Extend LingDaWork with third-party plugins; bundled plugins are seeded and toggled on demand |
| ↔️ | **ACP bidirectional** | `lingdawork acp` for IDE/terminal AI; delegate to OpenCode / Claude Code with permission gates |
| 💻 | **Terminal AI+** | Interactive shell in the browser — AI-assisted command execution and troubleshooting |
| 🌐 | **Browser AI+** | Headless Chromium sessions for web automation, screenshots, and remote browsing |
| 🖥️ | **Remote desktop** | Live screen and input from the dashboard on Linux, Windows, and macOS — remote office work and GUI apps; one-click isolated desktop on headless Linux |
| 🪟 | **Desktop client** | Native Windows / macOS / Linux apps (and FnOS packages) alongside the web dashboard |
| 🏠 | **Self-hosted** | Dashboard, CLI, IM channels, and cron in one `lingdawork run` — all data under `~/.lingdawork/` |

## 📌 Overview

LingDaWork is a self-hosted AI assistant platform for households and small teams. It runs a single process that serves a web dashboard, a CLI, IM channels (Feishu, DingTalk, QQ, WeChat, Telegram, Discord, Slack, WhatsApp, WeCom, and more), and cron automation — all sharing one control-plane database under `~/.lingdawork/` (SQLite by default; PostgreSQL optional).

> LingDaWork's design goal: keep every conversation, workspace, and credential on your own machine, while giving each user a personal team of specialized agents they can switch between per task.

<details>
<summary>🐾 What can you do with LingDaWork</summary>

- **Personal assistant** — let a dedicated agent write weekly reports, organize notes, and manage your schedule; memory persists with the workspace.
- **Family sharing** — one admin account, the whole household; assign different agents and experts per member; share experts and knowledge bases when useful.
- **Team helper** — AgentTeams or parallel agents, bridging Feishu / DingTalk / WeCom / WeChat to route tasks into group chats.
- **Developer boost** — delegate coding tasks to OpenCode / Claude Code via ACP, or troubleshoot from the terminal with AI assistance.
- **Web automation** — use Browser AI+ and remote desktop for forms, screenshots, and GUI apps.
- **Scheduled tasks** — configure cron in natural language so the agent pushes or runs jobs on time every day.

</details>

## 🧠 Core Technology

| Layer | Technology |
|-------|-----------|
| **Language** | Python 3.12+ |
| **Web framework** | FastAPI + uvicorn |
| **Agent runtime** | [Octop Harness](https://github.com/TencentCloud/octop-harness) |
| **Gateway** | [Octop Gateway](https://github.com/TencentCloud/octop-gateway) |
| **Control plane DB** | SQLite (WAL, default) or PostgreSQL (optional) |
| **Frontend** | React 18 + TypeScript + Vite + Ant Design |
| **Scheduling** | APScheduler |
| **ACP** | agent-client-protocol |
| **Build / quality** | hatchling · ruff · mypy · pytest |

LingDaWork is built on the Octop Harness stack — a set of focused runtimes that LingDaWork composes into one process:

- **[Octop Harness](https://github.com/TencentCloud/octop-harness)** — Agent runtime: model routing, tools, skills, and conversation checkpointing.
- **[Octop Gateway](https://github.com/TencentCloud/octop-gateway)** — multi-platform IM channel bridge that normalizes incoming messages into a single processing pipeline.
- **[Octop Memory](https://github.com/TencentCloud/octop-memory)** — hierarchical recall with full-text search, so an agent's memory travels with its workspace.
- **[Octop Browser](https://github.com/TencentCloud/octop-browser)** — CDP-based browser automation with persistent profiles for web tasks.

Instead of an external queue or message broker, LingDaWork routes every surface — Web UI, IM, and cron — through one in-process `HarnessProcessor`. The result is a single, restart-safe process whose entire state is rebuilt from the control-plane database on boot (local SQLite by default; PostgreSQL optional).

## 🤔 Features

### Server & auth
- Multi-user JWT authentication with admin role
- First-run setup wizard (`lingdawork init`)
- Interactive API docs at `/api/docs` (off by default — set `"enable_api_docs": true` in `config.json` to enable)
- Optional Prometheus metrics at `GET /api/metrics`, enabled by `LINGDAWORK_METRICS_TOKEN` with bearer auth

### Experts
- Multiple experts per user; each has its own workspace, providers, channels, and cron
- 16 MBTI persona templates + custom system prompt
- Expert library scanned at boot (`infra/agents/experts/library/`); expert market and in-deployment expert sharing
- **AgentTeams** *(Beta)* — coordinator + member experts for multi-step tasks ([docs/expert-teams.md](docs/expert-teams.md))
- Workspace backends (expert files): local disk, Docker sandbox, PostgreSQL, COS/S3, and other remote stores — distinct from the control-plane database

### Channels & automation
- IM channels: Feishu, DingTalk, QQ, WeChat, Telegram, Discord, Slack, WhatsApp, WeCom, and more
- Proactive cron jobs with natural-language and slash-command triggers
- Unified message processing across Web UI, IM, and cron surfaces

### Surfaces
- **Web dashboard** — chat, experts / teams, connectors, channels, cron, knowledge, plugins, settings
- **Desktop client** — native apps for Windows / macOS / Linux; FnOS packages for NAS
- **CLI** — `lingdawork run`, `lingdawork chats`, `lingdawork acp`, admin commands
- **HTTP/SSE/WebSocket API** — full programmatic access
- **Remote desktop** — dashboard control of the host desktop session

### Themes

A theme replaces the whole dashboard for every user, on the web and in the desktop app. Admins install a directory or ZIP under `~/.lingdawork/themes/` and switch it from **Application Settings → Themes**. The built-in id is `default`. A missing or incompatible theme stays configured and shows an error page instead of falling back.

Guide: **[docs/themes.md](docs/themes.md)**.

### Knowledge & plugins
- **Knowledge base** — RAG over your documents; optional sharing within the same deployment
- **Plugins** — install and manage third-party plugins (`lingdawork plugin`); bundled plugins are seeded and toggled on demand from the dashboard

### ACP (Agent Client Protocol)

LingDaWork supports ACP in two directions:

1. **Inbound** — external tools use **your** LingDaWork agent
   ```bash
   lingdawork acp --agent main   # stdio ACP server for Zed, OpenCode, …
   ```

2. **Outbound** — LingDaWork delegates to external coding agents
   - Dashboard → **ACP** (`/acp`): configure runners (global per user)
   - Enable **acp_runner** per agent, then delegate in chat

Built-in outbound runners include OpenCode, CodeBuddy, Claude Code, and Codex.

Full setup: **[docs/acp.md](docs/acp.md)**.

## 🧭 Roadmap

Here are our mid-to-long term plans:

**Shipped**
- [x] **Shared resource pool** — a central pool of skills and sub-agents that any user can drop into a new expert without rebuilding from scratch.
- [x] **Expert sharing** — publish your experts to other users in the same deployment, so good configurations are reused instead of recreated.
- [x] **PC client** — 0.1.0 ships unsigned Windows / macOS / Linux installers; the build workflow supports code signing and macOS notarization when certificates are configured.
- [~] **Plugin marketplace** — plugin install and update plumbing is in place; the public marketplace is still being planned.

**In progress**
- [ ] **AgentTeams** *(Beta)* — let one coordinator autonomously schedule and orchestrate multiple experts to tackle multi-step tasks.
- [ ] **Mobile client** *(closed beta)* — native mobile apps currently in internal testing.
- [ ] **Managed Agents** *(Beta)* — shipped as managed experts and now in Beta: platform-hosted agent lifecycle (provision, scale, and operate) without running the full self-hosted stack yourself.
- [ ] **Cloud–edge continuum** *(closed beta)* — cloud brain, local hands: run LingDaWork on-device as the execution end while the cloud orchestrates and controls it.

**Planned**
- [ ] **Browser & terminal polishing** — browser skill *recording* (capture a workflow and replay it as a skill) and a more capable terminal AI assistant.
- [ ] **Self-evolution** — automatically distill everyday conversations into reusable skills, so the assistant grows with you.
- [ ] **Project** — project-scoped workspaces that group agents, files, and conversations around a shared goal.
- [ ] **Conversational control plane** — deepen LingDaWork’s own skills so chat can cover the full dashboard surface: create experts, wire channels, manage knowledge bases, and scaffold plugins end-to-end.

This roadmap may shift as the community grows; treat it as indicative only.

## 🚀 Quick Start

### Prerequisites

- Linux / macOS / Windows
- Python 3.12+; [uv](https://docs.astral.sh/uv/) is recommended for managing the virtual environment
- A modern multi-core CPU with a few GB of RAM for the process plus model/embedding caches; enough disk for the database, agent workspaces, and document corpora

### 1. Install

**Option A — install from the GitHub Release (recommended)**

1. Open the [v0.1.0 Release](https://github.com/lingdawork/LingDaWork/releases/tag/v0.1.0) and download `lingdawork-0.1.0-py3-none-any.whl` plus `SHA256SUMS.txt`.
2. Verify the SHA256 (optional but recommended):

```bash
sha256sum lingdawork-0.1.0-py3-none-any.whl
# compare with the matching value in SHA256SUMS.txt
```

3. Create a virtual environment and install:

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install lingdawork-0.1.0-py3-none-any.whl
lingdawork --version
```

**Option B — run from source**

```bash
git clone https://github.com/lingdawork/LingDaWork.git
cd LingDaWork
uv sync
uv run lingdawork --version
```

**Desktop app**: the [v0.1.0 GitHub Release](https://github.com/lingdawork/LingDaWork/releases/tag/v0.1.0) ships macOS (arm64 / x64, dmg + zip), Windows (arm64 / x64, exe), Linux (arm64 / x64, deb / rpm), and six portable zips. The installers are **unsigned and not notarized**, so macOS Gatekeeper and Windows SmartScreen will block them until you allow them manually; verify downloads with `SHA256SUMS-desktop.txt`.

> The Python artifacts and the desktop installers ship in the same Release; checksums are in `SHA256SUMS.txt` and `SHA256SUMS-desktop.txt`.

### 2. Initialize

```bash
lingdawork init
```

The interactive wizard creates the SQLite database, JWT secret, and first admin account under `~/.lingdawork/`.

### 3. Run

```bash
# Foreground (API + Web dashboard)
lingdawork run

# Custom host / port
lingdawork run --host 0.0.0.0 --port 8088

# Register as a system service (systemd / launchd / Windows service)
lingdawork service start
```

Open **http://127.0.0.1:8088**. With Docker, a valid `LINGDAWORK_DEFAULT_PASSWORD` creates the admin on first boot (credentials in `/data/.lingdawork/credential.txt`); if it is unset or rejected, open the setup wizard (unlock password in `/data/.lingdawork/lingdawork-login.txt`). Interactive `lingdawork init` / the setup wizard asks you to choose a password (≥8 characters, letters and digits).

### Docker (recommended for production)

Upgrade, backup, rollback and incident runbook: **[docs/OPERATIONS.md](docs/OPERATIONS.md)** (Chinese).

**Pull the community image (fastest)**

```bash
docker run -d --name lingdawork \
  -p 8088:8088 \
  --shm-size=1g \
  -v lingdawork-data:/data/.lingdawork \
  -e HOME=/data \
  -e LINGDAWORK_DEFAULT_PASSWORD="<strong-password-or-omit-for-setup-wizard>" \
  ghcr.io/lingdawork/lingdawork:0.1.0-lite
```

The published image is a multi-arch OCI index (`linux/amd64` and `linux/arm64`). CI smoke-tests both architectures, and the build publishes an SBOM plus GitHub build provenance. The `-lite` image keeps the footprint small. It does **not** bundle the remote desktop, Chromium browser, local embeddings or OCR models. Use the published `ghcr.io/lingdawork/lingdawork:0.1.0-full` (or `:full`) when you need those, or build the `full` variant locally with `--build-arg LINGDAWORK_IMAGE_VARIANT=full`.

```bash
# Or build and start from source
docker compose -f deploy/docker/docker-compose.yml up -d

# China mirror when ghcr.io is unreachable (no local build)
docker compose -f deploy/docker/docker-compose.cn.yml up -d

# Or build manually
bash deploy/docker/docker_build.sh
docker run -d \
  -p 8088:8088 \
  -v lingdawork-data:/data/.lingdawork \
  -e HOME=/data \
  -e LINGDAWORK_DEFAULT_PASSWORD="<strong-password-or-omit-for-setup-wizard>" \
  lingdawork:latest
```

Open `http://localhost:8088`. A valid `LINGDAWORK_DEFAULT_PASSWORD` creates the admin on first boot and writes credentials to `/data/.lingdawork/credential.txt`. If it is unset or rejected by the password policy, no admin is created — complete the setup wizard (unlock password in `/data/.lingdawork/lingdawork-login.txt`). Override the username via `LINGDAWORK_ADMIN_USERNAME`.

The Helm chart for a shared PostgreSQL and multiple replicas is documented in [deploy/helm/lingdawork/README.md](deploy/helm/lingdawork/README.md). Install it from `oci://ghcr.io/lingdawork/lingdawork/charts/lingdawork`.

> **Password policy:** at least 8 characters with letters and digits.

| Variable | Default | Description |
|----------|---------|-------------|
| `LINGDAWORK_PORT` | `8088` | HTTP listen port |
| `LINGDAWORK_DEFAULT_PASSWORD` | _(unset)_ | First-run admin password (Docker bootstrap). Valid → create admin; unset or rejected → setup wizard |
| `LINGDAWORK_ADMIN_USERNAME` | `admin` | First-run admin username |
| `LINGDAWORK_DATA` | `~/.lingdawork` | Host data directory (compose bind mount). Unset keeps the invoking user's `~/.lingdawork`; no migration on upgrade |

See [`.env.example`](.env.example) for the full list.

To serve the dashboard under a reverse-proxy subpath (for example `https://example.com/lingdawork/`), rebuild the frontend with `VITE_BASE_PATH=/lingdawork/` and strip that prefix in the proxy (nginx `proxy_pass …/;`). The default build assumes the domain root.

### Deploy with Cloud

Any Docker / Python 3.12 host works: use `deploy/docker/docker-compose.yml`, or follow the [deployment guide](deploy/README.md) for systemd / Kubernetes.

## 📑 Contents

- [Highlights](#-highlights)
- [Overview](#-overview)
- [Core Technology](#-core-technology)
- [Features](#-features)
- [Roadmap](#-roadmap)
- [Quick Start](#-quick-start)
- **Deploy & Use**
  - [Install options](#-install-options)
  - [Configuration](#️-configuration)
  - [CLI reference](#-cli-reference)
  - [Web dashboard](#️-web-dashboard)
  - [Data directory](#-data-directory)
- **Architecture & Dev**
  - [Architecture](#️-architecture)
  - [Project layout](#-project-layout)
  - [Development](#️-development)
- **Project Info**
  - [Security & privacy](#-security--privacy)
  - [Contributing](#-contributing)
  - [Changelog](#-changelog)
  - [Related projects](#-related-projects)
  - [Community](#-community)
  - [License](#-license)

## 📦 Install options

| Method | Platform | Description |
|--------|----------|-------------|
| Remote one-liner | macOS / Linux | `curl -fsSL https://gitee.com/linzhengtong/LingDaWork-Community/raw/main/scripts/install.sh \| bash` |
| Remote one-liner | Windows | `irm https://gitee.com/linzhengtong/LingDaWork-Community/raw/main/scripts/install.ps1 \| iex` or `install.bat` |
| Local script | macOS / Linux | `bash scripts/install.sh` |
| Local script | Windows | `scripts\install.bat` or `install.ps1` |
| PyPI (pending) | Any | Install the wheel from the GitHub Release for now; after publication, `pip install lingdawork` (optional extras such as `local-embedding`) |
| Docker | Any | `deploy/docker/docker-compose.yml`; China mirror: `deploy/docker/docker-compose.cn.yml` |

All install scripts provision an isolated environment at `~/.lingdawork/venv` and a `~/.lingdawork/bin/lingdawork` wrapper — they do not touch system Python.

### Upgrade

`lingdawork update` replaces only the wheel/binary — your `~/.lingdawork/` database, workspaces, secrets, and `config.json` are preserved:

```bash
lingdawork update          # fetch and install the latest lingdawork, then restart the service if one is registered
```

The schema migrates automatically on next boot; run `lingdawork init` only if the setup wizard prompts for a migration. Always back up first (`lingdawork backup`) before a cross-version upgrade.

## ⚙️ Configuration

All runtime state lives in `~/.lingdawork/`. Manage it via CLI or edit files directly.

```bash
# LLM providers and models
lingdawork models
lingdawork provider list

# IM channels
lingdawork channel list
lingdawork channel install

# Skills (per agent)
lingdawork skills list --agent main

# Cron jobs
lingdawork cron list
lingdawork cron create --help

# Users (admin)
lingdawork user list
```

### Supported LLM providers

OpenAI-compatible APIs, DashScope (Qwen), Ollama, and other presets — configure per agent in the dashboard or via `lingdawork provider`.

### Supported channels

| Channel | Credentials |
|---------|-------------|
| **Feishu** | App ID, App Secret |
| **DingTalk** | App Key, App Secret |
| **QQ** | Bot AppID, Token |
| **WeChat** | QR bind / account credentials; [CLI](docs/cli.md) |
| **Telegram** | Bot Token |
| **Discord** | Bot Token; all accessible channels allowed by default, optional channel/DM allowlists; [setup and testing](docs/discord-channel.md) |
| **WeCom** | Corp ID, Agent Secret |
| **Web Dashboard** | Enabled by default |

Other kinds (e.g. Yuanbao, Xiaoyi, MQTT) are available via the gateway — see channel setup in the dashboard or CLI.

### Supported connectors

Built-in OAuth / MCP connectors include Tencent Docs, Tencent Meeting, Notion, TickTick, OpenAlex, Feishu CLI, WeCom CLI, Agent Mail, Obsidian, WeKnora, Dify, and more. Names and descriptions are localized (`en` / `zh`).

Full catalog, auth kinds, and MCP modes: **[docs/connectors.md](docs/connectors.md)**. Custom MCP servers can be added in the dashboard.

## 📖 CLI reference

| Command | Description |
|---------|-------------|
| `lingdawork init` | Bootstrap `~/.lingdawork/` (DB, admin, JWT secret) |
| `lingdawork run` | Start LingDaWork in the foreground |
| `lingdawork service start` | Install and start as a system service |
| `lingdawork service stop` | Stop the system service |
| `lingdawork agent` | Create, list, start/stop agents |
| `lingdawork channel` | Install and manage IM channels |
| `lingdawork chats` | REPL and session management |
| `lingdawork acp` | Stdio ACP server for IDE integration |
| `lingdawork cron` | Manage scheduled tasks |
| `lingdawork models` | Provider presets and model resolution |
| `lingdawork skills` | Enable/disable per-agent skills |
| `lingdawork plugin` | Install and manage third-party plugins |
| `lingdawork backup` | Export / restore backups |
| `lingdawork migrate` | Migrate an OpenClaw or Hermes Agent setup into an expert |
| `lingdawork clean` | Remove CLI state or wipe `~/.lingdawork/` |
| `lingdawork memory list` | List running agents eligible for memory maintenance; no database changes. |
| `lingdawork memory slim [--agent ID]` | Back up and slim SQLite memory through the running host; uses the selected agent or prompts by number. Shows terminal and dashboard progress. [Details](docs/memory-slim.md) |
| `lingdawork memory slim --all` | Sequentially maintain all eligible running agents, with per-agent progress; stops on the first failure. |
| `lingdawork update` | Check for and install updates |

In signed-in dashboard or local CLI chat, `/memory slim` explains maintenance for the current agent;
`/memory slim --all` lists your eligible agents. Add `--confirm` to start after reviewing the impact.
Use `/memory status` for progress/results. Chat stays available until maintenance is confirmed and begins.
External IM maintenance requires verified sender permissions and is not enabled yet.

Full reference: **[docs/cli.md](docs/cli.md)**.

## 🖥️ Web dashboard

After `lingdawork run`, open **http://127.0.0.1:8088**.

<p align="center">
  <img src="docs/assets/readme-chat.png" alt="LingDaWork Web Dashboard" width="800" />
  <br /><sub>Screenshot from LingDaWork 0.1.0 running locally. Model providers are configured in the admin console.</sub>
</p>

- **Chat** — real-time conversation with experts and teams
- **Cloud** — Tencent CVM fleet overview, instance metrics, and a resident ops expert
- **Experts** — create experts, pick templates / MBTI personas, share or publish experts, configure providers
- **AgentTeams** *(Beta)* — coordinator + member experts for multi-step work
- **Connectors** — OAuth apps and MCP gateways
- **Channels** — IM platform setup
- **Cron** — visual cron job management
- **Knowledge base** — manage document corpora, semantic retrieval, and in-deployment sharing
- **Plugins** — install, enable, and configure plugins
- **Remote desktop** — live screen and input from the dashboard
- **ACP** — configure outbound coding-agent runners
- **Settings** — users, security, TLS, system
- **Themes** — one frontend for the deployment; **Application Settings → Themes** ([docs/themes.md](docs/themes.md))

Interactive API docs: **http://127.0.0.1:8088/api/docs** (disabled by default — enable by setting `"enable_api_docs": true` in `config.json`)

## 📁 Data directory

```
~/.lingdawork/                  ← install & data root
├── config.json                 # process config (optional database section)
├── lingdawork.db               # SQLite — users, agents, channels, cron, …
├── secrets/                    # JWT secret, channel tokens
├── themes/<id>/                # custom frontends (theme.json + static entry)
├── agents/<agent_id>/          # per-agent workspace (SOUL.md, skills, …)
├── security/tool_guard/        # shell command allow/deny rules
├── logs/                       # runtime logs
├── venv/                       # uv-managed Python (installer layout)
└── bin/lingdawork              # PATH wrapper → venv/bin/lingdawork
```

The control plane can also use PostgreSQL — set `database` in `config.json`, or `LINGDAWORK_DATABASE_*` / the first-run wizard. With PostgreSQL, agent memory reuses the same DSN by default (per-agent schema); to keep file-based memory, set `"memory": { "backend": { "type": "sqlite" } }` in the agent config. See [docs/configuration.md](docs/configuration.md) and [docs/adr/002-database-backends.md](docs/adr/002-database-backends.md).

See [docs/configuration.md](docs/configuration.md) for env vars and `config.json`. Hosts that cannot reach the public catalog can run a private plugin and expert market; the HTTP contract is in [docs/private-market.md](docs/private-market.md). A private SkillHub-compatible skill market is [docs/skill-market.md](docs/skill-market.md) (`SKILL_MARKET_ORIGIN`).

## 🏗️ Architecture

```
LingDaWorkServer
 ├─ DatabasePool            SQLite (WAL) or PostgreSQL
 ├─ SharedServices       DI root — every repo + config
 ├─ ExpertCatalog        scans agents/experts/library/ at boot
 ├─ UserManager
 │   └─ HarnessAgentManager (per user)
 │       └─ AgentRuntime (per agent)
 │           ├─ HarnessAgent      Agent runtime (octop-harness)
 │           ├─ HarnessProcessor  IM / UI / cron entry point
 │           ├─ ChannelManager    IM connections (octop-gateway)
 │           └─ CronManager       APScheduler
 └─ FastAPI app (uvicorn)
```

Single process. Restart rebuilds state from the control-plane database (local SQLite by default; PostgreSQL optional).

See [docs/architecture.md](docs/architecture.md), [docs/adr/001-single-process-model.md](docs/adr/001-single-process-model.md), and [docs/adr/002-database-backends.md](docs/adr/002-database-backends.md).

## 📁 Project layout

```
src/lingdawork/
  config.py    env-var config
  launch.py    LingDaWorkServer boot + uvicorn
  infra/       business core (agents, gateway, cron, db, users, …)
  api/         HTTP layer — FastAPI app, routers, JWT, SSE
  cli/         CLI layer — Click commands
  dashboard/   built React SPA (wheel artifact)

dashboard/     frontend source (Vite) — edit here, run make build-frontend

deploy/        Docker (deploy/docker) and the Kubernetes Helm chart (deploy/helm/lingdawork)
tests/         unit/ + integration/
```

## 🛠️ Development

**Prerequisites:** Python 3.12+, Node 18+, [uv](https://docs.astral.sh/uv/)

```bash
# Backend
make install          # pip install -e ".[dev]"
make all              # format-all + lint + typecheck + test (ship bar)

# Frontend (separate terminal)
make dev-frontend     # Vite dev server on :5173 (override with VITE_DEV_PORT)
make build-frontend   # production build → src/lingdawork/dashboard/
cd dashboard && npx tsc -b
```

Individual targets: `make test`, `make lint`, `make typecheck`, `make format`.

## 🔒 Security & privacy

- **Local-first**: Config, chats, workspaces, and credentials live under `~/.lingdawork/` on your machine.
- **Multi-user isolation**: JWT auth with per-user agents and workspaces.
- **PII redaction & tool approval**: sensitive data is redacted before it leaves the workspace, and risky tools or shell commands require explicit approval under the guardrail rules.
- **Tool guardrails**: User-editable shell command rules under `~/.lingdawork/security/tool_guard/`.
- **No vendor lock-in**: Swap LLM providers, storage backends, and channels without rewriting agents.

## 🤝 Contributing

Contributions are welcome:

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Run `make all` (backend) or `make check-all` (full stack) before submitting
4. Open a Pull Request

See [CONTRIBUTING.md](CONTRIBUTING.md) for the full guide. Security issues: [SECURITY.md](SECURITY.md).

Module boundaries and coding conventions: [AGENTS.md](AGENTS.md).

## 📋 Changelog

See [CHANGELOG.md](CHANGELOG.md) for release history.

## 🔗 Related projects

### Official projects

| Project | Description |
|---------|-------------|
| [Octop Harness](https://github.com/TencentCloud/octop-harness) | Agent runtime — model routing, tools, skills, checkpointing |
| [Octop Gateway](https://github.com/TencentCloud/octop-gateway) | Multi-platform IM channel bridge |
| [Octop Memory](https://github.com/TencentCloud/octop-memory) | Hierarchical recall and FTS search |
| [Octop Browser](https://github.com/TencentCloud/octop-browser) | CDP browser automation with persistent profiles |
| [LingDaWork Pet](https://github.com/jubaoliang/LingDaWorkPet) | A desktop pet for LingDaWork |
| [LingDaWork Marketplace](https://github.com/jubaoliang/LingDaWorkMarketplace) | Marketplace for LingDaWork |
| [LingDaWorkBot](https://github.com/jubaoliang/LingDaWorkBot) | Mobile app for interacting with LingDaWork on iOS and Android |

### Community projects

| Project | Description |
|---------|-------------|
| [LingDaWorkLink](https://github.com/DingXiaoWu0512/LingDaWorkLink) | Community HarmonyOS client — ArkTS app with streaming chat, workspace, memory |

## 💬 Community

- **Discord** — join the English-speaking community: [discord.gg/QnWdhJxq9h](https://discord.gg/QnWdhJxq9h)

### WeChat Official Account

Follow **林正深研** (the official LingDaWork content account) for releases, self-hosting guides and support.

<p align="center">
  <img src="docs/assets/wechat-lingdawork.png" alt="WeChat official account: 林正深研" width="480" />
</p>

> Report problems via [Issues](https://github.com/lingdawork/LingDaWork/issues).

## 📄 License

This project is licensed under the [MIT License](LICENSE).

## ✨ Contributors

Thanks to all contributors:

<a href="https://github.com/lingdawork/LingDaWork/graphs/contributors">
  <img src="https://contrib.rocks/image?repo=lingdawork/LingDaWork" />
</a>
