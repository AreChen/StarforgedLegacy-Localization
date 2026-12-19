"""Find exact serialized UE FStrings containing replacement/private-use codepoints."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

try:
    from .raw_fstring import read_serialized_value
except ImportError:  # Direct execution: python scripts/inventory_special_fstrings.py ...
    from raw_fstring import read_serialized_value


def _is_special(text: str) -> bool:
    return any(ord(char) == 0xFFFD or 0xE000 <= ord(char) <= 0xF8FF for char in text)


def _is_plausible_text(text: str) -> bool:
    """Reject coincidental length-prefixed binary that happens to terminate."""
    return all(char.isprintable() or char in "\r\n\t" for char in text)


def inventory(path: Path) -> int:
    data = path.read_bytes()
    count = 0
    seen: set[tuple[int, int, str]] = set()
    for start in range(4, len(data) - 1):
        try:
            value = read_serialized_value(data, start)
        except (UnicodeDecodeError, ValueError):
            continue
        identity = (value.start, value.end, value.text)
        if (
            value.start != start
            or identity in seen
            or not _is_plausible_text(value.text)
            or not _is_special(value.text)
        ):
            continue
        seen.add(identity)
        codepoints = ",".join(f"U+{ord(char):04X}" for char in value.text if ord(char) == 0xFFFD or 0xE000 <= ord(char) <= 0xF8FF)
        print(f"{path}\toffset={value.start:#x}\tencoding={value.encoding}\tcodepoints={codepoints}\ttext={value.text!r}")
        count += 1
    return count


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="+", type=Path)
    args = parser.parse_args()
    total = 0
    for path in args.paths:
        if path.is_file():
            total += inventory(path)
    print(f"special_fstrings={total}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
