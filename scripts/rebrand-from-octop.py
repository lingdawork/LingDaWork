#!/usr/bin/env python3
"""Rewrite upstream Octop branding to LingDaWork.

Run this after merging upstream ``TencentCloud/Octop`` into this fork::

    uv run python scripts/rebrand-from-octop.py --check   # report only
    uv run python scripts/rebrand-from-octop.py           # apply

Directory/file renames (``src/octop`` -> ``src/lingdawork`` and the handful of
brand-named assets) are one-off and already applied in this repository; this
script only rewrites file contents, which is what an upstream merge needs.

Deliberately protected (must keep the upstream spelling):

* ``octop-harness`` / ``octop-memory`` / ``octop-gateway`` / ``octop-browser``
  and their ``octop_*`` module names — published PyPI packages, not ours.
* ``OCTOP_MEMORY_*`` — environment contract consumed by octop-memory.
* ``octopbot`` and ``octop.cloud.tencent.com`` — Tencent's OctopBot channel.

After rewriting, review the diff and run ``make test`` / ``make lint``.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", ".venv-online", "dist", ".mypy_cache", ".pytest_cache", ".ruff_cache"}
SKIP_FILES = {"uv.lock", "pnpm-lock.yaml"}

PROTECT = [
    ("octop.cloud.tencent.com", "\x00P1\x00"),
    ("OCTOP_MEMORY_", "\x00P2\x00"),
    ("octop_harness", "\x00P3\x00"),
    ("octop_memory", "\x00P4\x00"),
    ("octop_gateway", "\x00P5\x00"),
    ("octop_browser", "\x00P6\x00"),
    ("octop-harness", "\x00P7\x00"),
    ("octop-memory", "\x00P8\x00"),
    ("octop-gateway", "\x00P9\x00"),
    ("octop-browser", "\x00PA\x00"),
    ("octopbot", "\x00PB\x00"),
    ("TencentCloud/Octop", "\x00PC\x00"),
    ("tencentcloud/octop", "\x00PD\x00"),
]

RESTORE = [
    ("\x00P1\x00", "octop.cloud.tencent.com"),
    ("\x00P2\x00", "OCTOP_MEMORY_"),
    ("\x00P3\x00", "octop_harness"),
    ("\x00P4\x00", "octop_memory"),
    ("\x00P5\x00", "octop_gateway"),
    ("\x00P6\x00", "octop_browser"),
    ("\x00P7\x00", "octop-harness"),
    ("\x00P8\x00", "octop-memory"),
    ("\x00P9\x00", "octop-gateway"),
    ("\x00PA\x00", "octop-browser"),
    ("\x00PB\x00", "octopbot"),
    ("\x00PC\x00", "lingdawork/LingDaWork"),
    ("\x00PD\x00", "lingdawork/LingDaWork"),
]


def transform(text: str) -> str:
    for src, placeholder in PROTECT:
        text = text.replace(src, placeholder)
    text = text.replace("Octop", "LingDaWork")
    text = text.replace("OCTOP", "LINGDAWORK")
    text = text.replace("octop", "lingdawork")
    # Host names written as <brand>.cloud / <brand>.chat become <brand>.com.
    text = text.replace("lingdawork.cloud", "lingdawork.com")
    text = text.replace("lingdawork.chat", "lingdawork.com")
    for placeholder, dst in RESTORE:
        text = text.replace(placeholder, dst)
    return text


def iter_text_files() -> "list[Path]":
    out: list[Path] = []
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file() or path.name in SKIP_FILES:
            continue
        if any(part in SKIP_DIRS for part in path.relative_to(ROOT).parts):
            continue
        raw = path.read_bytes()
        if b"\x00" in raw[:8192]:
            continue
        try:
            raw.decode("utf-8")
        except UnicodeDecodeError:
            continue
        out.append(path)
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="only report files that still need rewriting")
    args = parser.parse_args()

    pending: list[Path] = []
    for path in iter_text_files():
        text = path.read_text(encoding="utf-8")
        if transform(text) != text:
            pending.append(path)

    for path in pending:
        print(path.relative_to(ROOT))
    print(f"{len(pending)} file(s) {'need rewriting' if args.check else 'rewriting'}")
    if args.check:
        return 1 if pending else 0

    for path in pending:
        path.write_text(transform(path.read_text(encoding="utf-8")), encoding="utf-8")
    print("Done. Review the diff, then run `uv lock` and `make test`.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
