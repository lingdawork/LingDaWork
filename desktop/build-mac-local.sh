#!/usr/bin/env bash
# Build the macOS desktop client on a local Mac.
#
# Mirrors the packaging flow in .github/workflows/lingdawork-desktop.yml, so the
# dmg it produces is the same kind of artifact CI ships:
#
#   dashboard  → src/lingdawork/dashboard      (served from the portable tree)
#   portable   → LingDaWork-portable-<plat>.zip   (python runtime + packages)
#   shell      → desktop/src/release/*.dmg|*.app
#
# Usage, from the repo root:
#   bash desktop/build-mac-local.sh                 # host architecture
#   GREEN_PLAT=darwin-amd64 bash desktop/build-mac-local.sh
#   INSTALL=1 bash desktop/build-mac-local.sh       # also replace /Applications/LingDaWork.app
#
# Why a local script exists: electron-builder can only produce a macOS bundle on
# macOS, and the green portable step needs a same-platform interpreter to resolve
# sdists that publish no wheel (aliyun-python-sdk-core, for one). Cross-assembling
# this package from Linux therefore fails by design.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

if [[ "$(uname -s)" != "Darwin" ]]; then
  echo "[build-mac] this script must run on macOS (hdiutil + mac toolchain)" >&2
  exit 1
fi

host_plat() {
  case "$(uname -m)" in
    arm64) echo darwin-arm64 ;;
    x86_64) echo darwin-amd64 ;;
    *) echo "[build-mac] unsupported arch: $(uname -m)" >&2; exit 1 ;;
  esac
}
PLAT="${GREEN_PLAT:-$(host_plat)}"
VERSION="$(python3 - <<'PY'
import tomllib

with open("pyproject.toml", "rb") as fh:
    print(tomllib.load(fh)["project"]["version"])
PY
)"
echo "[build-mac] plat=${PLAT} version=${VERSION}"

# Electron and electron-builder fetch their binaries from GitHub releases, which
# a China-side Mac often cannot reach. npmmirror carries the same files.
export ELECTRON_MIRROR="${ELECTRON_MIRROR:-https://npmmirror.com/mirrors/electron/}"
export ELECTRON_BUILDER_BINARIES_MIRROR="${ELECTRON_BUILDER_BINARIES_MIRROR:-https://npmmirror.com/mirrors/electron-builder-binaries/}"

have() { command -v "$1" >/dev/null 2>&1; }

have node || { echo "[build-mac] node >= 20 is required" >&2; exit 1; }
have python3 || { echo "[build-mac] python3 is required" >&2; exit 1; }

if ! have pnpm; then
  echo "[build-mac] installing pnpm 12.15.0"
  corepack enable >/dev/null 2>&1 || true
  corepack prepare pnpm@12.15.0 --activate >/dev/null 2>&1 || npm i -g pnpm@12.15.0
fi

if ! have uv; then
  echo "[build-mac] installing uv"
  python3 -m pip install --user --quiet uv || curl -LsSf https://astral.sh/uv/install.sh | sh
  export PATH="$HOME/.local/bin:$PATH"
fi

echo "[build-mac] 1/5 dashboard"
(cd dashboard && npm ci --no-audit --no-fund \
  && NODE_ENV=production NODE_OPTIONS="--max-old-space-size=4096" npm run build)

echo "[build-mac] 2/5 portable runtime"
bash desktop/portable/bootstrap-runtime.sh "$PLAT"

echo "[build-mac] 3/5 portable packages"
bash desktop/portable/package.sh "$PLAT"

ZIP="desktop/portable/release/LingDaWork-portable-${PLAT}-${VERSION}.zip"
INNER="desktop/portable/release/LingDaWork-${PLAT}"
if [[ ! -f "$INNER/launch.py" ]]; then
  echo "[build-mac] expanded portable tree missing at ${INNER}" >&2
  exit 1
fi
if [[ ! -f "$INNER/packages/lingdawork/dashboard/index.html" ]]; then
  echo "[build-mac] portable tree has no dashboard build" >&2
  exit 1
fi

echo "[build-mac] 4/5 stage portable beside the shell"
rm -rf desktop/src/resources/portable
mkdir -p desktop/src/resources/portable
shopt -s dotglob
cp -a "$INNER"/. desktop/src/resources/portable/
shopt -u dotglob
test -x desktop/src/resources/portable/runtime/bin/python3
test ! -e desktop/src/resources/portable/*.zip
python3 - "$ZIP" "$VERSION" <<'PY'
import hashlib
import json
import pathlib
import sys
import zipfile

path = pathlib.Path(sys.argv[1])
if not zipfile.is_zipfile(path):
    raise SystemExit(f"not a portable zip: {path}")
manifest = {"version": sys.argv[2], "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
dest = pathlib.Path("desktop/src/resources/portable/portable-version.json")
dest.write_text(json.dumps(manifest) + "\n", encoding="utf-8")
print(f"[build-mac] bundled {path.name} sha256={manifest['sha256'][:16]}…")
PY

echo "[build-mac] 5/5 electron bundle"
(
  cd desktop/src
  pnpm install --frozen-lockfile
  LINGDAWORK_VERSION="$VERSION" LINGDAWORK_PLATFORM="$PLAT" pnpm run package
)

DMG="$(ls -t desktop/src/release/*.dmg 2>/dev/null | head -1 || true)"
APP="$(ls -d desktop/src/release/mac*/LingDaWork.app 2>/dev/null | head -1 || true)"
echo "[build-mac] dmg: ${DMG:-<none>}"
echo "[build-mac] app: ${APP:-<none>}"

if [[ "${INSTALL:-0}" == "1" && -n "$APP" ]]; then
  echo "[build-mac] replacing /Applications/LingDaWork.app"
  osascript -e 'quit app "LingDaWork"' >/dev/null 2>&1 || true
  rm -rf /Applications/LingDaWork.app
  cp -R "$APP" /Applications/
  echo "[build-mac] installed; launch it from Launchpad or: open /Applications/LingDaWork.app"
fi