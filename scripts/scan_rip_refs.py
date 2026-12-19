"""Find common x64 RIP-relative references to selected virtual addresses."""

from __future__ import annotations

import argparse
import struct
from pathlib import Path


PATTERNS = {
    bytes.fromhex(pattern): name
    for pattern, name in (
        ("488d05", "lea rax"),
        ("488d0d", "lea rcx"),
        ("488d15", "lea rdx"),
        ("488d1d", "lea rbx"),
        ("4c8d05", "lea r8"),
        ("4c8d0d", "lea r9"),
        ("4c8d15", "lea r10"),
        ("488b05", "mov rax"),
        ("488b0d", "mov rcx"),
        ("488b15", "mov rdx"),
        ("488b1d", "mov rbx"),
        ("4c8b05", "mov r8"),
        ("4c8b0d", "mov r9"),
        ("4c8b15", "mov r10"),
    )
}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("binary", type=Path)
    parser.add_argument("targets", nargs="+", type=lambda value: int(value, 0))
    parser.add_argument("--text-raw", type=lambda value: int(value, 0), default=0x600)
    parser.add_argument("--text-end", type=lambda value: int(value, 0), default=0x7A6AA00)
    parser.add_argument("--text-va", type=lambda value: int(value, 0), default=0x140001000)
    parser.add_argument("--image-raw", type=lambda value: int(value, 0), default=0x600)
    args = parser.parse_args()
    data = args.binary.read_bytes()
    target_set = set(args.targets)
    for pattern, name in PATTERNS.items():
        cursor = args.text_raw
        while True:
            cursor = data.find(pattern, cursor, args.text_end)
            if cursor < 0 or cursor + 7 > args.text_end:
                break
            instruction_va = args.text_va + cursor - args.image_raw
            target = instruction_va + 7 + struct.unpack_from("<i", data, cursor + 3)[0]
            if target in target_set:
                print(f"{target:#x}\t{instruction_va:#x}\t{name}\tfile+{cursor:#x}")
            cursor += 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
