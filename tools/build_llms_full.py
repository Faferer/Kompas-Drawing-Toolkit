#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Сборка llms-full.txt из актуальной документации репозитория.

Использование:
    python tools/build_llms_full.py          # перезаписать llms-full.txt
    python tools/build_llms_full.py --check  # проверить, что llms-full.txt актуален
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCES = [
    "README.md",
    "docs/HOWTO.md",
    "docs/DRAWING_GUIDE.md",
    "AGENTS.md",
]
TARGET = ROOT / "llms-full.txt"


def render() -> str:
    parts: list[str] = []
    for rel in SOURCES:
        text = (ROOT / rel).read_text(encoding="utf-8").replace("\r\n", "\n").strip()
        parts.append(f"# === {rel} ===\n\n{text}")
    return "\n\n\n".join(parts) + "\n"


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

    ap = argparse.ArgumentParser(description="Собрать или проверить llms-full.txt")
    ap.add_argument("--check", action="store_true", help="проверить актуальность без записи")
    args = ap.parse_args(argv)

    expected = render()
    if args.check:
        if not TARGET.exists():
            print("llms-full.txt отсутствует", file=sys.stderr)
            return 1
        actual = TARGET.read_text(encoding="utf-8").replace("\r\n", "\n")
        if actual != expected:
            print("llms-full.txt устарел — запустите: python tools/build_llms_full.py", file=sys.stderr)
            return 1
        print("llms-full.txt актуален")
        return 0

    TARGET.write_text(expected, encoding="utf-8", newline="\n")
    print(f"обновлён {TARGET.name} ({len(expected)} символов)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
