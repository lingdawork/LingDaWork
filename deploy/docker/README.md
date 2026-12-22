# LingDaWork Docker Deployment

---

This directory contains the Docker build and deployment assets for LingDaWork.

### Files

| File | Description |
|------|-------------|
| `Dockerfile` | Multi-stage image definition (build context is the repo root) |
| `../.dockerignore` | Build context ignore rules (applies to both Podman and BuildKit) |
| `docker_build.sh` | Build image from source (BuildKit cache enabled by default) |
| `docker-compose.yml` | One-command local / self-hosted deployment |
| `docker-compose.cn.yml` | Same stack, pulls `ghcr.nju.edu.cn/lingdawork/lingdawork:latest` (no local build) |
| `docker-compose.postgres.yml` | PostgreSQL (+ pgvector) for dual-backend dev/tests |
| `docker-compose.cluster.yml` | Lab: one PostgreSQL and two LingDaWork processes with separate data directories |
| `postgres/init-vector.sql` | Instance-level `CREATE EXTENSION vector` (initdb.d; **not** LingDaWork migrations) |
| `docker-entrypoint.sh` | Container entrypoint: first-run init + start server |

### Quick start

**Option 1: Compose (recommended)**

From the repository root:

```bash
docker compose -f deploy/docker/docker-compose.yml up -d --build
```

Open `http://localhost:8088`. A valid `LINGDAWORK_DEFAULT_PASSWORD` (≥8 characters with letters and digits) creates the admin on first boot and writes credentials to `/data/.lingdawork/credential.txt`. If the variable is unset, or the password fails policy (too short, missing letters/digits, or a common password), **no** admin is created — open the dashboard and complete the setup wizard. The wizard unlock password is in `/data/.lingdawork/lingdawork-login.txt` (also noted in `credential.txt`).

Compose sets the open-file limit to 65535 for multi-agent workloads. Server startup also raises the soft limit up to 65535 within the inherited hard limit and logs the effective limits. Recreate existing containers to apply changed Compose limits; a restart alone does not change their hard limit.

**Option 2: Build script**

```bash
bash deploy/docker/docker_build.sh
docker run -d \
  --name lingdawork \
  --ulimit nofile=65535:65535 \
  -p 8088:8088 \
  -v lingdawork-data:/data/.lingdawork \
  -e HOME=/data \
  lingdawork:latest
```

Published tags for `0.1.0`: `:<version>` (for example `0.1.0`), `:<version>-lite`, `:lite`, and `:latest` are the lite image. `:<version>-full` and `:full` add the remote desktop, Chromium, local embeddings, and OCR. Both variants are multi-arch (`linux/amd64` + `linux/arm64`) and smoke-tested on both architectures in CI; images carry SBOM and build provenance. `docker-compose.cn.yml` and `docker-compose.cluster.yml` pull `:latest`, the lite image.

### Faster downloads (China mirrors)

Pass mirror env vars when building:

```bash
PIP_INDEX_URL=https://mirrors.cloud.tencent.com/pypi/simple \
PIP_TRUSTED_HOST=mirrors.cloud.tencent.com \
NPM_REGISTRY=https://mirrors.cloud.tencent.com/npm/ \
APT_MIRROR=mirrors.cloud.tencent.com \
bash deploy/docker/docker_build.sh
```

### Environment variables

| Variable | Default | Description |
|----------|---------|-------------|
| `HOME` | `/data` | Must be `/data` so `~/.lingdawork` maps to the data volume |
| `LINGDAWORK_PORT` | `8088` | HTTP listen port |
| `LINGDAWORK_DEFAULT_PASSWORD` | _(unset)_ | First-run admin password (≥8 chars, letters + digits). Valid → `lingdawork init`; unset or rejected → web setup wizard |
| `LINGDAWORK_METRICS_TOKEN` | _(unset)_ | Bearer token for `GET /api/metrics`; unset hides the endpoint (404) |
| `LINGDAWORK_ADMIN_USERNAME` | `admin` | Initial admin username |
| `LINGDAWORK_DATABASE_URL` | — | PostgreSQL DSN (or other `LINGDAWORK_DATABASE_*`; see [configuration.md](../docs/configuration.md)) |
| `LINGDAWORK_DATABASE_DRIVER` | — | `sqlite` \| `postgresql` when overriding defaults via env |
| `OPENAI_API_KEY` | — | OpenAI-compatible API key |
| `DASHSCOPE_API_KEY` | — | Alibaba DashScope API key |

For Compose, put these in `deploy/docker/.env`. Values only reach the container if listed under `environment:` in `docker-compose.yml` (Compose interpolates `.env`; it does not auto-export every key). Alternatively write the same keys into the mounted data dir as `~/.lingdawork/env`.

### Node.js

The runtime image includes Node.js 20 (`node`, `npm`, and `npx`), the same major version used to build the dashboard, so skills and expert shells that need Node can run. The toolchain is copied from the `node:20-slim` build stage. Existing deployments must rebuild or upgrade the image to receive it; restarting an older image is insufficient. Packages installed with `npm install -g` live in the container writable layer and must be reinstalled after the container is recreated.

### Knowledge-base dependencies

Only the full image includes the `local-embedding` and `knowledge-ocr` extras:
the published `:<version>-full` and `:full` tags, and local builds by default.
The lite image (`:<version>`, `:latest`, or `LINGDAWORK_IMAGE_VARIANT=lite`) installs
only `browser`, so local ONNX embeddings and local OCR are unavailable there.
With the lite image, use a remote embedding / OCR model instead.

In the full image, both dependency installation steps use these extras, so the
final `uv sync` retains them. The build checks that the embedding and OCR
modules can be imported; it does not download model weights or enable either
feature.

Dependencies installed from the dashboard into a running container live in its
writable layer and disappear when that container is recreated. Pull
`ghcr.io/lingdawork/lingdawork:<version>-full` (or build the default full variant)
instead of relying on runtime installation. Keep the `/data/.lingdawork` volume to
preserve settings, knowledge indexes and the local embedding model cache. When
upgrading, keep the `-full` suffix on the new tag: moving to `:<version>` or
`:latest` switches to the lite image, and a knowledge base that uses local
embeddings stops working until you switch back.

### Data persistence

- Compose bind-mounts the invoking user's `~/.lingdawork` → container `/data/.lingdawork`. Existing installs keep that directory with no config change and no data migration
- The compose file uses `${HOME}/.lingdawork` (`/root/.lingdawork` when `HOME` is unset). A literal `~` is not expanded by Compose when `HOME` is missing, and would mount an empty `~` directory next to the compose file
- `docker run` example uses named volume `lingdawork-data`
- First boot: a valid `LINGDAWORK_DEFAULT_PASSWORD` runs `lingdawork init` and writes `credential.txt`; unset or rejected passwords skip admin creation and write the wizard unlock password to `/data/.lingdawork/lingdawork-login.txt`. The container does not exit because of a weak default.

### Kubernetes

The Helm chart for multiple replicas, a shared PostgreSQL (with pgvector), and one external entrypoint is in [../helm/lingdawork/README.md](../helm/lingdawork/README.md).

### Health check

The image probes `GET /api/health`:

```bash
curl http://localhost:8088/api/health
```

### Operations

```bash
docker logs -f lingdawork
docker exec -it lingdawork lingdawork --version
docker compose -f deploy/docker/docker-compose.yml down
docker compose -f deploy/docker/docker-compose.yml up -d --build
```
