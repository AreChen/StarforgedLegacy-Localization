"""Find exact serialized FStrings containing replacement/object/private-use chars."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from raw_fstring import read_serialized_value


def interesting(text: str) -> bool:
    return any(
        ord(char) in {0xFFFC, 0xFFFD, 0xFEFF}
        or 0xE000 <= ord(char) <= 0xF8FF
        for char in text
    )


def scan(path: Path) -> int:
    data = path.read_bytes()
    seen: set[tuple[int, int]] = set()
    count = 0
    for start in range(4, len(data) - 1):
        try:
            value = read_serialized_value(data, start)
        except (UnicodeDecodeError, ValueError):
            continue
        identity = (value.start, value.end)
        if value.start != start or identity in seen or not interesting(value.text):
            continue
        seen.add(identity)
        points = ",".join(f"U+{ord(char):04X}" for char in value.text if interesting(char))
        print(f"{path}\toffset={value.start:#x}\tencoding={value.encoding}\tcodepoints={points}\ttext={value.text!r}")
        count += 1
    return count


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    paths = [args.root] if args.root.is_file() else sorted(args.root.rglob("*.uexp"))
    total = sum(scan(path) for path in paths)
    print(f"files={len(paths)} interesting_fstrings={total}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
