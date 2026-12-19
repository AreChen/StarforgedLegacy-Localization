"""Read direct S_PUB32 symbols from a Microsoft PDB MSF stream.

The StarBorn shipping PDB is too large for generic text search to recover
addresses reliably.  This small reader keeps the operation read-only and
prints only public symbols whose mangled names contain the requested terms.
It intentionally fails closed on an unexpected MSF directory instead of
guessing a stream offset.
"""

from __future__ import annotations

import argparse
import math
import struct
from pathlib import Path


MSF_SIGNATURE = b"Microsoft C/C++ MSF 7.00\r\n\x1aDS\x00\x00\x00"
S_PUB32 = 0x110E


def _read_msf_stream(data: bytes, stream_number: int) -> bytes:
    if data[:32] != MSF_SIGNATURE:
        raise ValueError("not an MSF 7.00 PDB")
    page_size, _free_map, page_count, directory_size, _reserved, block_map = struct.unpack_from(
        "<6I", data, 32
    )
    if page_size < 512 or page_size & (page_size - 1) or page_count * page_size > len(data):
        raise ValueError("invalid MSF page geometry")
    directory_pages = math.ceil(directory_size / page_size)
    map_end = block_map * page_size + directory_pages * 4
    if map_end > len(data):
        raise ValueError("MSF block map is outside the file")
    directory_block_numbers = struct.unpack_from(
        f"<{directory_pages}I", data, block_map * page_size
    )
    directory = b"".join(
        data[page * page_size : (page + 1) * page_size] for page in directory_block_numbers
    )[:directory_size]
    if len(directory) < 4:
        raise ValueError("truncated MSF directory")
    stream_count = struct.unpack_from("<I", directory, 0)[0]
    sizes_start = 4
    sizes_end = sizes_start + stream_count * 4
    if stream_number < 0 or stream_number >= stream_count or sizes_end > len(directory):
        raise ValueError(f"stream {stream_number} is not in the PDB directory")
    sizes = struct.unpack_from(f"<{stream_count}I", directory, sizes_start)
    cursor = sizes_end
    block_lists: list[tuple[int, ...]] = []
    for size in sizes:
        if size == 0xFFFFFFFF:
            block_lists.append(())
            continue
        page_total = math.ceil(size / page_size)
        end = cursor + page_total * 4
        if end > len(directory):
            raise ValueError("truncated MSF stream block list")
        blocks = struct.unpack_from(f"<{page_total}I", directory, cursor) if page_total else ()
        block_lists.append(blocks)
        cursor = end
    size = sizes[stream_number]
    if size == 0xFFFFFFFF:
        raise ValueError(f"stream {stream_number} is deleted")
    return b"".join(
        data[page * page_size : (page + 1) * page_size]
        for page in block_lists[stream_number]
    )[:size]


def iter_public_symbols(stream: bytes):
    cursor = 0
    while cursor + 4 <= len(stream):
        record_start = cursor
        length, record_type = struct.unpack_from("<HH", stream, cursor)
        record_end = cursor + 2 + length
        if length < 2 or record_end > len(stream):
            break
        if record_type == S_PUB32 and length >= 14:
            flags, offset, segment = struct.unpack_from("<IIH", stream, cursor + 4)
            name_start = cursor + 14
            name_end = stream.find(b"\x00", name_start, record_end)
            if name_end >= 0:
                try:
                    name = stream[name_start:name_end].decode("ascii")
                except UnicodeDecodeError:
                    name = ""
                if name:
                    yield name, flags, offset, segment, record_start
        cursor = record_end


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdb", type=Path)
    parser.add_argument("terms", nargs="+", help="case-insensitive substrings in mangled symbols")
    parser.add_argument("--stream", type=int, default=11)
    args = parser.parse_args()
    terms = tuple(term.casefold() for term in args.terms)
    stream = _read_msf_stream(args.pdb.read_bytes(), args.stream)
    matches = 0
    for name, flags, offset, segment, record_start in iter_public_symbols(stream):
        if any(term in name.casefold() for term in terms):
            print(
                f"{name}\tflags={flags:#x}\toffset={offset:#x}\tsegment={segment}"
                f"\tstream+{record_start:#x}"
            )
            matches += 1
    print(f"stream={args.stream} bytes={len(stream)} matches={matches}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
