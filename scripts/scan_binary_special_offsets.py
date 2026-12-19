"""Scan an arbitrary binary for selected UTF-16 code units."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="+", type=Path)
    parser.add_argument("--codepoint", action="append", type=lambda value: int(value, 0), default=[])
    parser.add_argument("--context", type=int, default=48)
    args = parser.parse_args()
    wanted = set(args.codepoint)
    if not wanted:
        raise SystemExit("at least one --codepoint is required")
    for path in args.paths:
        data = path.read_bytes()
        print(f"{path}\tsize={len(data)}")
        for offset in range(len(data) - 1):
            codepoint = int.from_bytes(data[offset : offset + 2], "little")
            if codepoint not in wanted:
                continue
            left = max(0, offset - args.context)
            right = min(len(data), offset + 2 + args.context)
            print(f"  offset={offset:#x}\tU+{codepoint:04X}\thex={data[left:right].hex()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
