"""Print byte offsets and nearby UTF-16 text for selected code points."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


def printable(value: str) -> str:
    return "".join(char if char.isprintable() else "·" for char in value)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser()
    parser.add_argument("paths", nargs="+", type=Path)
    args = parser.parse_args()
    for path in args.paths:
        if not path.is_file():
            continue
        data = path.read_bytes()
        for offset in range(0, len(data) - 1):
            codepoint = int.from_bytes(data[offset:offset + 2], "little")
            if not (0xE000 <= codepoint <= 0xF8FF or codepoint == 0xFFFD):
                continue
            left = max(0, offset - 80)
            right = min(len(data), offset + 82)
            contexts = []
            for start in (left - (left % 2), left - (left % 2) + 1):
                fragment = data[start:right - ((right - start) % 2)]
                try:
                    contexts.append(printable(fragment.decode("utf-16le", errors="replace")))
                except UnicodeError:
                    contexts.append("<decode-error>")
            print(f"{path}\tfile+{offset:#x}\tU+{codepoint:04X}\tbefore/after={contexts[0]!r} | {contexts[1]!r}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
