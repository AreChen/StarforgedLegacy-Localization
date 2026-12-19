"""Print null-delimited PDB strings containing a search term."""

from __future__ import annotations

import argparse
import mmap
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("pdb", type=Path)
    parser.add_argument("term")
    parser.add_argument("--limit", type=int, default=300)
    args = parser.parse_args()
    needle = args.term.encode("ascii")
    seen: set[bytes] = set()
    with args.pdb.open("rb") as stream, mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as data:
        cursor = 0
        while len(seen) < args.limit:
            hit = data.find(needle, cursor)
            if hit < 0:
                break
            start = data.rfind(b"\0", 0, hit) + 1
            end = data.find(b"\0", hit)
            if end < 0:
                break
            value = data[start:end]
            if value not in seen and all(32 <= byte < 127 for byte in value):
                seen.add(value)
                print(value.decode("ascii", errors="replace"))
            cursor = hit + len(needle)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
