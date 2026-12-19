"""Scan a cooked UE export for plausible length-prefixed FStrings."""

from __future__ import annotations

import argparse
from pathlib import Path

from raw_fstring import read_serialized_value


def plausible(text: str, minimum: int, maximum: int) -> bool:
    if not minimum <= len(text) <= maximum:
        return False
    if not all(char.isprintable() or char in "\r\n\t" for char in text):
        return False
    return any(char.isalpha() for char in text)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("path", type=Path)
    parser.add_argument("--minimum", type=int, default=2)
    parser.add_argument("--maximum", type=int, default=200)
    args = parser.parse_args()
    data = args.path.read_bytes()
    seen: set[tuple[int, int]] = set()
    count = 0
    for start in range(4, len(data) - 1):
        try:
            value = read_serialized_value(data, start)
        except (UnicodeDecodeError, ValueError):
            continue
        identity = (value.start, value.end)
        if value.start != start or identity in seen or not plausible(value.text, args.minimum, args.maximum):
            continue
        seen.add(identity)
        print(f"{args.path}\toffset={value.start:#x}\tencoding={value.encoding}\ttext={value.text!r}")
        count += 1
    print(f"serialized_fstrings={count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
