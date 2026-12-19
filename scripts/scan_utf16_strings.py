"""Find plausible UTF-16 strings containing private-use/replacement codepoints."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


def _allowed(codepoint: int) -> bool:
    return (
        0x20 <= codepoint <= 0x7E
        or codepoint in {0x09, 0x0A, 0x0D, 0xFFFD}
        or 0xE000 <= codepoint <= 0xF8FF
    )


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="+", type=Path)
    parser.add_argument("--minimum", type=int, default=2)
    parser.add_argument("--context", type=int, default=32)
    args = parser.parse_args()
    for path in args.paths:
        data = path.read_bytes()
        print(f"{path}\tsize={len(data)}")
        seen: set[tuple[int, int, str]] = set()
        for offset in range(0, len(data) - 1):
            codepoint = int.from_bytes(data[offset : offset + 2], "little")
            if not _allowed(codepoint):
                continue
            chars: list[str] = []
            cursor = offset
            while cursor + 2 <= len(data):
                value = int.from_bytes(data[cursor : cursor + 2], "little")
                if not _allowed(value):
                    break
                chars.append(chr(value))
                cursor += 2
            text = "".join(chars)
            if len(text) < args.minimum or not any(0xE000 <= ord(char) <= 0xF8FF or ord(char) == 0xFFFD for char in text):
                continue
            identity = (offset, cursor, text)
            if identity in seen:
                continue
            seen.add(identity)
            left = max(0, offset - args.context)
            right = min(len(data), cursor + args.context)
            special = ",".join(f"U+{ord(char):04X}" for char in text if 0xE000 <= ord(char) <= 0xF8FF or ord(char) == 0xFFFD)
            print(f"  offset={offset:#x}\tend={cursor:#x}\tcodepoints={special}\ttext={text!r}\tcontext={data[left:right].hex()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
