"""Report private-use/replacement UTF-16 code points per UE file."""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("paths", nargs="+", type=Path)
    args = parser.parse_args()
    for path in args.paths:
        if not path.is_file():
            continue
        data = path.read_bytes()
        counts: Counter[int] = Counter(
            int.from_bytes(data[index:index + 2], "little")
            for index in range(0, len(data) - 1, 2)
        )
        selected = {
            codepoint: count
            for codepoint, count in counts.items()
            if 0xE000 <= codepoint <= 0xF8FF or codepoint == 0xFFFD
        }
        if selected:
            values = ", ".join(f"U+{codepoint:04X}={count}" for codepoint, count in sorted(selected.items()))
            print(f"{path}\t{values}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
