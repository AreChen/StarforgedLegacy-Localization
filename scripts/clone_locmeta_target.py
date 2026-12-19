"""Clone a UE localization target metadata file with a different locres path."""

from __future__ import annotations

import argparse
import struct
from pathlib import Path


def clone(source: Path, output: Path, old_path: str, new_path: str) -> None:
    source = source.resolve()
    output = output.resolve()
    if source == output:
        raise ValueError("refusing to overwrite the source locmeta")
    data = source.read_bytes()
    old = old_path.encode("ascii") + b"\x00"
    new = new_path.encode("ascii") + b"\x00"
    marker = data.find(old)
    if marker < 4:
        raise ValueError(f"locres path not found: {old_path}")
    length = struct.unpack_from("<I", data, marker - 4)[0]
    if length != len(old):
        raise ValueError(f"unexpected serialized path length {length} != {len(old)}")
    patched = data[: marker - 4]
    patched += struct.pack("<I", len(new))
    patched += new
    patched += data[marker + len(old) :]
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(patched)

    check = output.read_bytes()
    check_marker = check.find(new)
    if check_marker < 4 or struct.unpack_from("<I", check, check_marker - 4)[0] != len(new):
        raise ValueError("locmeta read-back path check failed")
    if old in check:
        raise ValueError("old locres path remains in cloned locmeta")
    print(f"VERIFIED locmeta={output} path={new_path} bytes={len(check)}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--old-path", default="en/Engine.locres")
    parser.add_argument("--new-path", default="en/Game.locres")
    args = parser.parse_args()
    clone(args.source, args.output, args.old_path, args.new_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
