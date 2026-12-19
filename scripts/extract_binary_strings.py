"""Extract candidate ASCII and UTF-16LE strings from cooked Unreal assets."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path


DEFAULT_SUFFIXES = {".uasset", ".uexp", ".ubulk"}


def records(path: Path, root: Path, minimum: int, maximum: int, contains: str | None):
    data = path.read_bytes()
    patterns = (
        ("ascii", re.compile(rb"[\x20-\x7e\r\n\t]{" + str(minimum).encode() + rb",}")),
        ("utf16le", re.compile(rb"(?:[\x20-\x7e]\x00){" + str(minimum).encode() + rb",}")),
    )
    seen: set[tuple[str, str]] = set()
    for encoding, pattern in patterns:
        for match in pattern.finditer(data):
            raw = match.group(0)
            text = raw.decode("ascii" if encoding == "ascii" else "utf-16le", errors="ignore")
            if len(text) > maximum:
                continue
            if contains and contains.casefold() not in text.casefold():
                continue
            identity = (encoding, text)
            if identity in seen:
                continue
            seen.add(identity)
            yield {
                "file": path.relative_to(root).as_posix(),
                "encoding": encoding,
                "offset": match.start(),
                "text": text,
            }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--min-length", type=int, default=6)
    parser.add_argument("--max-length", type=int, default=4000)
    parser.add_argument("--contains")
    args = parser.parse_args()

    if not args.input.exists():
        raise FileNotFoundError(args.input)
    root = args.input if args.input.is_dir() else args.input.parent
    files = (
        sorted(path for path in args.input.rglob("*") if path.is_file() and path.suffix.lower() in DEFAULT_SUFFIXES)
        if args.input.is_dir()
        else [args.input]
    )
    output = args.output.open("w", encoding="utf-8", newline="\n") if args.output else sys.stdout
    count = 0
    try:
        for path in files:
            for record in records(path, root, args.min_length, args.max_length, args.contains):
                output.write(json.dumps(record, ensure_ascii=False) + "\n")
                count += 1
    finally:
        if args.output:
            output.close()
    print(f"files={len(files)} records={count}", file=sys.stderr)


if __name__ == "__main__":
    main()
