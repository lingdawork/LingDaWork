# LingDaWork 公开发布清单

- 状态：**已公开发布 `v0.1.0`**（2026-12-20）
- 公开仓：`https://github.com/lingdawork/LingDaWork`
- Release：`https://github.com/lingdawork/LingDaWork/releases/tag/v0.1.0`
- 当前审计：`public-release` 分支 `make release-check-strict` 通过，**0 个 blocker、4 个 warning**（公开链接可达性与 PyPI 待确认）
- 说明：仓库已于 2026-12 统一到 `https://github.com/lingdawork/LingDaWork`；Gitee 上的 `linzhengtong/LingDaWork-Community` 只作历史镜像，不再接收新提交。

## 0. 已完成的发布决策

| 决策 | 结果 |
|---|---|
| 主仓平台 | GitHub 为主仓：`https://github.com/lingdawork/LingDaWork`；Gitee 仅作历史镜像 |
| 公开方式 | 新建公开仓，不直接翻转现有私有仓 |
| 版本号 | 独立起版 `0.1.0`，不再沿用上游 `1.0.3b12` |
| 品牌 | 已替换为原创红色互锁 Logo；mascot 降级为 Logo mark |
| 商业边界 | 社区仓 MIT，企业仓私有，通过 `lingdawork.extensions` 注入 |
| PyPI | 首发先交付 wheel/sdist + Release；PyPI 包名另行确认 |
| 首发范围 | 社区核心仓；企业能力不在本仓 |

## 1. 品牌资产门禁（已完成）

`scripts/check_release_assets.py` 已改为按 **SHA256** 比对 `scripts/legacy_octop_assets.json`，不再按文件名判断。已替换或移除的 42 个上游资产路径不会因为改名而漏检。

已完成：

- README banner、产品 overview、登录/设置/模型/渠道/定时任务/远程桌面/浏览器 AI 等文档图，全部替换为 LingDaWork 品牌图或明确标注的“界面示意”。
- `dashboard/public/logo_mark.svg`、横版/竖版字标、PWA 图标、Apple Touch Icon、favicon。
- `desktop/src/resources/icon.png`、`icon.ico`、`icon.icns`、DMG 背景。
- 后端内置 `default_theme_preview.png`、Linux 远程桌面 `wallpaper.png`、`start-menu.png`。
- 删除 `lingdawork-mascot-*` 六件套；欢迎页、空状态、错误页、思考气泡、连接指示器统一使用 `logo_mark.svg`。

复检：

```bash
make release-check
# 期望：release readiness: OK (4 warnings to verify)
```

## 2. 当前剩余 warning

| warning | 状态 |
|---|---|
| `README.md` / `README_CN.md` 公开 URL | 已指向 `LingDaWork-Community`；审计脚本仍按“发布前必须可访问”提示，已人工验证匿名可读 |
| `pypi.org/project/lingdawork` 404 | 首发使用 Gitee Release 制品；PyPI 包名与发布节奏待确认 |
| GitHub 镜像 404 | 首发只发 Gitee；GitHub 镜像在后续阶段创建并回填链接 |
| 私有历史含上游资产 | 公开仓使用 orphan 首个提交构建；`--strict-history` 已通过，私有历史未推送 |

## 3. 发布前门禁

在准备公开的分支上依次执行：

```bash
make boundary-check   # 企业代码/私有标记不得进入社区仓
make release-check    # 品牌资产与公开链接审计；必须 0 blocker
make lint
make typecheck
make test
make build            # dashboard + wheel
```

公开分支最终复检：

```bash
uv run python scripts/check_release_assets.py --strict-history
# 期望：0 blocker
```

补充人工检查：

- `git grep -n -I -E 'BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY'` 只能命中安全文档示例或测试夹具。
- `git ls-files | grep -E '(^|/)(\\.env|secrets?|license\\.json|.*\\.(pem|key|p12|pfx))$'` 必须为空。
- 用干净虚拟环境执行 `pip install dist/lingdawork-*.whl`，再跑 `lingdawork --help` 和一次 `lingdawork run` 启动冒烟。
- 用新账号从零走一遍首次安装向导，确认登录页、空状态、错误页、欢迎页不再出现 Octop 品牌或章鱼形象。
- 抽查 `dashboard/public/`、`docs/assets/`、`desktop/src/resources/` 中不再有上游红色 C 形标记。

## 4. 干净公开分支

```bash
git checkout --orphan public-release
git rm -rf --cached .
git add -A
git commit -m "chore: initial public release 0.1.0"
```

检查首个提交：

```bash
git show --stat --oneline HEAD | head -40
git log --oneline
```

把 `public-release` 推送到新建的公开仓，并把该仓默认分支设为 `main`。不要推送现有 `main` 的完整历史。

## 5. Gitee 首发记录（已完成）

1. 已新建公开仓 `lingdawork/LingDaWork`，未勾选自动初始化。
2. 已将干净 `public-release` 分支推送到公开仓 `main`；公开仓首个提交 `ac0d88ff`，当前 `main` 为 `4dc12bae`。
3. 已创建 Release `v0.1.0`（tag `v0.1.0`），以 Gitee Release 页面为准。
4. 已上传 `lingdawork-0.1.0-py3-none-any.whl`、`lingdawork-0.1.0.tar.gz`、`SHA256SUMS.txt`，并完成匿名下载校验；校验和以 Release 附件 `SHA256SUMS.txt` 为准。
5. 已确认 `LICENSE`、`NOTICE`、`TRADEMARK.md`、`SECURITY.md`、`CONTRIBUTING.md` 可从公开仓首页访问。
6. 已切换仓库可见性并为公开状态；未登录访问 README 返回 HTTP 200。

## 6. 回滚方案

| 动作 | 回滚 |
|---|---|
| Gitee 仓库转公开 | 立即改回私有；检查 fork/watch 是否已产生 |
| 创建 Release/tag | 删除 Release 和 tag；不要复用同一版本号 |
| 上传 PyPI | PyPI 不允许删除文件，只能 yank 版本；必要时发布修复版 |
| 推送镜像 | 删除 registry tag；保留 digest 记录用于审计 |
| 公告 | 发布更正说明；不要删除已发出的安全公告 |

公开前把上述回滚步骤写成值班卡片，并确认仓库管理员、PyPI 维护者、镜像仓库权限都在可控账号下。

## 7. 公开后 72 小时

- 监控 issue、Security Advisory、下载失败和安装失败。
- 验证 `pip install`、Docker 拉取、源码安装三条路径。
- 检查是否有人反馈品牌资产、License、CLA 或企业边界问题。
- 记录首日下载量、Star、Issue 类型，作为下一轮迭代输入。
