"""Disassemble a PE virtual address using the local Capstone/pefile runtime."""

from __future__ import annotations

import argparse
from pathlib import Path

import capstone
import pefile


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("image", type=Path)
    parser.add_argument("address", type=lambda value: int(value, 0))
    parser.add_argument("--count", type=int, default=256)
    parser.add_argument("--bytes", type=int, default=8192)
    args = parser.parse_args()

    pe = pefile.PE(str(args.image), fast_load=True)
    image_base = pe.OPTIONAL_HEADER.ImageBase
    rva = args.address - image_base
    section = next(
        (
            item
            for item in pe.sections
            if item.VirtualAddress <= rva < item.VirtualAddress + max(item.Misc_VirtualSize, item.SizeOfRawData)
        ),
        None,
    )
    if section is None:
        raise SystemExit(f"address {args.address:#x} is not inside an image section")
    file_offset = section.PointerToRawData + (rva - section.VirtualAddress)
    data = args.image.read_bytes()[file_offset : file_offset + args.bytes]
    decoder = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    decoder.detail = False
    for index, instruction in enumerate(decoder.disasm(data, args.address)):
        print(f"{instruction.address:#x}: {instruction.mnemonic:<8} {instruction.op_str}")
        if index + 1 >= args.count:
            break
        if instruction.mnemonic == "ret":
            break
    print(f"section={section.Name.rstrip(bytes([0])).decode(errors='replace')} file_offset={file_offset:#x} rva={rva:#x}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
