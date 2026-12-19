"""HISTORICAL FAILED EXPERIMENT: not part of the v19+ release pipeline.

Do not use this to fix Chinese glyphs; preserve the whole original cooked
DroidSansFallback payload instead. Retained only to explain v17 regressions.

Copy selected glyph outlines from a donor UFont into a TrueType UFont.

Unreal ``.ufont`` files in this project contain a four-byte cooked-font
prefix followed by a regular sfnt font.  The localization font replacement
is TrueType, while the original display font is CFF, so the selected donor
outline is converted to a TrueType glyph and scaled to the replacement
font's units-per-em.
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
DEFAULT_CODEPOINT = 0x25CA


def _load_font(path: Path) -> tuple[TTFont, bytes]:
    raw = path.read_bytes()
    if len(raw) <= PREFIX_SIZE:
        raise ValueError(f"{path}: file is too small to be a UFont")
    declared_size = int.from_bytes(raw[:PREFIX_SIZE], "little")
    if declared_size != len(raw) - 8:
        raise ValueError(
            f"{path}: UFont length prefix is {declared_size}, expected {len(raw) - 8}"
        )
    font = TTFont(io.BytesIO(raw[PREFIX_SIZE:]), recalcBBoxes=False, recalcTimestamp=False)
    sfnt_end = max(table.offset + table.length for table in font.reader.tables.values())
    suffix = raw[PREFIX_SIZE + sfnt_end :]
    return font, suffix


def _unicode_cmap(font: TTFont) -> dict[int, str]:
    cmap: dict[int, str] = {}
    for table in font["cmap"].tables:
        if table.isUnicode():
            cmap.update(table.cmap)
    return cmap


def _copy_glyph(base: TTFont, donor: TTFont, codepoint: int) -> str:
    donor_cmap = _unicode_cmap(donor)
    source_name = donor_cmap.get(codepoint)
    if source_name is None:
        raise ValueError(f"donor has no Unicode mapping for U+{codepoint:04X}")

    glyph_name = f"uni{codepoint:04X}"
    base_order = base.getGlyphOrder()
    if glyph_name in base_order:
        raise ValueError(f"base already contains reserved glyph name {glyph_name}")

    donor_upm = int(donor["head"].unitsPerEm)
    base_upm = int(base["head"].unitsPerEm)
    scale = base_upm / donor_upm
    pen = TTGlyphPen(None)
    donor.getGlyphSet()[source_name].draw(
        TransformPen(pen, (scale, 0, 0, scale, 0, 0))
    )
    glyph = pen.glyph()
    base["glyf"][glyph_name] = glyph
    glyph.recalcBounds(base["glyf"])

    donor_width, _ = donor["hmtx"][source_name]
    base["hmtx"][glyph_name] = (round(donor_width * scale), 0)
    if "vmtx" in base and "vhea" in base:
        # Unreal's Slate font preprocessor reads vertical metrics as well as
        # horizontal metrics.  A newly appended glyph must have a vmtx entry;
        # otherwise the existing vhea count points past the serialized table.
        vertical_source = "uni25C8" if "uni25C8" in base["vmtx"].metrics else base_order[0]
        base["vmtx"][glyph_name] = base["vmtx"][vertical_source]
        base["vhea"].numberOfVMetrics = len(base.getGlyphOrder())
    for table in base["cmap"].tables:
        if table.isUnicode():
            table.cmap[codepoint] = glyph_name

    base["maxp"].numGlyphs = len(base.getGlyphOrder())
    return glyph_name


def merge_font(base_path: Path, donor_path: Path, output_path: Path, codepoints: list[int]) -> None:
    base, base_suffix = _load_font(base_path)
    donor, _ = _load_font(donor_path)
    if "glyf" not in base or "hmtx" not in base:
        raise ValueError(f"{base_path}: base font is not a TrueType glyf font")
    if "CFF " not in donor:
        raise ValueError(f"{donor_path}: donor font is not a CFF font")

    copied: list[tuple[int, str]] = []
    for codepoint in codepoints:
        copied.append((codepoint, _copy_glyph(base, donor, codepoint)))

    output = io.BytesIO()
    base.save(output, reorderTables=False)
    sfnt = output.getvalue()
    # The cooked UFont wrapper stores the payload length minus its 8-byte
    # wrapper header in the first four bytes.  FontTools changes the sfnt
    # length when a glyph is added, so retaining the base prefix makes UE
    # reject the entire font face at runtime.
    # Preserve the original cooked-font trailer.  It is outside the sfnt
    # table directory but is part of Unreal's UFont payload; dropping it
    # makes the runtime read past the font and can trigger a huge allocation.
    result = struct.pack("<I", len(sfnt) + len(base_suffix) - 4) + sfnt + base_suffix
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(result)

    readback, _ = _load_font(output_path)
    cmap = _unicode_cmap(readback)
    for codepoint, requested_name in copied:
        actual_name = cmap.get(codepoint)
        if actual_name is None:
            raise ValueError(
                f"{output_path}: read-back lost the Unicode mapping for U+{codepoint:04X} "
                f"(requested glyph {requested_name!r})"
            )
        glyph = readback["glyf"][actual_name]
        if glyph.xMin == glyph.xMax or glyph.yMin == glyph.yMax:
            raise ValueError(f"{output_path}: U+{codepoint:04X} has an empty outline")

    print(
        f"{output_path}\t" + ", ".join(f"U+{cp:04X}->{name}" for cp, name in copied)
    )


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path, help="replacement TrueType UFont")
    parser.add_argument("donor", type=Path, help="original CFF UFont containing the glyph")
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--codepoint",
        action="append",
        type=lambda value: int(value, 0),
        dest="codepoints",
        help="Unicode code point to copy; may be repeated (default: U+25CA)",
    )
    args = parser.parse_args()
    codepoints = args.codepoints or [DEFAULT_CODEPOINT]
    merge_font(args.base, args.donor, args.output, codepoints)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
