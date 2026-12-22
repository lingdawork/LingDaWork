> [!IMPORTANT]
> **本仓库已停止开发，仅作存档。主仓已迁至 [github.com/lingdawork/LingDaWork](https://github.com/lingdawork/LingDaWork)。**
> 安装、升级与发布请以新仓为准；本页中的 Gitee 与 `ghcr.io/lingda-ai` 地址均为历史地址。

<p align="center">
  <img src="docs/assets/readme-banner-zh.png" alt="LingDaWork Banner" width="600" />
</p>

<p align="center">
  <strong>支持多用户、多 Agent 的自托管 AI 助手 — 更聪明，更懂你。</strong>
</p>

<p align="center">
  <a href="https://www.python.org/downloads/"><img alt="Python 3.12+" src="https://img.shields.io/badge/python-3.12%2B-blue?logo=python&logoColor=white" /></a>
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-green" /></a>
  <a href="releases"><img alt="Version" src="https://img.shields.io/badge/version-0.1.0-orange" /></a>
  <a href="https://github.com/astral-sh/ruff"><img alt="Code Style: Ruff" src="https://img.shields.io/badge/code%20style-ruff-000000?logo=ruff&logoColor=white" /></a>
</p>

<p align="center">
  <a href="#-亮点">亮点</a> ·
  <a href="#-概述">概述</a> ·
  <a href="#-核心技术">核心技术</a> ·
  <a href="#-功能特性">功能特性</a> ·
  <a href="#-规划">规划</a> ·
  <a href="#-快速开始">快速开始</a> ·
  <a href="#-目录">目录</a>
</p>

<p align="center">
  <a href="README.md">English</a> · <b>中文</b>
</p>

---

**LingDaWork** 是一个开源、自托管的 AI 助手。它不仅是工具，更是可并行运作的数字生命体。通过多 Agent 架构，它为团队、家庭和个人构建了既独立又协作的智能环境。并且这一切都运行在你的机器上——完全自托管的设计让隐私不再是妥协，而单进程启动的便捷性，则让强大的 Web 控制台、CLI 与 IM 集成触手可及。

借助飞书、钉钉、QQ、微信、企业微信或 HTTP/SSE/WebSocket API 与任意 Agent 对话；通过**专家库**一键创建专业角色，通过 **Connector**（OAuth + MCP）接入外部服务，通过 **ACP** 与 IDE / 终端 AI 工具双向协作。

> **衍生说明**：LingDaWork 由个人开发者项目 **LingDa** 基于腾讯云开源项目 [Octop](https://github.com/TencentCloud/Octop)（MIT License）二次开发，保留原始版权声明（见 [LICENSE](LICENSE) 与 [NOTICE](NOTICE)）。Agent 运行时继续复用上游库 octop-harness / octop-memory / octop-gateway / octop-browser。

## ✨ 亮点

| | 特性 | 说明 |
|---|------|------|
| 👥 | **多用户多 Agent 专家团** | 一人管理，全家共用；内置专家库与专家市场，按场景切换专业角色 |
| 🤝 | **云端协作** | 将本机 LingDaWork 连接到另一实例，可浏览对端专家并跨实例对话；对话记录保留在专家所在侧 |
| 🎭 | **MBTI 人格** | 16 种人格模板与互动测试，为每个 Agent 赋予鲜明性格 |
| 🎯 | **AgentTeams** *（Beta）* | 协调者调度多位专家协作完成多步骤任务；[详见](docs/expert-teams.md) |
| 🔒 | **更安全** | JWT 多用户隔离、工具审批、Shell 命令防护与敏感信息脱敏，数据留在本地 |
| 🔌 | **Connector 拓展体系** | 内置 OAuth / MCP 连接器（腾讯文档、腾讯会议、Notion、滴答清单、飞书等），可接入自定义 MCP — [支持的连接器](docs/connectors.md) |
| 💾 | **可插拔工作区后端** | 本地目录、Docker 沙箱、PostgreSQL 或 COS/S3 存放 Agent 文件 — 与控制面数据库分离 |
| 🧠 | **可迁移记忆系统** | 基于 [Octop Memory](https://github.com/TencentCloud/octop-memory)，记忆随工作区迁移 |
| 📚 | **知识库** | 基于文档的 RAG 检索；支持同实例共享语料，让回答锚定私有知识 |
| 🧩 | **插件** | 支持第三方插件扩展；内置插件随安装注入，按需一键启用 |
| ↔️ | **ACP 双向集成** | `lingdawork acp` 增强 IDE 与终端 AI；对话中委派 OpenCode / Claude Code 等 |
| 💻 | **终端 AI+** | 浏览器内交互式 Shell，AI 辅助命令执行与排障 |
| 🌐 | **浏览器 AI+** | 基于 Chromium 的无头浏览器会话，支持网页自动化、截图与远程操控 |
| 🖥️ | **远程桌面** | 控制台内实时看屏与键鼠操控，跨 Linux / Windows / macOS；适合远程办公、GUI 软件操作，无图形 Linux 可一键搭建隔离桌面 |
| 🪟 | **桌面客户端** | Windows / macOS / Linux 原生应用，另有飞牛（FnOS）安装包，可与 Web 控制台并行使用 |
| 🏠 | **可自托管** | 一条 `lingdawork run` 即可运行控制台、CLI、IM 通道与定时任务，数据存于 `~/.lingdawork/` |

## 📌 概述

LingDaWork 是面向家庭与小团队的自托管 AI 助手平台。单进程同时提供 Web 控制台、CLI、IM 通道（飞书、钉钉、QQ、微信、企业微信、Telegram、Discord、Slack、WhatsApp 等）与定时任务，共享 `~/.lingdawork/` 下的控制面数据库（默认 SQLite；可选 PostgreSQL）。

> LingDaWork 的设计目标：让每一次对话、工作区与凭据都留在你自己的机器上，同时为每个用户配备一组可按场景切换的专业 Agent。

<details>
<summary>🐾 你能用 LingDaWork 做什么</summary>

- **个人助理** — 让专属 Agent 帮你写周报、整理资料、定日程，记忆随工作区长期保留。
- **家庭共享** — 一个管理员账号，全家共用；按成员分配不同 Agent 与专家角色，也可共享专家与知识库。
- **团队助手** — AgentTeams 或多 Agent 并行协作，对接飞书 / 钉钉 / 企业微信 / 微信，把任务自动分发到群里。
- **开发者增效** — 通过 ACP 把编码任务委派给 OpenCode / Claude Code，或在终端用 AI 辅助排障。
- **网页自动化** — 用浏览器 AI+ 与远程桌面自动填表、截图、操作 GUI 软件。
- **定时任务** — 用自然语言配置 Cron，让 Agent 每天按时推送或执行任务。

</details>



## 🧠 核心技术

| 层级 | 技术 |
|------|------|
| **语言** | Python 3.12+ |
| **Web 框架** | FastAPI + uvicorn |
| **Agent 运行时** | [Octop Harness](https://github.com/TencentCloud/octop-harness) |
| **IM 桥接** | [Octop Gateway](https://github.com/TencentCloud/octop-gateway) |
| **控制平面数据库** | SQLite (WAL，默认) 或 PostgreSQL（可选） |
| **前端** | React 18 + TypeScript + Vite + Ant Design |
| **调度** | APScheduler |
| **ACP** | agent-client-protocol |
| **构建 / 质量** | hatchling · ruff · mypy · pytest |

LingDaWork 基于一系列 Octop Harness 工程实践构建——它将这些专注的运行时组合进同一个进程：

- **[Octop Harness](https://github.com/TencentCloud/octop-harness)** — Agent 运行时：模型路由、工具、技能与对话检查点。
- **[Octop Gateway](https://github.com/TencentCloud/octop-gateway)** — 多平台 IM 通道桥接，将各类入站消息归一为统一的处理管线。
- **[Octop Memory](https://github.com/TencentCloud/octop-memory)** — 分层记忆与全文检索，让 Agent 的记忆随工作区一同迁移。
- **[Octop Browser](https://github.com/TencentCloud/octop-browser)** — 基于 CDP 的浏览器自动化，支持持久化配置，用于网页类任务。

LingDaWork 不依赖外部消息队列或中间件，而是通过进程内的 `HarnessProcessor` 统一路由所有入口——Web UI、IM 与定时任务。最终呈现为一个可重启恢复的单进程：启动时整个状态都从控制面数据库重建（默认 `~/.lingdawork/lingdawork.db`，亦可配置 PostgreSQL）。

## 🤔 功能特性

### 服务器与认证
- 多用户 JWT 认证，支持管理员角色
- 首次运行向导（`lingdawork init`）
- 交互式 API 文档：`/api/docs`（默认关闭 — 在 `config.json` 中设置 `"enable_api_docs": true` 开启）
- 可选 Prometheus 指标：`GET /api/metrics`，设置 `LINGDAWORK_METRICS_TOKEN` 后启用 Bearer 鉴权

### 专家
- 每位用户可创建多个专家；各自拥有独立工作区、供应商、通道和定时任务
- 16 种 MBTI 人格模板 + 自定义系统提示词
- 启动时扫描专家库（`infra/agents/experts/library/`）；支持专家市场与同实例专家共享
- **AgentTeams** *（Beta）* — 协调者 + 成员专家协作完成多步骤任务（[docs/expert-teams.md](docs/expert-teams.md)）
- 工作区后端（专家文件）：本地磁盘、Docker 沙箱、PostgreSQL、COS/S3 及其他远程存储 — 与控制面数据库分离

### 通道与自动化
- IM 通道：飞书、钉钉、QQ、微信、企业微信、Telegram、Discord、Slack、WhatsApp 等
- 主动定时任务，支持自然语言和斜杠命令触发
- Web UI、IM、定时任务共用同一套消息处理链路

### 使用入口
- **Web 控制台** — 对话、专家 / 团队、连接器、通道、定时任务、知识库、插件、设置
- **桌面客户端** — Windows / macOS / Linux 原生应用；飞牛（FnOS）安装包
- **CLI** — `lingdawork run`、`lingdawork chats`、`lingdawork acp`、管理命令
- **HTTP/SSE/WebSocket API** — 完整的程序化访问能力
- **远程桌面** — 在控制台操控本机桌面会话

### 主题

主题替换的是整套控制台，Web 和桌面客户端共用，对所有用户生效。管理员把目录或 ZIP 装到 `~/.lingdawork/themes/`，在 **应用设置 → 主题** 里切换。内置 id 是 `default`。配置的主题缺失或不兼容时不会退回默认主题，而是保留配置并显示错误页。

开发说明：**[docs/THEME_DEVELOPMENT.md](docs/THEME_DEVELOPMENT.md)**（English: [docs/themes.md](docs/themes.md)）。

### 知识库与插件
- **知识库** — 基于文档的 RAG 检索；支持同实例内共享语料
- **插件** — 安装并管理第三方插件（`lingdawork plugin`）；内置插件随安装注入，按需在控制台一键启用

### ACP（Agent Client Protocol）

LingDaWork 支持两个方向的 ACP 集成：

1. **入站** — 外部工具使用**你的** LingDaWork Agent
   ```bash
   lingdawork acp --agent main   # 为 Zed、OpenCode 等提供 stdio ACP 服务
   ```

2. **出站** — LingDaWork 委派给外部编程 Agent
   - 控制台 → **ACP**（`/acp`）：配置 Runner（按用户全局）
   - 为 Agent 启用 **acp_runner** 后，在对话中委派任务

内置出站 Runner 包括 OpenCode、CodeBuddy、Claude Code 和 Codex。

完整配置：**[docs/acp.md](docs/acp.md)**。

## 🧭 规划

以下是我们的中长期规划：

**已完成**
- [x] **资源共享池** — 构建技能 / 子智能体共享池，用户在创建专家时可直接取用，无需从零搭建。
- [x] **专家共享** — 支持用户将自有专家共享给其他用户使用，沉淀优秀配置、避免重复造轮子。
- [x] **PC 端客户端** — 0.1.0 已提供 Windows / macOS / Linux 未签名安装包；构建流水线已支持配置证书后的代码签名与 macOS 公证。
- [~] **插件市场** — 插件安装与更新机制已具备；公共插件市场仍在规划中。

**进行中**
- [ ] **AgentTeams** *（Beta）* — 支持协调者自主调度、编排多位专家，协同完成复杂多步骤任务。
- [ ] **移动端客户端** *（内测中）* — 原生移动端应用，目前处于内部测试阶段。
- [ ] **Managed Agents** *（Beta）* — 已通过托管专家落地，进入 Beta：平台托管 Agent 生命周期（开通、伸缩与运维），无需自行维护完整自托管栈。
- [ ] **云边端一体** *（内测中）* — 云端大脑管控本地手脚：本地运行 LingDaWork 作为执行端，由云端统一调度与管控。

**规划中**
- [ ] **浏览器与终端能力补全** — 增强浏览器技能*录制*（把操作流程录制为可复用技能），并完善终端 AI 助手能力。
- [ ] **自进化能力** — 将日常对话自动沉淀为技能，让助手随使用不断成长。
- [ ] **Project** — 以项目为边界组织 Agent、文件与会话，围绕同一目标协作。
- [ ] **对话式控制面** — 完善 LingDaWork 自身 Skill，让对话即可覆盖当前控制台的完整能力：创建专家、配置通道、管理知识库，并支持开发插件。

规划会随社区发展动态调整，以上仅供参考。

## 🚀 快速开始

### 环境要求

- Linux / macOS / Windows
- Python 3.12+；推荐使用 [uv](https://docs.astral.sh/uv/) 管理虚拟环境
- 现代多核 CPU，并预留数 GB 内存供进程与模型/Embedding 缓存使用；磁盘需容纳数据库、Agent 工作区与文档语料

### 1. 安装

**方式 A：从 GitHub Release 安装（推荐）**

1. 打开 [v0.1.0 Release](https://github.com/lingdawork/LingDaWork/releases/tag/v0.1.0)，下载 `lingdawork-0.1.0-py3-none-any.whl` 与 `SHA256SUMS.txt`。
2. 核对 SHA256（可选但建议）：

```bash
sha256sum lingdawork-0.1.0-py3-none-any.whl
# 与 SHA256SUMS.txt 中对应值比对
```

3. 创建虚拟环境并安装：

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install lingdawork-0.1.0-py3-none-any.whl
lingdawork --version
```

**方式 B：从源码运行**

```bash
git clone https://github.com/lingdawork/LingDaWork.git
cd LingDaWork
uv sync
uv run lingdawork --version
```

**桌面客户端**：0.1.0 已在 [GitHub Release](https://github.com/lingdawork/LingDaWork/releases/tag/v0.1.0) 提供 macOS（arm64 / x64，dmg + zip）、Windows（arm64 / x64，exe）、Linux（arm64 / x64，deb / rpm）以及 6 个 portable zip。安装包**未签名、未公证**，macOS Gatekeeper 与 Windows SmartScreen 会拦截，需手动允许；校验值见 `SHA256SUMS-desktop.txt`。

> Python 制品与桌面安装包都在同一个 Release 页面，校验值见 `SHA256SUMS.txt` 与 `SHA256SUMS-desktop.txt`。

### 2. 初始化

```bash
lingdawork init
```

交互式向导会在 `~/.lingdawork/` 下创建 SQLite 数据库、JWT 密钥，并引导你设置首个管理员账号。

### 3. 启动

```bash
# 前台运行（API + Web 控制台）
lingdawork run

# 自定义主机与端口
lingdawork run --host 0.0.0.0 --port 8088

# 注册为系统服务（systemd / launchd / Windows 服务）
lingdawork service start
```

打开 **http://127.0.0.1:8088**。Docker 若设置了合格的 `LINGDAWORK_DEFAULT_PASSWORD`，首次启动会创建管理员（凭据写入 `/data/.lingdawork/credential.txt`）；未设置或密码不合格则打开设置向导（向导口令在 `/data/.lingdawork/lingdawork-login.txt`）。交互式 `lingdawork init` / 设置向导会让你自行设置密码（至少 8 位，且同时包含字母和数字）。

### Docker（推荐用于生产部署）

生产升级、备份、回滚和故障排查见 **[docs/OPERATIONS.md](docs/OPERATIONS.md)**。

**直接拉取社区镜像（最快）**

```bash
docker run -d --name lingdawork \
  -p 8088:8088 \
  --shm-size=1g \
  -v lingdawork-data:/data/.lingdawork \
  -e HOME=/data \
  -e LINGDAWORK_DEFAULT_PASSWORD="<自定义强密码，留空则进入设置向导>" \
  ghcr.io/lingdawork/lingdawork:0.1.0-lite
```

已发布镜像是多架构 OCI index（`linux/amd64`、`linux/arm64`），CI 对两种架构都做启动与健康检查，并附带 SBOM 与 GitHub 构建来源证明。`-lite` 镜像体积更小；不包含远程桌面、Chromium 浏览器、本地向量与 OCR 模型。需要这些能力时直接使用已发布的 `ghcr.io/lingdawork/lingdawork:0.1.0-full`（或 `:full`），也可以本地构建 `full` 变体。

```bash
# 或从源码构建并启动
docker compose -f deploy/docker/docker-compose.yml up -d

# 官方 GHCR 拉取失败时用国内源（不本地构建）
docker compose -f deploy/docker/docker-compose.cn.yml up -d

# 或手动构建
bash deploy/docker/docker_build.sh
docker run -d \
  -p 8088:8088 \
  -v lingdawork-data:/data/.lingdawork \
  -e HOME=/data \
  -e LINGDAWORK_DEFAULT_PASSWORD="<自定义强密码，留空则进入设置向导>" \
  lingdawork:latest
```

打开 `http://localhost:8088`。`LINGDAWORK_DEFAULT_PASSWORD` 合格时首次启动会创建管理员，并把凭据写入 `/data/.lingdawork/credential.txt`。未设置或密码被策略拒绝时不自动建账号，打开页面走设置向导（向导口令在 `/data/.lingdawork/lingdawork-login.txt`）。可通过 `LINGDAWORK_ADMIN_USERNAME` 覆盖用户名。

共用 PostgreSQL、多副本的 Kubernetes 安装说明在 [deploy/helm/lingdawork/README_CN.md](deploy/helm/lingdawork/README_CN.md)。安装地址是 `oci://ghcr.io/lingdawork/lingdawork/charts/lingdawork`。

> **密码策略：** 至少 8 位，且同时包含字母和数字。

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `LINGDAWORK_PORT` | `8088` | HTTP 监听端口 |
| `LINGDAWORK_DEFAULT_PASSWORD` | _(未设置)_ | 首次运行管理员密码（Docker 引导）。合格则建账号；未设置或不合格则走设置向导 |
| `LINGDAWORK_ADMIN_USERNAME` | `admin` | 首次运行管理员用户名 |
| `LINGDAWORK_DATA` | `~/.lingdawork` | 宿主机数据目录（compose 挂载）。不设置则仍挂当前用户的 `~/.lingdawork`，升级不用改配置、不用迁数据 |

完整变量列表见 [`.env.example`](.env.example)。

### 云端部署

任意支持 Docker / Python 3.12 的云主机均可部署：使用 `deploy/docker/docker-compose.yml`，或按 [部署指南](deploy/README_CN.md) 配置 systemd / Kubernetes。

## 📑 目录

- [亮点](#-亮点)
- [概述](#-概述)
- [核心技术](#-核心技术)
- [功能特性](#-功能特性)
- [规划](#-规划)
- [快速开始](#-快速开始)
- **部署与使用**
  - [安装方式](#-安装方式)
  - [配置](#️-配置)
  - [CLI 参考](#-cli-参考)
  - [Web 控制台](#️-web-控制台)
  - [数据目录](#-数据目录)
- **架构与开发**
  - [架构](#️-架构)
  - [项目结构](#-项目结构)
  - [开发](#️-开发)
- **项目信息**
  - [安全与隐私](#-安全与隐私)
  - [参与贡献](#-参与贡献)
  - [更新日志](#-更新日志)
  - [相关项目](#-相关项目)
  - [社区](#-社区)
  - [许可证](#-许可证)

## 📦 安装方式

| 方式 | 平台 | 说明 |
|------|------|------|
| 远程一键安装 | macOS / Linux | `curl -fsSL https://gitee.com/linzhengtong/LingDaWork-Community/raw/main/scripts/install.sh \| bash` |
| 远程一键安装 | Windows | `irm https://gitee.com/linzhengtong/LingDaWork-Community/raw/main/scripts/install.ps1 \| iex` 或 `install.bat` |
| 本地脚本 | macOS / Linux | `bash scripts/install.sh` |
| 本地脚本 | Windows | `scripts\install.bat` 或 `install.ps1` |
| PyPI（待发布） | 全平台 | 当前从 GitHub Release 下载 wheel 安装；发布后使用 `pip install lingdawork`（可选 extras 如 `local-embedding`） |
| Docker | 全平台 | `deploy/docker/docker-compose.yml`；国内镜像 `deploy/docker/docker-compose.cn.yml` |

所有安装脚本均在 `~/.lingdawork/venv` 创建隔离环境，并通过 `~/.lingdawork/bin/lingdawork` 包装 CLI，不会影响系统 Python。

### 升级

`lingdawork update` 只替换 wheel / 二进制，你的 `~/.lingdawork/` 数据库、工作区、密钥与 `config.json` 均会保留：

```bash
lingdawork update          # 获取并安装最新版 LingDaWork，若已注册系统服务则自动重启
```

数据库结构会在下次启动时自动迁移；仅当设置向导提示需要迁移时才运行 `lingdawork init`。跨版本升级前请务必先备份（`lingdawork backup`）。

## ⚙️ 配置

所有运行时数据存放在 `~/.lingdawork/`。可通过 CLI 管理，也可直接编辑文件。

```bash
# LLM 供应商与模型
lingdawork models
lingdawork provider list

# IM 通道
lingdawork channel list
lingdawork channel install

# Skill（按 Agent）
lingdawork skills list --agent main

# 定时任务
lingdawork cron list
lingdawork cron create --help

# 用户（管理员）
lingdawork user list
```

### 支持的 LLM 供应商

OpenAI 兼容 API、DashScope（千问）、Ollama 等预设 — 在控制台或通过 `lingdawork provider` 按 Agent 配置。

### 支持的通道

| 通道 | 所需凭证 |
|------|----------|
| **飞书** | App ID、App Secret |
| **钉钉** | App Key、App Secret |
| **QQ** | Bot AppID、Token |
| **微信** | 扫码绑定 / 账号凭证；见 [CLI](docs/cli.md) |
| **企业微信** | Corp ID、Agent Secret |
| **Web 控制台** | 默认启用 |

其他通道类型（如元宝、小艺、MQTT 等）可通过网关接入 — 详见控制台或 CLI 的通道配置。

### 支持的连接器

内置 OAuth / MCP 连接器包括腾讯文档、腾讯会议、Notion、滴答清单、OpenAlex、飞书 CLI、企业微信 CLI、Agent Mail、Obsidian、WeKnora、Dify 等。名称与描述支持中英双语。

完整目录、鉴权类型与 MCP 模式见 **[docs/connectors.md](docs/connectors.md)**。也可在控制台添加自定义 MCP。

## 📖 CLI 参考

| 命令 | 说明 |
|------|------|
| `lingdawork init` | 初始化 `~/.lingdawork/`（数据库、管理员、JWT 密钥） |
| `lingdawork run` | 前台启动 LingDaWork |
| `lingdawork service start` | 安装并启动系统服务 |
| `lingdawork service stop` | 停止系统服务 |
| `lingdawork agent` | 创建、列出、启停 Agent |
| `lingdawork channel` | 安装与管理 IM 通道 |
| `lingdawork chats` | REPL 与会话管理 |
| `lingdawork acp` | 为 IDE 提供 stdio ACP 服务 |
| `lingdawork cron` | 管理定时任务 |
| `lingdawork models` | 供应商预设与模型解析 |
| `lingdawork skills` | 按 Agent 启用/禁用 Skill |
| `lingdawork plugin` | 安装并管理第三方插件 |
| `lingdawork backup` | 导出 / 恢复备份 |
| `lingdawork migrate` | 把 OpenClaw 或 Hermes Agent 的配置迁移到一个专家 |
| `lingdawork clean` | 清理 CLI 状态或清空 `~/.lingdawork/` |
| `lingdawork memory list` | 列出可参与记忆维护的运行中 Agent；不改动数据库。 |
| `lingdawork memory slim [--agent ID]` | 通过运行中的宿主备份并精简 SQLite 记忆；使用指定 Agent 或按提示选择。在终端与控制台显示进度。[详情](docs/memory-slim.md) |
| `lingdawork memory slim --all` | 依次维护所有符合条件的运行中 Agent，逐个显示进度；首个失败即停止。 |
| `lingdawork update` | 检查并安装更新 |

在已登录的 Web 控制台或本地 CLI 聊天中，`/memory slim` 会说明当前 Agent 的维护方式；
`/memory slim --all` 列出符合条件的 Agent。审阅影响后加 `--confirm` 开始维护。
使用 `/memory status` 查看进度/结果。维护确认并开始之前，聊天始终可用。
外部 IM 的记忆维护需要已验证的发送者权限，暂未开放。

完整参考：**[docs/cli.md](docs/cli.md)**。

## 🖥️ Web 控制台

`lingdawork run` 启动后访问 **http://127.0.0.1:8088**。

<p align="center">
  <img src="docs/assets/readme-chat-zh.png" alt="LingDaWork Web 控制台" width="800" />
  <br /><sub>截图来自 LingDaWork 0.1.0 本地实际运行；模型供应商在管理控制台配置。</sub>
</p>

- **对话** — 与专家 / 团队实时聊天
- **专家** — 创建专家、选择专家库 / MBTI、共享或发布专家、配置供应商
- **AgentTeams** *（Beta）* — 协调者 + 成员专家协作多步骤任务
- **Connector** — OAuth 应用与 MCP 网关
- **通道** — IM 平台配置
- **定时任务** — 可视化 Cron 管理
- **知识库** — 管理文档语料、语义检索与同实例共享
- **插件** — 安装、启用与配置插件
- **远程桌面** — 控制台内实时看屏与键鼠操控
- **ACP** — 配置出站编程 Agent Runner
- **设置** — 用户、安全、TLS、系统
- **主题** — 整站一套前端；**应用设置 → 主题**（[docs/THEME_DEVELOPMENT.md](docs/THEME_DEVELOPMENT.md)）

交互式 API 文档：**http://127.0.0.1:8088/api/docs**（默认关闭 — 在 `config.json` 中设置 `"enable_api_docs": true` 开启）

## 📁 数据目录

```
~/.lingdawork/                  ← 安装与数据根目录
├── config.json                 # 进程配置（含可选 database 段）
├── lingdawork.db               # 默认 SQLite 控制面（用户、Agent、通道、定时任务 …）
├── secrets/                    # JWT 密钥、通道 Token
├── themes/<id>/                # 自定义前端（theme.json 与静态入口）
├── agents/<agent_id>/          # 各 Agent 工作区（SOUL.md、skills …）
├── security/tool_guard/        # Shell 命令允许/拒绝规则
├── logs/                       # 运行日志
├── venv/                       # uv 管理的 Python（安装脚本布局）
└── bin/lingdawork              # PATH 包装脚本 → venv/bin/lingdawork
```

控制面也可改用 PostgreSQL（`config.json` → `database`，或 `LINGDAWORK_DATABASE_*` / 首次设置向导）。控制面为 PostgreSQL 时，Agent 记忆**默认复用同一 DSN**（per-agent schema）；若需继续用文件记忆，在 agent 配置里设 `"memory": { "backend": { "type": "sqlite" } }`。详见 [docs/configuration.md](docs/configuration.md) 与 [docs/adr/002-database-backends.md](docs/adr/002-database-backends.md)。

环境变量与 `config.json` 详见 [docs/configuration.md](docs/configuration.md)。访问不了公网时，可按 [docs/private-market.md](docs/private-market.md) 在内网自建插件市场和专家市场，按 [docs/skill-market.md](docs/skill-market.md) 自建技能市场（`SKILL_MARKET_ORIGIN`）。

## 🏗️ 架构

```
LingDaWorkServer
 ├─ DatabasePool         SQLite (WAL) 或 PostgreSQL
 ├─ SharedServices       依赖注入根 — 所有 repo 与配置
 ├─ ExpertCatalog        启动时扫描 agents/experts/library/
 ├─ UserManager
 │   └─ HarnessAgentManager（按用户）
 │       └─ AgentRuntime（按 Agent）
 │           ├─ HarnessAgent      Agent 运行时（octop-harness）
 │           ├─ HarnessProcessor  IM / UI / 定时任务入口
 │           ├─ ChannelManager    IM 连接（octop-gateway）
 │           └─ CronManager       APScheduler
 └─ FastAPI app (uvicorn)
```

单进程架构。重启后从控制面数据库重建状态（默认本地 SQLite；可选 PostgreSQL）。

详见 [docs/architecture.md](docs/architecture.md)、[docs/adr/001-single-process-model.md](docs/adr/001-single-process-model.md) 与 [docs/adr/002-database-backends.md](docs/adr/002-database-backends.md)。

## 📁 项目结构

```
src/lingdawork/
  config.py    环境变量配置
  launch.py    LingDaWorkServer 启动 + uvicorn
  infra/       业务核心（agents、gateway、cron、db、users …）
  api/         HTTP 层 — FastAPI 路由、JWT、SSE
  cli/         CLI 层 — Click 命令
  dashboard/   构建后的 React SPA（wheel 产物）

dashboard/     前端源码（Vite）— 在此编辑，运行 make build-frontend

deploy/        Docker（deploy/docker）与 Kubernetes Helm chart（deploy/helm/lingdawork）
tests/         unit/ + integration/
```

## 🛠️ 开发

**前置条件：** Python 3.12+、Node 18+、[uv](https://docs.astral.sh/uv/)

```bash
# 后端
make install          # pip install -e ".[dev]"
make all              # format-all + lint + typecheck + test（发布门槛）

# 前端（另开终端）
make dev-frontend     # Vite 开发服务器 :5173
make build-frontend   # 生产构建 → src/lingdawork/dashboard/
cd dashboard && npx tsc -b
```

单独执行：`make test`、`make lint`、`make typecheck`、`make format`。


## 🔒 安全与隐私

- **本地优先**：配置、对话、工作区与凭证均存储在 `~/.lingdawork/`。
- **多用户隔离**：JWT 认证，按用户隔离 Agent 与工作区。
- **敏感信息脱敏与工具审批**：离开工作区前自动脱敏敏感数据；高风险工具或 Shell 命令需依据护栏规则显式审批。
- **工具护栏**：可在 `~/.lingdawork/security/tool_guard/` 编辑 Shell 命令规则。
- **无厂商锁定**：可自由切换 LLM 供应商、存储后端与 IM 通道。

## 🤝 参与贡献

欢迎贡献代码：

1. Fork 本仓库
2. 创建功能分支（`git checkout -b feature/amazing-feature`）
3. 提交前运行 `make all`（后端）或 `make check-all`（全栈）
4. 发起 Pull Request

完整指南见 [CONTRIBUTING.md](CONTRIBUTING.md)。安全问题见 [SECURITY.md](SECURITY.md)。

模块边界与编码规范见 [AGENTS.md](AGENTS.md)。

## 📋 更新日志

详见 [CHANGELOG.md](CHANGELOG.md)。

## 🔗 相关项目

### 官方项目

| 项目 | 描述 |
|------|------|
| [Octop Harness](https://github.com/TencentCloud/octop-harness) | Agent 运行时 — 模型路由、工具、Skill、检查点 |
| [Octop Gateway](https://github.com/TencentCloud/octop-gateway) | 多平台 IM 通道桥接 |
| [Octop Memory](https://github.com/TencentCloud/octop-memory) | 层级召回与全文搜索 |
| [Octop Browser](https://github.com/TencentCloud/octop-browser) | CDP 浏览器自动化，支持 profile 持久登录 |
| [LingDaWork Pet](https://github.com/jubaoliang/LingDaWorkPet) | LingDaWork 桌面宠物 |
| [LingDaWork Marketplace](https://github.com/jubaoliang/LingDaWorkMarketplace) | LingDaWork 项目市场 |
| [LingDaWorkBot](https://github.com/jubaoliang/LingDaWorkBot) | 面向 iOS 和 Android 的移动客户端，可随时与 LingDaWork 交互 |

### 社区项目

| 项目 | 描述 |
|------|------|
| [LingDaWorkLink](https://github.com/DingXiaoWu0512/LingDaWorkLink) | 社区鸿蒙原生客户端 — ArkTS 应用，支持流式对话、工作区、记忆 |

## 💬 社区

### 公众号

关注公众号 **林正深研**（LingDaWork 官方内容号），获取版本更新、自托管部署教程与服务信息。

<p align="center">
  <img src="docs/assets/wechat-lingdawork.png" alt="公众号：林正深研" width="480" />
</p>

> 问题反馈请提 [Issue](https://github.com/lingdawork/LingDaWork/issues)；也可以在公众号「林正深研」留言。

## 📄 许可证

本项目采用 [MIT License](LICENSE)。

## ✨ 贡献者

感谢所有贡献者：

<a href="https://github.com/lingdawork/LingDaWork/graphs/contributors">
  <img src="https://contrib.rocks/image?repo=lingdawork/LingDaWork" />
</a>
