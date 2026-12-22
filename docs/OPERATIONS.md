# LingDaWork 运维手册

本文面向自托管和企业内网部署，覆盖上线检查、备份、升级、回滚、恢复和故障排查。命令以 `lingdawork` 0.1.x 为准；生产环境请固定镜像 tag 或 digest，不要直接使用 `latest`。

## 1. 上线前检查

```bash
# 镜像与 CLI 可用
docker pull ghcr.io/lingdawork/lingdawork:0.1.0-lite
docker run --rm --entrypoint lingdawork ghcr.io/lingdawork/lingdawork:0.1.0-lite --version

# 数据目录、端口、数据库
install -d -m 700 /srv/lingdawork
ss -ltnp | grep ':8088' || true
```

启动后先跑健康检查：

```bash
curl -fsS http://127.0.0.1:8088/api/health
# {"ok":true,"db":true,...}
```

推荐把仓库里的 `scripts/ops_smoke.sh` 放到值班机：

```bash
bash scripts/ops_smoke.sh \
  --base-url http://127.0.0.1:8088 \
  --home /srv/lingdawork
```

它只读检查健康接口、数据库绑定、CLI 版本、数据盘剩余空间和最新本地备份年龄，不会写入数据目录。退出码 `2` 表示数据库未绑定。

## 2. 备份

### 2.1 手动备份

```bash
# 主机安装
lingdawork backup create --include-chats

# Docker（非交互，适合脚本/值班）
docker exec lingdawork lingdawork backup create --include-chats
```

默认备份数据库、配置、专家工作区、技能包、插件和知识库文件；**聊天历史默认不包含**，需要完整恢复对话时加 `--include-chats`。归档默认写到 `~/.lingdawork/backups/`（容器内是 `/data/.lingdawork/backups/`）。

Docker 命名卷把归档拷到宿主机：

```bash
docker cp lingdawork:/data/.lingdawork/backups/<archive>.tar.gz .
```

### 2.2 自动备份

```bash
lingdawork backup auto status
lingdawork backup auto run
```

自动备份在 `lingdawork run` 进程内按 cron 执行，默认每天 04:00，保留策略只清理 `lingdawork-auto-backup-*.tar.gz`，不会删除手动归档。生产环境仍建议把 `backups/` 同步到另一台机器或对象存储；同机备份不能防磁盘或主机损坏。

### 2.3 PostgreSQL

控制面使用 PostgreSQL 时，`lingdawork backup create` 会调用 `pg_dump -Fc` 生成一致性转储；恢复只接受同引擎归档，SQLite 与 PostgreSQL 不能交叉恢复。数据库很大或需要更短 RPO 时，单独做 `pg_dump` / WAL 归档：

```bash
pg_dump -Fc --dbname "$LINGDAWORK_DATABASE_URL" \
  -f "lingdawork-$(date +%F-%H%M).dump"
```

不要只备份数据库而漏掉各节点的本地工作区；如果专家仍使用默认本机工作区，该节点的数据目录也要单独备份。

## 3. 升级

### 3.1 Docker

```bash
# 记录当前版本和 digest，回滚时按 digest 拉回
docker inspect --format '{{index .RepoDigests 0}}' lingdawork

# 升级前先备份
docker exec lingdawork lingdawork backup create --include-chats

docker pull ghcr.io/lingdawork/lingdawork:0.1.0-lite
docker stop lingdawork && docker rm lingdawork
docker run -d --name lingdawork \
  -p 8088:8088 --shm-size=1g \
  -v lingdawork-data:/data/.lingdawork \
  -e HOME=/data \
  -e LINGDAWORK_DEFAULT_PASSWORD='<strong-password>' \
  ghcr.io/lingdawork/lingdawork:0.1.0-lite

bash scripts/ops_smoke.sh --home /var/lib/docker/volumes/lingdawork-data/_data
```

使用 `docker-compose.cn.yml` 时，先把 `image:` 改成固定 tag 再 `docker compose pull && docker compose up -d`；不要在生产环境跟随 `:latest` 自动变化。

### 3.2 Helm

```bash
# 先备份数据库和 PVC 中的本地工作区
helm history lingdawork -n lingdawork

helm upgrade lingdawork \
  oci://ghcr.io/lingdawork/lingdawork/charts/lingdawork \
  --version 0.1.0 -n lingdawork \
  --set image.tag=0.1.0 \
  --atomic --wait --timeout 15m

kubectl rollout status deploy/lingdawork -n lingdawork
```

`--atomic` 失败会自动回滚到上一个 revision；手工回滚：

```bash
helm rollback lingdawork <revision> -n lingdawork --wait --timeout 15m
```

PVC 快照/备份要在升级前完成；`helm rollback` 只回滚 Kubernetes 对象，不会回滚数据库 schema 或 PVC 内容。

### 3.3 二进制 / systemd

```bash
lingdawork backup create --include-chats
lingdawork service status
pip install --upgrade 'lingdawork==0.1.x'
lingdawork service restart
lingdawork service status
```

数据库迁移通常只向前。升级后发现 schema 不兼容，先停服务、恢复升级前归档，再安装旧版本；不要只降级二进制而保留新 schema。

## 4. 恢复与回滚

### 4.1 恢复归档

恢复前停止写入：

```bash
lingdawork service stop
lingdawork backup restore /path/to/lingdawork-backup-xxx.tar.gz --yes
lingdawork service start
```

