# 发布手册

本文记录 LingDaWork 的版本发布与 PyPI 发布流程。当前首发 `0.1.0` 已通过 Gitee Release 交付；PyPI 尚未发布。

## 1. 版本号规则

LingDaWork 使用独立的 `0.x` 序列，不再沿用上游 Octop 的 `1.0.x`。每次发版必须同步以下位置：

- `pyproject.toml` 的 `[project].version`
- `src/lingdawork/__init__.py` 的 `__version__`
- `deploy/helm/lingdawork/Chart.yaml` 的 `version` 与 `appVersion`
- `deploy/helm/lingdawork/values.example.yaml` 中的镜像 tag 示例
- `uv.lock`（执行 `uv lock`）
- `CHANGELOG.md`

发版前执行：

```bash
make boundary-check
make release-check-strict
uv build
```

## 2. PyPI 首次配置

当前 `lingdawork` 在 PyPI 查询为未注册状态，最终项目名以 PyPI 实际注册结果为准。推荐使用 Trusted Publishing，不在仓库或 CI 中保存长期 token。

1. 在 PyPI 注册账号并启用 2FA。
2. 在 PyPI 的 **Publishing** 页面添加 Trusted Publisher：
   - Owner: `lingdawork`
   - Repository: `LingDaWork`
   - Workflow: `publish-pypi.yml`
   - Environment: `pypi`
3. 在 GitHub 仓库创建 `pypi` Environment（Settings → Environments）。
4. 确认 `.github/workflows/publish-pypi.yml` 已存在，并且仓库 Actions 允许 OIDC。

配置完成后，推送 `v*` 标签或手动运行 `publish-pypi` workflow，即可构建并发布到 PyPI。

### 已实际验证的失败模式

2026-12-20 手动触发 `publish-pypi`（run `50570868382`）时，构建 job 成功，发布 job 在 `pypa/gh-action-pypi-publish` 步骤失败：

```text
invalid-publisher: valid token, but no corresponding publisher
(Publisher with matching claims was not found)
```

OIDC claims 已确认匹配：

```text
repository: lingdawork/LingDaWork
repository_owner: lingda-ai
workflow_ref: lingdawork/LingDaWork/.github/workflows/publish-pypi.yml@refs/heads/main
environment: pypi
```

这说明 GitHub 侧 OIDC 正常，缺的是 PyPI 侧的 pending publisher。先在 PyPI 添加上述 Trusted Publisher，再重跑同一 workflow；不需要改代码，也不需要长期 token。

## 3. 手工发布（备用）

如果暂时没有配置 Trusted Publishing，可以在本地使用 PyPI API token：

```bash
uv build
TWINE_USERNAME=__token__ TWINE_PASSWORD='<pypi-api-token>' \
  uvx twine upload dist/*
```

不要把 token 写入仓库、脚本、shell 历史或 Release 说明。建议使用 `~/.pypirc` 的 `password = ...` 或系统钥匙串，并限制文件权限为 `600`。

## 4. Gitee Release（历史镜像，仅存档）

主仓已迁到 `github.com/lingdawork/LingDaWork`，新版本统一走 GitHub Release，本节仅保留迁移前的 Gitee 发布记录：

1. 在干净公开分支上打标签：`git tag -a vX.Y.Z -m "LingDaWork X.Y.Z"`。
2. 推送标签到 `community` 远端。
3. 在 Gitee 新建 Release，上传 `dist/*.whl`、`dist/*.tar.gz`、`SHA256SUMS.txt`。
4. 校验和文件使用 basename，避免 `dist/` 前缀导致用户 `sha256sum -c` 失败。
5. 用未登录浏览器检查 Release 附件下载。

> Gitee 社区版单个附件上限 100MB、单仓库附件总量 1GB。桌面安装包单个体积超过 100MB，因此只发布到 GitHub Release；Gitee Release 只承载 Python 制品与校验文件，并在 Release 说明中链接 GitHub 桌面下载页。不要为了绕过限制把桌面包切成分片，除非同时提供合并脚本与校验步骤。

## 5. 容器镜像（GHCR）

社区镜像由 `.github/workflows/publish-ghcr.yml` 构建，默认 `lite` 变体：

- `ghcr.io/lingdawork/lingdawork:0.1.0`（Helm `appVersion` 与 FnOS 默认标签）
- `ghcr.io/lingdawork/lingdawork:0.1.0-lite`
- `ghcr.io/lingdawork/lingdawork:lite`
- `ghcr.io/lingdawork/lingdawork:latest`（等同当前 lite）
- `ghcr.io/lingdawork/lingdawork:0.1.0-full`、`:full`（远程桌面、Chromium、本地向量与 OCR，约 1.6 GB 压缩层）
- 国内镜像：`ghcr.nju.edu.cn/lingdawork/lingdawork:latest`

镜像是多架构 OCI index，同时包含 `linux/amd64` 与 `linux/arm64`。工作流用 QEMU 构建 arm64，`smoke` job 按 `linux/amd64`、`linux/arm64` 矩阵分别拉取，执行 `lingdawork --version`，再用临时数据目录启动容器并轮询 `/api/health`。只有两个架构都通过才算发布成功。

构建会推送 SPDX SBOM 与 SLSA provenance attestation，并额外用 GitHub OIDC 生成构建来源证明。验证示例：

