"""Show nearby null-delimited strings around exact PDB string matches."""

from __future__ import annotations

import argparse
import mmap
from pathlib import Path


def decode(value: bytes) -> str:
    if not value:
        return "<empty>"
    if all(32 <= byte < 127 for byte in value):
        return value.decode("ascii", errors="replace")
    return f"<non-ascii:{len(value)} bytes>"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("pdb", type=Path)
    parser.add_argument("term")
    parser.add_argument("--before", type=int, default=12)
    parser.add_argument("--after", type=int, default=24)
    parser.add_argument("--limit", type=int, default=20)
    args = parser.parse_args()
    needle = args.term.encode("ascii")
    with args.pdb.open("rb") as stream, mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as data:
        cursor = 0
        count = 0
        while count < args.limit:
            hit = data.find(needle, cursor)
            if hit < 0:
                break
            start = data.rfind(b"\0", 0, hit) + 1
            end = data.find(b"\0", hit)
            if end < 0:
                break
            if data[start:end] == needle:
                values: list[str] = []
                left = start
                for _ in range(args.before):
                    previous_end = left - 1
                    previous_start = data.rfind(b"\0", 0, previous_end) + 1
                    if previous_start >= left:
                        break
                    values.append(decode(data[previous_start:previous_end]))
                    left = previous_start
                values.reverse()
                values.append(decode(data[start:end]))
                right = end + 1
                for _ in range(args.after):
                    next_end = data.find(b"\0", right)
                    if next_end < 0:
                        break
                    values.append(decode(data[right:next_end]))
                    right = next_end + 1
                print(f"MATCH file+{hit:#x}")
                print("\n".join(f"  {index:02d}: {value}" for index, value in enumerate(values)))
                print()
                count += 1
            cursor = hit + len(needle)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
