"""Filter binary string candidates down to exact serialized UE FStrings."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

try:
    from .raw_fstring import read_serialized_value
except ImportError:  # Direct execution: python scripts/inventory_serialized_strings.py ...
    from raw_fstring import read_serialized_value


def _serialized_occurrences(data: bytes, value) -> list[int]:
    """Return every exact occurrence of one serialized FString in an asset."""

    needle = data[value.start - 4 : value.end]
    occurrences: list[int] = []
    cursor = 0
    while True:
        serialized_start = data.find(needle, cursor)
        if serialized_start < 0:
            break
        candidate_start = serialized_start + 4
        try:
            candidate = read_serialized_value(data, candidate_start)
        except ValueError:
            cursor = serialized_start + 1
            continue
        if candidate.start == candidate_start and candidate.end == serialized_start + len(needle):
            if candidate.encoding == value.encoding and candidate.text == value.text:
                occurrences.append(candidate.start)
        cursor = serialized_start + 1
    return occurrences


def inventory(
    candidates: Path,
    root: Path,
    output: Path,
    allow_prefix: bool = False,
    expand_duplicates: bool = False,
) -> int:
    count = 0
    recovered = 0
    output.parent.mkdir(parents=True, exist_ok=True)
    with candidates.open(encoding="utf-8") as source, output.open(
        "w", encoding="utf-8", newline="\n"
    ) as destination:
        for line_number, line in enumerate(source, 1):
            if not line.strip():
                continue
            record = json.loads(line)
            relative = record.get("file")
            offset = record.get("offset")
            expected = record.get("text")
            if not isinstance(relative, str) or not isinstance(offset, int):
                continue
            if not relative.casefold().endswith(".uexp"):
                continue
            path = (root / relative).resolve()
            try:
                path.relative_to(root.resolve())
                data = path.read_bytes()
                value = read_serialized_value(data, offset)
            except (OSError, ValueError):
                continue
            if expected != value.text:
                if not (allow_prefix and isinstance(expected, str) and value.text.startswith(expected)):
                    continue
                recovered += 1
            offsets = _serialized_occurrences(data, value) if expand_duplicates else [value.start]
            for recovered_offset in offsets:
                item = {
                    "asset": relative,
                    "offset": recovered_offset,
                    "source": value.text,
                    "encoding": value.encoding,
                    "candidateLine": line_number,
                }
                destination.write(json.dumps(item, ensure_ascii=False) + "\n")
                count += 1
    print(
        f"serialized={count} prefix_recovered={recovered} "
        f"expand_duplicates={expand_duplicates} output={output}"
    )
    return count


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidates", type=Path)
    parser.add_argument("root", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--allow-prefix",
        action="store_true",
        help="recover a full serialized value when binary candidate extraction split it at Unicode punctuation",
    )
    parser.add_argument(
        "--expand-duplicates",
        action="store_true",
        help="include every exact occurrence of each serialized value in an asset",
    )
    args = parser.parse_args()
    inventory(
        args.candidates.resolve(),
        args.root.resolve(),
        args.output.resolve(),
        args.allow_prefix,
        args.expand_duplicates,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
