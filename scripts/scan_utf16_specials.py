"""Scan extracted UE files for Unicode replacement/private-use code points."""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("roots", nargs="+", type=Path)
    args = parser.parse_args()
    counts: Counter[int] = Counter()
    files: dict[int, set[str]] = {}
    for root in args.roots:
        candidates = [root] if root.is_file() else root.rglob("*")
        for path in candidates:
            if not path.is_file() or path.suffix.lower() not in {".uasset", ".uexp", ".ufont", ".ttf", ".locres"}:
                continue
            data = path.read_bytes()
            for index in range(0, len(data) - 1, 2):
                codepoint = int.from_bytes(data[index:index + 2], "little")
                if 0xE000 <= codepoint <= 0xF8FF or codepoint == 0xFFFD:
                    counts[codepoint] += 1
                    files.setdefault(codepoint, set()).add(str(path))
    for codepoint, count in sorted(counts.items()):
        print(f"U+{codepoint:04X}\t{count}\tfiles={len(files[codepoint])}")
        for path in sorted(files[codepoint])[:30]:
            print(f"  {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
