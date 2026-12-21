#!/usr/bin/env python3
"""Verify every public distribution channel for the current LingDaWork version.

Checks the GitHub repository, GHCR container tags, the Helm OCI chart, and the
PyPI project. Network failures are reported as FAIL; a missing PyPI project is
reported as PENDING because the first upload needs a PyPI-side Trusted
Publisher and cannot be fixed from this repository.

Usage:
    python scripts/verify_release_channels.py
    python scripts/verify_release_channels.py --strict   # PyPI must exist too
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GITHUB_REPO = "https://github.com/lingdawork/LingDaWork"
GHCR_OWNER = "lingdawork"
IMAGE = "lingdawork"
CHART_REPO = f"{GHCR_OWNER}/lingdawork/charts/lingdawork"
PYPI_NAME = "lingdawork"
MANIFEST_ACCEPT = ", ".join(
    (
        "application/vnd.oci.image.index.v1+json",
        "application/vnd.oci.image.manifest.v1+json",
        "application/vnd.docker.distribution.manifest.list.v2+json",
        "application/vnd.docker.distribution.manifest.v2+json",
    )
)


def version() -> str:
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    match = re.search(r'^version\s*=\s*"([^"]+)"', text, re.MULTILINE)
    if not match:
        raise SystemExit("pyproject.toml 缺少 version")
    return match.group(1)


def get(url: str, headers: dict[str, str] | None = None) -> tuple[int, bytes]:
    request = urllib.request.Request(url, headers=headers or {})
    last_error: OSError | None = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return response.status, response.read()
        except urllib.error.HTTPError as error:
            return error.code, b""
        except OSError as error:
            # Timeouts and DNS/TLS failures are channel failures, not crashes.
            # Retry once or twice; public registries occasionally drop a TLS
            # handshake under load.
            last_error = error
            if attempt < 2:
                time.sleep(1.5 * (attempt + 1))
    return 0, str(last_error).encode()


def check_page(label: str, url: str) -> tuple[str, str, str]:
    status, body = get(url)
    if status == 200:
        return ("OK", label, url)
    if status == 0:
        return ("FAIL", label, f"network error: {body.decode(errors='replace')}: {url}")
    return ("FAIL", label, f"HTTP {status}: {url}")


def ghcr_token(repository: str) -> str:
    status, body = get(f"https://ghcr.io/token?scope=repository:{repository}:pull&service=ghcr.io")
    if status != 200:
        raise RuntimeError(f"GHCR token HTTP {status}")
    return json.loads(body)["token"]


def check_manifest(label: str, repository: str, reference: str) -> tuple[str, str, str]:
    try:
        token = ghcr_token(repository)
        status, body = get(
            f"https://ghcr.io/v2/{repository}/manifests/{reference}",
            {"Authorization": f"Bearer {token}", "Accept": MANIFEST_ACCEPT},
        )
        if status == 200 and body:
            return ("OK", label, f"{repository}:{reference}")
        if status == 0:
            return (
                "FAIL",
                label,
                f"network error: {body.decode(errors='replace')}: {repository}:{reference}",
            )
        return ("FAIL", label, f"HTTP {status}: {repository}:{reference}")
    except Exception as error:  # noqa: BLE001 - report the network error, do not crash
        return ("FAIL", label, f"{error}: {repository}:{reference}")


def check_multiarch(label: str, repository: str, reference: str) -> tuple[str, str, str]:
    """Require an OCI index that really carries linux/amd64 and linux/arm64.

    buildx publishes SBOM and provenance as extra attestation manifests. Their
    platform is unknown/unknown, so only count real os/architecture pairs.
    """
    try:
        token = ghcr_token(repository)
        status, body = get(
            f"https://ghcr.io/v2/{repository}/manifests/{reference}",
            {"Authorization": f"Bearer {token}", "Accept": MANIFEST_ACCEPT},
        )
        if status != 200 or not body:
            if status == 0:
                return (
                    "FAIL",
                    label,
                    f"network error: {body.decode(errors='replace')}: {repository}:{reference}",
                )
            return ("FAIL", label, f"HTTP {status}: {repository}:{reference}")
        data = json.loads(body)
        platforms: set[str] = set()
        attestations = 0
        for manifest in data.get("manifests", []):
            platform = manifest.get("platform") or {}
            os_name = platform.get("os")
            arch = platform.get("architecture")
            if os_name and arch and os_name != "unknown":
                platforms.add(f"{os_name}/{arch}")
            annotations = manifest.get("annotations") or {}
            if annotations.get("vnd.docker.reference.type") == "attestation-manifest":
                attestations += 1
        expected = {"linux/amd64", "linux/arm64"}
        missing = expected - platforms
        if missing:
            return (
                "FAIL",
                label,
                f"缺少 {', '.join(sorted(missing))}（当前 {', '.join(sorted(platforms)) or '单架构 manifest'}）",
            )
        return ("OK", label, f"{', '.join(sorted(platforms))}；attestations={attestations}")
    except Exception as error:  # noqa: BLE001 - report the network error, do not crash
        return ("FAIL", label, f"{error}: {repository}:{reference}")


def check_pypi() -> tuple[str, str, str]:
    status, body = get(f"https://pypi.org/pypi/{PYPI_NAME}/json")
    if status == 404:
        return ("PENDING", "PyPI", f"{PYPI_NAME} 未注册；需在 PyPI 添加 Trusted Publisher")
    if status == 200:
        data = json.loads(body)
        releases = data.get("releases", {})
        return ("OK", "PyPI", f"{PYPI_NAME} {data['info']['version']}（{len(releases)} 个版本）")
    if status == 0:
        return ("FAIL", "PyPI", f"network error: {body.decode(errors='replace')}")
    return ("FAIL", "PyPI", f"HTTP {status}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--strict", action="store_true", help="treat a missing PyPI project as FAIL"
    )
    args = parser.parse_args()
    current = version()

    results = [
        check_page("GitHub 主仓", GITHUB_REPO),
        check_manifest("容器 :" + current, f"{GHCR_OWNER}/{IMAGE}", current),
        check_manifest("容器 :" + current + "-full", f"{GHCR_OWNER}/{IMAGE}", current + "-full"),
        check_manifest("容器 :lite", f"{GHCR_OWNER}/{IMAGE}", "lite"),
        check_manifest("容器 :latest", f"{GHCR_OWNER}/{IMAGE}", "latest"),
        check_multiarch("容器多架构 :lite", f"{GHCR_OWNER}/{IMAGE}", "lite"),
        check_multiarch("容器多架构 :full", f"{GHCR_OWNER}/{IMAGE}", "full"),
        check_manifest("Helm OCI", CHART_REPO, current),
        check_pypi(),
    ]

    width = max(len(label) for _, label, _ in results)
    for status, label, detail in results:
        print(f"{status:<7} {label:<{width}}  {detail}")

    failed = [item for item in results if item[0] == "FAIL"]
    pending = [item for item in results if item[0] == "PENDING"]
    if failed:
        print(f"\n{len(failed)} 个渠道失败", file=sys.stderr)
        return 1
    if pending and args.strict:
        print("\n--strict：PyPI 仍未发布", file=sys.stderr)
        return 1
    if pending:
        print("\nPyPI 待配置 Trusted Publisher；其余渠道可用。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
