#!/usr/bin/env python3
"""Release-readiness audit for the public LingDaWork repository.

This is stricter than ``check_open_boundary.py``. It fails while the tree still
contains upstream Octop artwork, because publishing those under the LingDaWork
name would misrepresent the origin and violates the asset note in ``NOTICE``.
It also warns about public links that must exist before a release.

Brand assets are checked by SHA256 against ``scripts/legacy_octop_assets.json``
rather than by filename. Replacing a file with original artwork therefore
clears the blocker, and renaming an upstream asset does not hide it.

Usage:
    python scripts/check_release_assets.py
    python scripts/check_release_assets.py --json
    python scripts/check_release_assets.py --strict-history
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

ASSET_ROOTS = (
    "docs/assets",
    "dashboard/public",
    "desktop/src/resources",
    "src/lingdawork/infra",
)

ASSET_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".webm", ".svg", ".ico", ".icns"}

LEGACY_MANIFEST = Path(__file__).with_name("legacy_octop_assets.json")

PUBLIC_URL_WARNINGS = (
    ("README.md", "https://github.com/lingdawork/LingDaWork"),
    ("README_CN.md", "https://github.com/lingdawork/LingDaWork"),
    ("README.md", "https://github.com/lingdawork/LingDaWork"),
    ("README_CN.md", "https://github.com/lingdawork/LingDaWork"),
    ("README.md", "https://pypi.org/project/lingdawork/"),
    ("README_CN.md", "https://pypi.org/project/lingdawork/"),
    ("pyproject.toml", "https://github.com/lingdawork/LingDaWork"),
    ("CONTRIBUTING.md", "https://github.com/lingdawork/LingDaWork"),
)


@dataclass(frozen=True)
class Finding:
    level: str
    path: str
    message: str


def _legacy_manifest() -> tuple[set[str], set[str]]:
    """Return (sha256 hashes, historical paths) for upstream artwork."""
    if not LEGACY_MANIFEST.is_file():
        return set(), set()
    try:
        payload = json.loads(LEGACY_MANIFEST.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return set(), set()
    hashes: set[str] = set()
    paths: set[str] = set()
    for item in payload.get("assets", []):
        digest = str(item.get("sha256", "")).lower()
        if len(digest) == 64:
            hashes.add(digest)
        for path in item.get("paths", []):
            paths.add(str(path))
    return hashes, paths


def _asset_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for relative in ASSET_ROOTS:
        base = root / relative
        if not base.is_dir():
            continue
        for path in base.rglob("*"):
            if not path.is_file():
                continue
            if ".git" in path.parts or "node_modules" in path.parts:
                continue
            if path.suffix.lower() in ASSET_SUFFIXES:
                files.append(path)
    return sorted(files)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _current_tree(root: Path) -> list[Finding]:
    legacy_hashes, _ = _legacy_manifest()
    if not legacy_hashes:
        return [
            Finding(
                "blocker",
                str(LEGACY_MANIFEST.relative_to(Path(__file__).resolve().parent.parent)),
                "legacy artwork manifest missing or empty; cannot prove the tree is clean",
            )
        ]
    findings: list[Finding] = []
    for path in _asset_files(root):
        if _sha256(path) in legacy_hashes:
            findings.append(
                Finding(
                    "blocker",
                    path.relative_to(root).as_posix(),
                    "inherited upstream brand asset; replace with original LingDaWork artwork",
                )
            )
    return findings


def _history(root: Path, strict: bool) -> list[Finding]:
    """Detect upstream blobs in commits, not merely reused path names."""
    legacy_hashes, _ = _legacy_manifest()
    try:
        output = subprocess.check_output(
            [
                "git",
                "log",
                "--pretty=format:",
                "--raw",
                "--no-renames",
                "--root",
                "--",
                *ASSET_ROOTS,
            ],
            cwd=root,
            text=True,
            stderr=subprocess.DEVNULL,
        )
    except (OSError, subprocess.CalledProcessError):
        return [Finding("warning", ".git", "could not inspect git history")]

    hits: set[str] = set()
    for line in output.splitlines():
        if not line.startswith(":"):
            continue
        parts = line.split()
        for token in parts[2:4]:
            digest = token.lower().strip(",")
            if len(digest) == 64 and digest in legacy_hashes:
                hits.add(digest)
                break
    if not hits:
        return []
    level = "blocker" if strict else "warning"
    hint = (
        "publish from a clean orphan branch so the upstream blobs are absent"
        if strict
        else "private history still contains upstream artwork; use --strict-history on the public branch"
    )
    return [
        Finding(
            level,
            "history",
            f"{len(hits)} upstream artwork blobs in git history; {hint}",
        )
    ]


def _public_links(root: Path) -> list[Finding]:
    findings: list[Finding] = []
    for rel, needle in PUBLIC_URL_WARNINGS:
        path = root / rel
        if not path.is_file():
            continue
        if needle in path.read_text(encoding="utf-8", errors="replace"):
            findings.append(
                Finding(
                    "warning",
                    rel,
                    f"public URL must be live before release: {needle}",
                )
            )
    return findings


def _notice(root: Path) -> list[Finding]:
    path = root / "NOTICE"
    if not path.is_file():
        return [Finding("blocker", "NOTICE", "missing derivative notice")]
    text = path.read_text(encoding="utf-8", errors="replace")
    findings: list[Finding] = []
    if "derivative work of Octop" not in text:
        findings.append(Finding("blocker", "NOTICE", "missing Octop derivative notice"))
    brand_replacement = (
        "must be replaced",
        "replaces them with original",
        "replaced with original",
    )
    if not any(marker in text for marker in brand_replacement):
        findings.append(Finding("blocker", "NOTICE", "missing brand-asset replacement requirement"))
    return findings


def audit(root: Path, strict_history: bool = False) -> list[Finding]:
    return [
        *_current_tree(root),
        *_history(root, strict_history),
        *_public_links(root),
        *_notice(root),
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".", help="repository root (default: cwd)")
    parser.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    parser.add_argument(
        "--strict-history",
        action="store_true",
        help="fail when upstream asset paths remain in git history (use on the public branch)",
    )
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    findings = audit(root, strict_history=args.strict_history)
    blockers = [item for item in findings if item.level == "blocker"]
    warnings = [item for item in findings if item.level == "warning"]

    if args.json:
        print(
            json.dumps(
                {
                    "blockers": [item.__dict__ for item in blockers],
                    "warnings": [item.__dict__ for item in warnings],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        for item in blockers:
            print(f"BLOCKER {item.path}: {item.message}", file=sys.stderr)
        for item in warnings:
            print(f"WARN    {item.path}: {item.message}")
        if blockers:
            print(
                f"\nrelease readiness: BLOCKED ({len(blockers)} blockers, "
                f"{len(warnings)} warnings)",
                file=sys.stderr,
            )
        else:
            print(f"release readiness: OK ({len(warnings)} warnings to verify)")
    return 1 if blockers else 0


if __name__ == "__main__":
    raise SystemExit(main())
