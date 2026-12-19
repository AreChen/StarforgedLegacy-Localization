"""Find exact serialized UE FStrings containing U+FFFD or private-use codepoints."""

from __future__ import annotations

import argparse
from pathlib import Path

from inventory_special_fstrings import inventory


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    paths = [args.root] if args.root.is_file() else sorted(args.root.rglob("*.uexp"))
    total = 0
    for path in paths:
        total += inventory(path)
    print(f"files={len(paths)} special_fstrings={total}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
