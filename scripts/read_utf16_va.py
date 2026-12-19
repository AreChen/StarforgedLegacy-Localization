"""Read one or more null-terminated UTF-16 strings at PE virtual addresses."""

from __future__ import annotations

import argparse
from pathlib import Path

import pefile


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("image", type=Path)
    parser.add_argument("addresses", nargs="+", type=lambda value: int(value, 0))
    args = parser.parse_args()
    pe = pefile.PE(str(args.image), fast_load=True)
    image_base = pe.OPTIONAL_HEADER.ImageBase
    raw = args.image.read_bytes()
    for address in args.addresses:
        rva = address - image_base
        section = next(
            (
                item
                for item in pe.sections
                if item.VirtualAddress <= rva < item.VirtualAddress + max(item.Misc_VirtualSize, item.SizeOfRawData)
            ),
            None,
        )
        if section is None:
            print(f"{address:#x}: <not in image>")
            continue
        offset = section.PointerToRawData + (rva - section.VirtualAddress)
        end = offset
        while end + 1 < len(raw) and raw[end : end + 2] != b"\x00\x00":
            end += 2
        value = raw[offset:end].decode("utf-16le", errors="replace")
        print(f"{address:#x} file+{offset:#x}: {value!r}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