Docker 中用同一镜像的 `--entrypoint lingdawork` 执行恢复：

```bash
docker stop lingdawork
docker run --rm --entrypoint lingdawork \
  -v lingdawork-data:/data/.lingdawork \
  -e HOME=/data \
  ghcr.io/lingdawork/lingdawork:0.1.0-full \
  backup restore /data/.lingdawork/backups/<archive>.tar.gz --yes
docker start lingdawork
```

恢复后检查 `/api/health`、登录、专家列表、知识库和一个真实对话；不要只看进程是否起来。

### 4.2 PostgreSQL 恢复

```bash
# 停应用写入后
pg_restore --clean --if-exists --no-owner \
  --dbname "$LINGDAWORK_DATABASE_URL" lingdawork-YYYY-MM-DD.dump
```

恢复前确认归档 manifest 的 `database_driver` 与目标库一致；跨引擎恢复会被拒绝。

## 5. 监控与告警

| 检查项 | 方式 | 建议 |
|---|---|---|
| 存活 | `GET /api/health` | 30s 探针；连续 3 次失败告警 |
| 数据库 | health 里的 `db` | `false` 立即告警 |
| 指标快照 | `GET /api/admin/metrics`（管理员令牌） | 采集消息、错误、定时任务计数 |
| Prometheus | `GET /api/metrics`（Bearer） | 设置 `LINGDAWORK_METRICS_TOKEN` 后启用；未设置返回 404 |
| 日志 | `docker logs` / `journalctl -u lingdawork` / `kubectl logs` | 保留 7–30 天，错误日志单独告警 |
| 磁盘 | 数据目录 `df -h` | 低于 10% 或 5 GiB 告警 |
| 备份 | `backups/` 最新文件年龄 | 超过 26h 告警（日备份） |
| 证书 | Ingress / 反向代理 | 到期前 30 天告警 |

设置 `LINGDAWORK_METRICS_TOKEN` 后，`GET /api/metrics` 提供 Prometheus 文本格式；未设置时端点返回 `404`，令牌错误返回 `401`。指标只包含进程级低基数计数（消息、流错误、定时任务、活跃 Agent、数据库绑定、运行时长和版本），不包含用户名、Agent ID 或租户 ID，避免标签爆炸。

```bash
export LINGDAWORK_METRICS_TOKEN='<long-random-token>'
curl -fsS -H "Authorization: Bearer $LINGDAWORK_METRICS_TOKEN" \
  http://127.0.0.1:8088/api/metrics
```

Prometheus 抓取示例：

```yaml
scrape_configs:
  - job_name: lingdawork
    authorization:
      credentials_file: /etc/prometheus/lingdawork-token
    static_configs:
      - targets: ["lingdawork:8088"]
```

不要把令牌放进 URL 查询参数或提交到仓库；Compose 通过 `LINGDAWORK_METRICS_TOKEN` 环境变量注入，Kubernetes 建议从 Secret 注入同名变量。

Helm 部署如果已安装 Prometheus Operator，可打开 `metrics.serviceMonitor.enabled=true`，并让 `metrics.existingSecret` 指向同一个令牌 Secret；chart 会创建 `ServiceMonitor`，抓取 `/api/metrics`。没有 CRD 时保持关闭，避免 `helm upgrade` 因未知资源失败。

反向代理要放行 WebSocket，并把读超时设到至少 3600s；否则长对话和远程桌面会随机断开。

## 6. 常见故障

| 现象 | 优先检查 | 处理 |
|---|---|---|
| `502` / 连接拒绝 | 进程、端口、容器状态 | `docker ps`、`docker logs`、`systemctl status` |
| health 200 但 `db:false` | DSN、数据库网络、凭据 | 修 DSN 后重启；不要继续写入 |
| 登录后频繁掉线 | 反向代理 WebSocket/超时 | 放行 Upgrade，读超时 ≥3600s |
| 磁盘满 | `backups/`、日志、工作区 | 清理旧归档/日志；先扩容再恢复 |
| 恢复报驱动不匹配 | 归档 manifest | 用同引擎恢复，不要跨 SQLite/PostgreSQL |
| 升级后迁移失败 | 迁移日志、备份 | 停服务，恢复升级前归档，回退二进制 |
| 定时任务不执行 | 进程是否常驻、时区 | 保持 `lingdawork run` 常驻；检查时区 |

## 7. RPO / RTO 建议

- 日备份 + 同机保留：RPO 约 24h，适合试点。
- 日备份 + 异机/对象存储：RPO 约 24h，能防主机损坏。
- PostgreSQL WAL 归档或云数据库 PITR：RPO 可到 5–15 分钟，需要额外数据库运维。
- 单机 Docker 的 RTO 约 30–60 分钟；Helm 多副本更快，但数据库仍是单点，除非使用托管 HA。
- 每季度至少做一次真实恢复演练，记录耗时和失败点。

## 8. 值班清单

- [ ] `/api/health` 的 `ok` 与 `db` 都为 true
- [ ] `scripts/ops_smoke.sh` 通过
- [ ] 最新备份不超过 26 小时，且已同步到异机
- [ ] 数据盘剩余 ≥10% 且 ≥5 GiB
- [ ] 反向代理 WebSocket 正常，证书未临近过期
- [ ] 升级/回滚使用固定 tag 或 digest，并记录变更单
