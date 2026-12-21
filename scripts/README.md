# Scripts

在**仓库根目录**运行以下命令。

## 安装 LingDaWork（终端用户）

将 LingDaWork 安装到隔离虚拟环境 `~/.lingdawork/venv`，并创建 `~/.lingdawork/bin/lingdawork` 包装脚本加入 PATH。

### 远程一键安装（推荐）

| 平台 | 命令 |
|------|------|
| macOS / Linux | `curl -fsSL https://raw.githubusercontent.com/lingdawork/LingDaWork/main/scripts/install.sh \| bash` |
| Windows (PowerShell) | `irm https://raw.githubusercontent.com/lingdawork/LingDaWork/main/scripts/install.ps1 \| iex` |
| Windows (cmd) | 下载 [install.bat](https://raw.githubusercontent.com/lingdawork/LingDaWork/main/scripts/install.bat) 后运行，或使用下方本地脚本 |

> 安装脚本一律以本仓库 `scripts/` 为准，不依赖任何站点域名；域名可用后再换回短地址。

### 本地脚本（仓库内）

| 平台 | 命令 |
|------|------|
| macOS / Linux | `bash scripts/install.sh` |
| Windows (PowerShell) | `powershell -ExecutionPolicy Bypass -File scripts/install.ps1` |
| Windows (cmd) | `scripts\install.bat` |

### 常用选项

```bash
# 从 GitHub Release 安装最新版（默认）
bash scripts/install.sh

# 指定版本
bash scripts/install.sh --version 0.1.0

# PyPI 发布后，显式从 PyPI 安装
bash scripts/install.sh --from-pypi

# 安装可选附加组件（下载 Playwright Chromium）
bash scripts/install.sh --extras browser

# 从本地源码安装（开发/离线）
bash scripts/install.sh --from-source
bash scripts/install.sh --from-source /path/to/lingdawork

# 使用国内 PyPI 镜像加速依赖
bash scripts/install.sh --mirror https://mirrors.cloud.tencent.com/pypi/simple
```

Windows PowerShell 等价参数：`-Version`、`-FromRelease`、`-FromPypi`、`-FromSource`、`-SourceDir`、`-Extras`。

### 环境变量

| 变量 | 说明 |
|------|------|
| `LINGDAWORK_HOME` | 安装根目录，默认 `~/.lingdawork` |
| `LINGDAWORK_REPO` | `--from-source` 无本地目录时的 git 克隆地址 |
| `LINGDAWORK_PYPI_MIRROR` | PyPI 镜像（与 `--mirror` 等效） |
| `LINGDAWORK_RELEASE_VERSION` | Release 回退版本，默认脚本内置的 `0.1.0` |
| `LINGDAWORK_RELEASE_REPO` | Release 仓库地址，默认 `https://github.com/lingdawork/LingDaWork` |
| `LINGDAWORK_RELEASE_API` | GitHub latest-release API，默认官方 API |
| `PLAYWRIGHT_DOWNLOAD_HOST` | Playwright 浏览器下载镜像（仅 `--extras browser`） |

默认从 GitHub Release 下载 wheel；PyPI 尚未发布，`--from-pypi` 会在 `lingdawork` 上架后可用。

默认不下载 Playwright Chromium。需要远程浏览器自动化时加 `--extras browser`，或安装后在控制台 / `python -m playwright install chromium` 按需安装。若系统已有 Chrome / Chromium，即使加了 `--extras browser` 也会跳过下载。

安装完成后：

```bash
lingdawork init    # 初始化数据库与管理员
lingdawork run     # 启动服务 → http://127.0.0.1:8088
```

---

## 构建 PyPI wheel

先构建前端（产物写入 `src/lingdawork/dashboard/`，与 `dashboard/vite.config.ts` 的 `outDir` 一致），再打包 wheel。

```bash
bash scripts/wheel_build.sh
```

Windows:

```powershell
powershell -File scripts/wheel_build.ps1
```

输出：`dist/*.whl`、`dist/*.tar.gz`

发布前请确认 `pyproject.toml` 中的 `octop-harness`、`octop-gateway` 等依赖已发布到 PyPI（`[tool.uv.sources]` 仅对 uv 本地开发生效，pip/PyPI 不读取）。

---

## 平台说明

- **macOS / Linux**：`install.sh` 支持自动安装 uv、创建 venv；Playwright Chromium 仅在 `--extras browser` 时下载（系统已有 Chrome 则跳过）。
- **Windows**：使用 `install.ps1` 或 `install.bat`；PTY 终端、飞书 bot creator 等非阻塞 stdout 等功能在 Windows 上受限（见下方兼容性分析）。

完整跨平台兼容性分析见项目文档或 PR 说明。
