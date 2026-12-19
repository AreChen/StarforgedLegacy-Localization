"""SUPERSEDED EXPERIMENT: not part of the v19+ release pipeline.

The v18 U+25CA diagnosis was incorrect. Do not use this for Chinese glyph
repair; preserve the whole original cooked DroidSansFallback payload.

Patch one cooked UFont glyph without reserializing the font container.

FontTools is useful for creating the replacement TrueType outline, but
rewriting the complete cooked font can change tables that Unreal's cooked
font reader expects to remain stable.  This helper reuses an existing glyph
slot and an existing cmap slot, so the output keeps the original file size,
table offsets, wrapper prefix, and trailer.
"""

from __future__ import annotations

import argparse
import io
import struct
import sys
from pathlib import Path

from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont


PREFIX_SIZE = 4
TARGET_CODEPOINT = 0x25CA
SACRIFICE_CODEPOINT = 0x25CB
CHECKSUM_MAGIC = 0xB1B0AFBA


def _sfnt_table_end(data: bytes | bytearray) -> int:
    table_count = struct.unpack_from(">H", data, 4)[0]
    return max(
        struct.unpack_from(">III", data, 12 + 16 * index + 4)[1]
        + struct.unpack_from(">III", data, 12 + 16 * index + 4)[2]
        for index in range(table_count)
    )


def _checksum(data: bytes | bytearray) -> int:
    padded = bytes(data) + b"\0" * ((-len(data)) % 4)
    return sum(struct.unpack(f">{len(padded) // 4}I", padded)) & 0xFFFFFFFF


def _load(path: Path) -> tuple[bytearray, TTFont, bytes]:
    raw = bytearray(path.read_bytes())
    if len(raw) <= PREFIX_SIZE:
        raise ValueError(f"{path}: file is too small")
    declared = int.from_bytes(raw[:PREFIX_SIZE], "little")
    if declared != len(raw) - 8:
        raise ValueError(f"{path}: length prefix {declared} != file length minus 8")
    font = TTFont(io.BytesIO(bytes(raw[PREFIX_SIZE:])), recalcBBoxes=False, recalcTimestamp=False)
    sfnt_end = max(table.offset + table.length for table in font.reader.tables.values())
    trailer = bytes(raw[PREFIX_SIZE + sfnt_end :])
    return raw, font, trailer


def _table_record(raw: bytearray, font: TTFont, tag: str) -> tuple[int, int, int]:
    table = font.reader.tables[tag]
    return PREFIX_SIZE + table.offset, table.length, table.offset


def _directory_checksum_field(raw: bytearray, font: TTFont, tag: str) -> int:
    """Return the absolute offset of a table's checksum field.

    FontTools exposes tables in offset/reader order, but this cooked font's
    directory is not in that order.  Locate the raw directory record by its
    tag and offset instead of using ``list(font.reader.tables).index(...)``.
    """

    expected_tag = tag.encode("ascii")
    expected = font.reader.tables[tag]
    table_count = struct.unpack_from(">H", raw, PREFIX_SIZE + 4)[0]
    for index in range(table_count):
        record = PREFIX_SIZE + 12 + 16 * index
        entry_tag, _, offset, length = struct.unpack_from(">4sIII", raw, record)
        if entry_tag == expected_tag and offset == expected.offset and length == expected.length:
            return record + 4
    raise ValueError(f"could not locate raw sfnt directory record for {tag!r}")


