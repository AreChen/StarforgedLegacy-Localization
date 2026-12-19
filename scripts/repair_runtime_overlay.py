"""Repair the run-statistics runtime overlay from a verified legacy root.

This narrow follow-up patch fixes two independent runtime lookup issues:

* the asset at ``StringTables/ST_UI`` carries the wrong internal table ID
  (``ST_TextFormats``), so FText string-table entries used by WBP_RunStats
  resolve to Unreal's missing-entry placeholder;
* the current formal DataTable root still contains the visible labels
  ``Speed`` and ``Rotation Speed``.

The script copies the caller-provided legacy root to a separate output and
only rewrites the explicitly identified assets.  It never opens or writes the
live game container.
"""

from __future__ import annotations

import argparse
import shutil
import struct
from pathlib import Path

try:
    from .asset_size import export_index_for_range, patch_uasset_serial_size, read_export_layouts
    from .raw_fstring import encode_serialized_value, read_serialized_value
    from .stringtable import _encode_string, parse_string_table
except ImportError:  # Direct execution: python scripts/repair_runtime_overlay.py ...
    from asset_size import export_index_for_range, patch_uasset_serial_size, read_export_layouts
    from raw_fstring import encode_serialized_value, read_serialized_value
    from stringtable import _encode_string, parse_string_table


ATTRIBUTE_RULES = (
    "Untitled_Space_Game/Content/SpaceGame/DataTables/UI/DT_AttributeDisplayRules.uexp"
)

RAW_FIXES = (
    (ATTRIBUTE_RULES, 6185, "Speed", "速度"),
    (ATTRIBUTE_RULES, 35596, "Rotation Speed", "转向速度"),
)

TABLE_FIXES = (
    (
        "Untitled_Space_Game/Content/SpaceGame/StringTables/ST_UI.uexp",
        "ST_TextFormats",
        "ST_UI",
        (("Money", "信用点"),),
    ),
    (
        "Untitled_Space_Game/Content/SpaceGame/StringTables/ST_Rewards.uexp",
        "ST_Rewards",
        "ST_Rewards",
        (("Currency.Credits", "信用点"),),
    ),
)


def _safe_path(root: Path, relative: str) -> Path:
    candidate = (root / relative.replace("/", "\\")).resolve()
    try:
        candidate.relative_to(root.resolve())
    except ValueError as exc:
        raise ValueError(f"asset path escapes root: {relative}") from exc
    return candidate


def _patch_raw_assets(input_root: Path, output_root: Path) -> int:
    grouped: dict[str, list[tuple[int, str, str]]] = {}
    for asset, offset, source, target in RAW_FIXES:
        grouped.setdefault(asset, []).append((offset, source, target))

    changed = 0
    for relative, mappings in grouped.items():
        source_path = _safe_path(input_root, relative)
        target_path = _safe_path(output_root, relative)
        source_uasset = source_path.with_suffix(".uasset")
        target_uasset = target_path.with_suffix(".uasset")
        if not source_path.is_file() or not source_uasset.is_file():
            raise FileNotFoundError(f"missing raw asset companions: {relative}")

        data = source_path.read_bytes()
        layouts = read_export_layouts(source_uasset, len(data))
        uasset_size = source_uasset.stat().st_size
        replacements: list[tuple[int, int, bytes]] = []
        export_deltas: dict[int, int] = {}
        seen_offsets: set[int] = set()

        for offset, source, target in mappings:
            if offset in seen_offsets:
                raise ValueError(f"duplicate raw mapping offset: {relative}:{offset}")
            seen_offsets.add(offset)
            value = read_serialized_value(data, offset)
            if value.text != source:
                raise ValueError(
                    f"raw source mismatch at {relative}:{offset}: "
                    f"asset has {value.text!r}, mapping has {source!r}"
                )
            replacement = encode_serialized_value(target, value.encoding)
            start = value.start - 4
            end = value.end
            export_index = export_index_for_range(layouts, uasset_size, start, end)
            export_deltas[export_index] = export_deltas.get(export_index, 0) + len(replacement) - (end - start)
            replacements.append((start, end, replacement))

        rebuilt = bytearray()
        cursor = 0
        for start, end, replacement in sorted(replacements):
            if start < cursor:
                raise ValueError(f"overlapping raw mapping at {relative}:{start}")
            rebuilt.extend(data[cursor:start])
            rebuilt.extend(replacement)
            cursor = end
        rebuilt.extend(data[cursor:])

        target_path.write_bytes(rebuilt)
        patch_uasset_serial_size(
            source_uasset,
            target_uasset,
            len(data),
            len(rebuilt),
            export_deltas,
        )

        for offset, _source, target in mappings:
            shift = sum(
                len(replacement) - (end - start)
                for start, end, replacement in replacements
                if start < offset - 4
            )
            verified = read_serialized_value(rebuilt, offset + shift)
            if verified.text != target:
                raise ValueError(
                    f"raw verification failed at {relative}:{offset}: "
                    f"{verified.text!r} != {target!r}"
                )
            changed += 1
        print(f"RAW\t{len(mappings)}\t{relative}")
    return changed