```bash
# 看多架构清单
docker buildx imagetools inspect ghcr.io/lingdawork/lingdawork:0.1.0

# 验证 GitHub 构建来源（需要 gh CLI 登录）
gh attestation verify oci://ghcr.io/lingdawork/lingdawork:0.1.0 \
  --repo lingdawork/LingDaWork
```

Debian arm64 有时没有 `chromium` 包，`full` 镜像会回退到 Firefox 桌面；此时 Browser AI 不标记为已捆绑 Chromium，属预期行为。

`latest` 只跟随 `lite`，不会自动指向 `full`。需要远程桌面、Chromium、本地向量或 OCR 时，直接拉 `:0.1.0-full` 或 `:full`；本地构建仍可用：

```bash
docker build -f deploy/docker/Dockerfile \
  --build-arg LINGDAWORK_IMAGE_VARIANT=full \
  -t lingdawork:full .
```

`smoke` job 会按本次构建的变体拉取 `:${VARIANT}`，所以 `full` 也必须通过 `lingdawork --version` 与 `/api/health` 才算发布成功。

## 6. Helm Chart

Chart 发布工作流是 `.github/workflows/helm-publish.yml`，推送到同一个 GHCR：

```bash
helm upgrade --install lingdawork \
  oci://ghcr.io/lingdawork/lingdawork/charts/lingdawork \
  --version 0.1.0 -n lingdawork --create-namespace \
  -f my-values.yaml
```

`0.1.0` 已实际发布，OCI manifest 可匿名拉取。手动补发时在 `main` 运行 `helm-publish` 并填 `tag=v0.1.0`：版本取自输入标签，chart 源码取当前 ref，不需要移动不可变的 Release tag。chart 的 `appVersion` 是 `0.1.0`，默认对应 lite 镜像；需要完整版时把 `image.tag` 设为 `0.1.0-full`。

## 7. GitHub 镜像

GitHub 仅作镜像：

- 仓库：`https://github.com/lingdawork/LingDaWork`
- 推送 `public-release:main` 和 `v*` 标签。
- GitHub Release 可复用 Gitee 的制品，但必须重新上传并核对 SHA256。
- 不在 GitHub 保存企业版代码、私有历史或客户交付物。
- 桌面安装包由 `.github/workflows/lingdawork-desktop.yml` 构建，`0.1.0` 已附上 macOS（arm64/x64）、Windows（arm64/x64）、Linux（arm64/x64）的 dmg/zip、exe、deb/rpm 与 6 个便携 zip。安装包未签名、未公证；COS 镜像未配置时该步骤失败不影响 GitHub Release 附件。

### 桌面签名与公证

工作流已支持条件签名：没有证书时保持未签名；配置 GitHub Secrets 后自动签名并校验。

| Secret | 平台 | 用途 |
|---|---|---|
| `MAC_CSC_LINK` | macOS | Developer ID Application 证书（.p12 的 base64） |
| `MAC_CSC_KEY_PASSWORD` | macOS | .p12 密码 |
| `APPLE_ID` | macOS | Apple Developer 账号邮箱，用于公证 |
| `APPLE_APP_SPECIFIC_PASSWORD` | macOS | Apple ID 的 App 专用密码，不是账号密码 |
| `APPLE_TEAM_ID` | macOS | Apple Developer Team ID |
| `WIN_CSC_LINK` | Windows | 代码签名证书（.pfx 的 base64） |
| `WIN_CSC_KEY_PASSWORD` | Windows | .pfx 密码 |

macOS 同时配置证书和三项 Apple 凭据后，electron-builder 会启用 hardened runtime、签名并公证；工作流用 `codesign --verify`、`xcrun stapler validate` 和 `spctl` 校验。只配置证书、不配置 Apple 凭据时只签名不公证，Gatekeeper 仍可能提示。Windows 配置证书后使用 Authenticode 签名，工作流用 `Get-AuthenticodeSignature` 检查 `Valid`。

Secrets 配置在 GitHub 仓库 `lingdawork/LingDaWork` 的 Actions secrets 中。`0.1.0` 已按未签名制品发布，不要覆盖已发布资产；签名包应随下一个补丁版本发布，并同步更新 `SHA256SUMS-desktop.txt`。

## 8. 发布后检查

先跑渠道核验，逐项确认 Gitee、GitHub、GHCR、Helm 与 PyPI：

```bash
make release-verify-channels
```

`release-verify-channels` 还会检查 `:lite` 与 `:full` 是否真的包含 `linux/amd64`、`linux/arm64` 及 attestation。PyPI 未配置时会显示 `PENDING`；配置 Trusted Publisher 并发布后应变为 `OK`。需要把 PyPI 缺失当作失败时加 `--strict`。

- `pip install` 与 `uv sync` 两条安装路径。`0.1.0` 已在干净 venv 中从 wheel 安装，`lingdawork --version`、`init`、`run`、`/api/health` 均通过。
- `lingdawork --version`、`lingdawork init`、`lingdawork run` 冒烟。
- Gitee/GitHub 首页图片、README、LICENSE、NOTICE、TRADEMARK、SECURITY 可访问。
- PyPI 项目页、版本页、文件校验和。
- 记录下载量、Issue、安装失败反馈，作为下一版输入。

## 9. 回滚

- PyPI 不允许删除已上传文件，只能 yank 版本；必要时发布修复版。
- Gitee Release 可删除附件或整个 Release，但不要复用同一版本号。
- GitHub Release 可删除；tag 删除后需确认镜像与文档链接。
- 公开仓转私有前，先评估 fork、watch、Release 下载和外部引用。