def _patch_cmap(
    raw: bytearray,
    font: TTFont,
    target_codepoint: int,
    sacrifice_codepoint: int,
    target_gid: int,
) -> None:
    cmap_abs, cmap_length, _ = _table_record(raw, font, "cmap")
    cmap = raw[cmap_abs : cmap_abs + cmap_length]
    subtable_count = struct.unpack_from(">H", cmap, 2)[0]
    found_format4 = False
    found_format12 = False

    for index in range(subtable_count):
        platform, encoding, sub_offset = struct.unpack_from(">HHI", cmap, 4 + 8 * index)
        del platform, encoding
        sub = cmap[sub_offset:]
        fmt = struct.unpack_from(">H", sub, 0)[0]
        if fmt == 4:
            seg_count = struct.unpack_from(">H", sub, 6)[0] // 2
            end_offset = 14
            start_offset = end_offset + 2 * seg_count + 2
            delta_offset = start_offset + 2 * seg_count
            range_offset = delta_offset + 2 * seg_count
            ends = struct.unpack_from(f">{seg_count}H", sub, end_offset)
            starts = struct.unpack_from(f">{seg_count}H", sub, start_offset)
            single_segment = next(
                (i for i, (start, end) in enumerate(zip(starts, ends)) if start == end == sacrifice_codepoint),
                None,
            )
            if single_segment is None or starts[single_segment] != ends[single_segment]:
                raise ValueError("format 4 cmap does not contain the expected single sacrifice segment")
            if single_segment > 0 and ends[single_segment - 1] >= target_codepoint:
                raise ValueError("format 4 target would break sorted segment order")
            if single_segment + 1 < seg_count and starts[single_segment + 1] <= target_codepoint:
                raise ValueError("format 4 target would break sorted segment order")
            if struct.unpack_from(">H", sub, range_offset + 2 * single_segment)[0] != 0:
                raise ValueError("format 4 sacrifice segment uses an unsupported range offset")
            sub_abs = cmap_abs + sub_offset
            struct.pack_into(">H", raw, sub_abs + start_offset + 2 * single_segment, target_codepoint)
            struct.pack_into(">H", raw, sub_abs + end_offset + 2 * single_segment, target_codepoint)
            delta = target_gid - target_codepoint
            if not -32768 <= delta <= 32767:
                raise ValueError("format 4 idDelta does not fit in int16")
            struct.pack_into(">h", raw, sub_abs + delta_offset + 2 * single_segment, delta)
            found_format4 = True
        elif fmt == 12:
            group_count = struct.unpack_from(">I", sub, 12)[0]
            groups = [
                struct.unpack_from(">III", sub, 16 + 12 * i)
                for i in range(group_count)
            ]
            single_group = next(
                (i for i, (start, end, _) in enumerate(groups) if start == end == sacrifice_codepoint),
                None,
            )
            if single_group is None:
                raise ValueError("format 12 cmap does not contain the expected single sacrifice group")
            if single_group > 0 and groups[single_group - 1][1] >= target_codepoint:
                raise ValueError("format 12 target would break sorted group order")
            if single_group + 1 < group_count and groups[single_group + 1][0] <= target_codepoint:
                raise ValueError("format 12 target would break sorted group order")
            sub_abs = cmap_abs + sub_offset
            struct.pack_into(">III", raw, sub_abs + 16 + 12 * single_group, target_codepoint, target_codepoint, target_gid)
            found_format12 = True

    if not found_format4 or not found_format12:
        raise ValueError("expected both Unicode cmap formats 4 and 12")


def _build_outline(base: TTFont, donor: TTFont, codepoint: int) -> bytes:
    source_name = donor.getBestCmap().get(codepoint)
    if source_name is None:
        raise ValueError(f"donor has no U+{codepoint:04X}")
    scale = base["head"].unitsPerEm / donor["head"].unitsPerEm
    pen = TTGlyphPen(None)
    donor.getGlyphSet()[source_name].draw(TransformPen(pen, (scale, 0, 0, scale, 0, 0)))
    glyph = pen.glyph()
    glyph.recalcBounds(base["glyf"])
    data = glyph.compile(base["glyf"])
    return data