def _patch_table(
    input_root: Path,
    output_root: Path,
    relative: str,
    expected_name: str,
    target_name: str,
    aliases: tuple[tuple[str, str], ...],
) -> None:
    source_path = _safe_path(input_root, relative)
    target_path = _safe_path(output_root, relative)
    source_uasset = source_path.with_suffix(".uasset")
    target_uasset = target_path.with_suffix(".uasset")
    if not source_path.is_file() or not source_uasset.is_file():
        raise FileNotFoundError(f"missing StringTable companions: {relative}")

    original = source_path.read_bytes()
    table = parse_string_table(original)
    if table.table_name != expected_name:
        raise ValueError(
            f"unexpected StringTable ID at {relative}: "
            f"{table.table_name!r} != {expected_name!r}"
        )
    existing = {entry.key for entry in table.entries}
    collisions = [key for key, _value in aliases if key in existing]
    if collisions:
        raise ValueError(f"StringTable aliases already exist at {relative}: {collisions}")

    encoded_name = _encode_string(target_name, "utf-8")
    name_start = table.table_string.length_offset
    name_end = table.table_string.end_offset
    body_without_name = original[name_end : table.body_offset]
    rebuilt = bytearray(original[:name_start])
    rebuilt.extend(encoded_name)
    new_count_offset = name_start + len(encoded_name)
    rebuilt.extend(body_without_name)
    struct.pack_into("<i", rebuilt, new_count_offset, len(table.entries) + len(aliases))
    for key, value in aliases:
        rebuilt.extend(_encode_string(key, "utf-8"))
        rebuilt.extend(_encode_string(value, "utf-16-le"))
    rebuilt.extend(original[table.body_offset:])

    target_path.write_bytes(rebuilt)
    patch_uasset_serial_size(
        source_uasset,
        target_uasset,
        len(original),
        len(rebuilt),
    )

    verified = parse_string_table(rebuilt)
    if verified.table_name != target_name:
        raise ValueError(f"StringTable ID verification failed at {relative}")
    values = {entry.key: entry.value for entry in verified.entries}
    for key, value in aliases:
        if values.get(key) != value:
            raise ValueError(
                f"StringTable alias verification failed at {relative}: "
                f"{key!r} -> {values.get(key)!r}, expected {value!r}"
            )
    print(
        f"TABLE\t{relative}\tname={expected_name}->{target_name}\t"
        f"entries={len(table.entries)}->{len(verified.entries)}\t"
        f"bytes={len(original)}->{len(rebuilt)}"
    )


def repair(input_root: Path, output_root: Path) -> None:
    input_root = input_root.resolve()
    output_root = output_root.resolve()
    if not input_root.is_dir():
        raise FileNotFoundError(input_root)
    if output_root == input_root or output_root.is_relative_to(input_root):
        raise ValueError("output must be outside the input root")
    if output_root.exists():
        raise FileExistsError(output_root)

    shutil.copytree(input_root, output_root)
    raw_count = _patch_raw_assets(input_root, output_root)
    for relative, expected_name, target_name, aliases in TABLE_FIXES:
        _patch_table(input_root, output_root, relative, expected_name, target_name, aliases)
    print(f"SUMMARY\traw={raw_count}\ttables={len(TABLE_FIXES)}\toutput={output_root}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    repair(args.input, args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