def patch_font(
    base_path: Path,
    donor_path: Path,
    output_path: Path,
    target_codepoint: int,
    sacrifice_codepoint: int,
) -> None:
    raw, base, trailer = _load(base_path)
    donor_raw, donor, _ = _load(donor_path)
    del donor_raw
    if "glyf" not in base or "hmtx" not in base:
        raise ValueError(f"{base_path}: base is not a TrueType font")
    if "CFF " not in donor:
        raise ValueError(f"{donor_path}: donor is not a CFF font")

    if target_codepoint in base.getBestCmap():
        raise ValueError(f"base already maps U+{target_codepoint:04X}")

    outline = _build_outline(base, donor, target_codepoint)
    glyph_order = base.getGlyphOrder()
    used_glyphs = set(base.getBestCmap().values())
    locations = base["loca"].locations
    candidates = [
        (locations[index + 1] - locations[index], index, name)
        for index, name in enumerate(glyph_order)
        if name not in used_glyphs and locations[index + 1] - locations[index] >= len(outline)
    ]
    if not candidates:
        raise ValueError("base has no unused glyph slot large enough for the replacement outline")
    slot_size, target_gid, target_name = min(candidates)
    slot_start = locations[target_gid]
    glyf_abs, _, _ = _table_record(raw, base, "glyf")
    raw[glyf_abs + slot_start : glyf_abs + slot_start + slot_size] = outline.ljust(slot_size, b"\0")

    hmtx_abs, _, _ = _table_record(raw, base, "hmtx")
    long_metrics = base["hhea"].numberOfHMetrics
    if target_gid >= long_metrics:
        raise ValueError("reused glyph is outside the base font's long horizontal metrics")
    donor_width, _ = donor["hmtx"][donor.getBestCmap()[target_codepoint]]
    width = round(donor_width * base["head"].unitsPerEm / donor["head"].unitsPerEm)
    struct.pack_into(">HH", raw, hmtx_abs + 4 * target_gid, width, 0)
    _patch_cmap(raw, base, target_codepoint, sacrifice_codepoint, target_gid)

    sfnt_end = max(table.offset + table.length for table in base.reader.tables.values())
    head_abs, _, _ = _table_record(raw, base, "head")
    struct.pack_into(">I", raw, head_abs + 8, 0)
    for tag in ("cmap", "glyf", "hmtx", "head"):
        table_abs, table_length, table_offset = _table_record(raw, base, tag)
        checksum = _checksum(raw[table_abs : table_abs + table_length])
        del table_offset
        struct.pack_into(">I", raw, _directory_checksum_field(raw, base, tag), checksum)
    font_checksum = _checksum(raw[PREFIX_SIZE : PREFIX_SIZE + sfnt_end])
    struct.pack_into(">I", raw, head_abs + 8, (CHECKSUM_MAGIC - font_checksum) & 0xFFFFFFFF)

    if len(raw) != len(base_path.read_bytes()) or (trailer and bytes(raw[-len(trailer) :]) != trailer):
        raise ValueError("in-place patch changed the cooked font size or trailer")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(raw)

    _, readback, _ = _load(output_path)
    mapped_name = readback.getBestCmap().get(target_codepoint)
    if mapped_name is None or readback.getGlyphID(mapped_name) != target_gid:
        mapped_gid = readback.getGlyphID(mapped_name) if mapped_name is not None else None
        raise ValueError(
            f"read-back U+{target_codepoint:04X} maps to {mapped_name!r}/gid {mapped_gid}, "
            f"expected gid {target_gid}"
        )
    if sacrifice_codepoint in readback.getBestCmap():
        raise ValueError(f"read-back retained sacrificed U+{sacrifice_codepoint:04X}")
    glyph = readback["glyf"][mapped_name]
    if glyph.xMin == glyph.xMax or glyph.yMin == glyph.yMax:
        raise ValueError("read-back replacement outline is empty")
    print(f"{output_path}\tU+{target_codepoint:04X}->{mapped_name}\tgid={target_gid}\tslot={slot_size}")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("donor", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--codepoint", type=lambda value: int(value, 0), default=TARGET_CODEPOINT)
    parser.add_argument("--sacrifice-codepoint", type=lambda value: int(value, 0), default=SACRIFICE_CODEPOINT)
    args = parser.parse_args()
    patch_font(args.base, args.donor, args.output, args.codepoint, args.sacrifice_codepoint)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
