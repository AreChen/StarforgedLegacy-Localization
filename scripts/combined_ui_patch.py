"""Apply raw FString and Blueprint localized TextConst mappings together.

Cooked Widget Blueprints commonly contain both serialized FStrings and
``EX_TextConst`` operands in the same UEXP.  Applying the two mapping types in
separate passes would invalidate the later pass's offsets whenever a CJK
replacement changes the payload size.  This module validates both mapping
sets against the original asset, rebuilds each UEXP once, and updates the
multi-export UAsset serial map with the combined per-export deltas.
"""

from __future__ import annotations

import argparse
import json
import shutil
import struct
from pathlib import Path

try:
    from .asset_size import export_index_for_range, patch_uasset_serial_size, read_export_layouts
    from .blueprint_bytecode import parse_blueprint_bytecode
    from .raw_fstring import _load_mappings as load_raw_mappings
    from .raw_fstring import encode_serialized_value, read_serialized_value
    from .textconst import (
        _encode_operand,
        _find_script_size_pair,
        _load_mappings as load_textconst_mappings,
    )
    from .textconst import parse_localized_textconst
except ImportError:  # Direct execution: python scripts/combined_ui_patch.py ...
    from asset_size import export_index_for_range, patch_uasset_serial_size, read_export_layouts
    from blueprint_bytecode import parse_blueprint_bytecode
    from raw_fstring import _load_mappings as load_raw_mappings
    from raw_fstring import encode_serialized_value, read_serialized_value
    from textconst import (
        _encode_operand,
        _find_script_size_pair,
        _load_mappings as load_textconst_mappings,
    )
    from textconst import parse_localized_textconst


def _safe_asset(root: Path, relative: str) -> Path:
    candidate = (root / relative.replace("/", "\\")).resolve()
    try:
        candidate.relative_to(root.resolve())
    except ValueError as exc:
        raise ValueError(f"asset path escapes input root: {relative}") from exc
    return candidate


def _copy_companions(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    for suffix in (".uasset", ".uexp", ".ubulk", ".uptnl"):
        companion = source.with_suffix(suffix)
        if companion.is_file():
            shutil.copy2(companion, destination.with_suffix(suffix))


def _find_code_relocations(
    data: bytes,
    script_start: int,
    storage_size: int,
    memory_size: int,
    replacements: list[tuple[int, int, bytes, str, int]],
) -> list[tuple[int, int]]:
    """Return ``(raw_field_offset, relocated_value)`` pairs for one script.

    Code addresses in cooked Blueprint bytecode use the deserialized memory
    layout, while the localized TextConst replacement is made in the raw
    serialized stream.  The parser bridges those two layouts and lets every
    jump/skip/context address move with the expressions before its target.
    """

    script_end = script_start + storage_size
    bytecode = parse_blueprint_bytecode(data[script_start:script_end])
    if bytecode.storage_size != storage_size or bytecode.memory_size != memory_size:
        raise ValueError(
            "Blueprint bytecode layout mismatch: "
            f"asset reports memory={memory_size}, storage={storage_size}; "
            f"parser found memory={bytecode.memory_size}, storage={bytecode.storage_size}"
        )

    memory_deltas: dict[int, int] = {}
    for start, end, replacement, kind, _export_index in replacements:
        if not (script_start <= start and end <= script_end):
            continue
        if kind != "textconst":
            raise ValueError(
                "raw FString mapping falls inside Blueprint bytecode; refusing "
                f"to relocate an unrecognized serialized operand at {start}:{end}"
            )
        raw_start = start - script_start
        raw_end = end - script_start
        matches = [
            textconst
            for textconst in bytecode.textconsts
            if textconst.raw_start <= raw_start and raw_end <= textconst.raw_end
        ]
        if len(matches) != 1:
            raise ValueError(
                "localized TextConst mapping is not contained by exactly one "
                f"Blueprint expression at raw script range {raw_start}:{raw_end}"
            )
        textconst = matches[0]
        delta = len(replacement) - (end - start)
        memory_deltas[textconst.memory_end] = memory_deltas.get(textconst.memory_end, 0) + delta

    if not memory_deltas:
        return []

    boundaries = sorted(memory_deltas.items())
    relocations: list[tuple[int, int]] = []
    for field in bytecode.code_fields:
        if field.value > memory_size:
            continue
        relocated = field.value + sum(
            delta for memory_end, delta in boundaries if field.value >= memory_end
        )
        if relocated != field.value:
            if not 0 <= relocated <= 0xFFFFFFFF:
                raise ValueError(
                    f"relocated Blueprint code address is out of range: {field.value} -> {relocated}"
                )
            relocations.append((script_start + field.raw_offset, relocated))
    return relocations


def _load_json_mappings(path: Path, loader) -> list[dict]:
    return loader(path.resolve())


def apply_mappings(
    root: Path,
    raw_mapping_path: Path,
    textconst_mapping_path: Path,
    output: Path,
) -> tuple[int, int]:
    raw_mappings = _load_json_mappings(raw_mapping_path, load_raw_mappings)
    textconst_mappings = _load_json_mappings(textconst_mapping_path, load_textconst_mappings)

    grouped: dict[str, dict[str, list[dict]]] = {}
    for mapping in raw_mappings:
        relative = mapping["asset"]
        if not relative.casefold().endswith(".uexp"):
            raise ValueError(f"raw FString mapping must target .uexp: {relative}")
        grouped.setdefault(relative, {"raw": [], "textconst": []})["raw"].append(mapping)
    for mapping in textconst_mappings:
        relative = mapping["asset"]
        if not relative.casefold().endswith(".uexp"):
            raise ValueError(f"localized TextConst mapping must target .uexp: {relative}")
        grouped.setdefault(relative, {"raw": [], "textconst": []})["textconst"].append(mapping)

    root = root.resolve()
    output = output.resolve()
    if root == output:
        raise ValueError("output must be different from input")
    output.mkdir(parents=True, exist_ok=True)
    script_objects = root / "scriptobjects.bin"
    if script_objects.is_file():
        shutil.copy2(script_objects, output / "scriptobjects.bin")

    raw_changed = 0
    textconst_changed = 0
    for relative, categories in sorted(grouped.items()):
        source_path = _safe_asset(root, relative)
        if not source_path.is_file():
            raise FileNotFoundError(f"mapped asset not found: {source_path}")
        data = source_path.read_bytes()
        source_uasset = source_path.with_suffix(".uasset")
        if not source_uasset.is_file():
            raise FileNotFoundError(f"mapped asset is missing UAsset companion: {source_uasset}")
        export_layouts = read_export_layouts(source_uasset, len(data))
        uasset_size = source_uasset.stat().st_size

        replacements: list[tuple[int, int, bytes, str, int]] = []
        export_deltas: dict[int, int] = {}
        script_ranges_by_export: dict[int, list[tuple[int, int]]] = {}
        seen_offsets: set[int] = set()

        for mapping in categories["raw"]:
            offset = mapping["offset"]
            if offset in seen_offsets:
                raise ValueError(f"duplicate mapping offset in {relative}: {offset}")
            seen_offsets.add(offset)
            value = read_serialized_value(data, offset)
            if value.text != mapping["source"]:
                raise ValueError(
                    f"raw source mismatch at {relative}:{offset}: "
                    f"asset has {value.text!r}, mapping has {mapping['source']!r}"
                )
            start = value.start - 4
            end = value.end
            replacement = encode_serialized_value(mapping["target"], value.encoding)
            kind = "raw"
            raw_changed += 1

            export_index = export_index_for_range(export_layouts, uasset_size, start, end)
            export_deltas[export_index] = export_deltas.get(export_index, 0) + len(replacement) - (end - start)
            replacements.append((start, end, replacement, kind, export_index))

        for mapping in categories["textconst"]:
            offset = mapping["offset"]
            if offset in seen_offsets:
                raise ValueError(f"duplicate mapping offset in {relative}: {offset}")
            seen_offsets.add(offset)
            parsed = parse_localized_textconst(data, offset, mapping["source"])
            start = offset - 1  # replace EX_StringConst while retaining EX_TextConst and type
            end = parsed["source_end"]
            replacement = _encode_operand(mapping["target"])
            kind = "textconst"
            textconst_changed += 1

            export_index = export_index_for_range(export_layouts, uasset_size, start, end)
            export_deltas[export_index] = export_deltas.get(export_index, 0) + len(replacement) - (end - start)
            replacements.append((start, end, replacement, kind, export_index))
            script_ranges_by_export.setdefault(export_index, []).append((start, end))

        script_size_updates: list[tuple[int, int, int, int, list[tuple[int, int]]]] = []
        for export_index, textconst_ranges in script_ranges_by_export.items():
            layout = export_layouts[export_index]
            export_start = 4 + layout.serial_offset - uasset_size
            export_end = export_start + layout.serial_size
            try:
                size_offset, memory_size, storage_size = _find_script_size_pair(
                    data,
                    export_start,
                    export_end,
                    textconst_ranges,
                )
            except ValueError as exc:
                # EX_TextConst is also valid in serialized widget properties
                # (for example the pause-menu FText defaults), where there is
                # no StructExport bytecode-size pair to update.  The per-export
                # SerialSize/SerialOffset patch below still accounts for the
                # operand delta.  Keep rejecting genuinely ambiguous script
                # layouts; only the explicit no-candidate case is property data.
                if not str(exc).startswith("cannot locate unambiguous StructExport bytecode sizes"):
                    raise
                print(f"NOTE\ttextconst outside StructExport bytecode\texport={relative}:{export_index}")
                continue
            script_start = size_offset + 8
            script_end = script_start + storage_size
            script_delta = sum(
                len(replacement) - (end - start)
                for start, end, replacement, _kind, replacement_export in replacements
                if replacement_export == export_index and script_start <= start and end <= script_end
            )
            relocations = _find_code_relocations(
                data,
                script_start,
                storage_size,
                memory_size,
                [
                    replacement
                    for replacement in replacements
                    if replacement[4] == export_index
                ],
            )
            if script_delta or relocations:
                script_size_updates.append(
                    (size_offset, memory_size, storage_size, script_delta, relocations)
                )

        rebuilt = bytearray()
        cursor = 0
        for start, end, replacement, _kind, _export_index in sorted(replacements):
            if start < cursor:
                raise ValueError(f"overlapping mapping in {relative}:{start}")
            rebuilt.extend(data[cursor:start])
            rebuilt.extend(replacement)
            cursor = end
        rebuilt.extend(data[cursor:])

        for size_offset, memory_size, storage_size, script_delta, relocations in script_size_updates:
            shift_before = sum(
                len(replacement) - (end - start)
                for start, end, replacement, _kind, _export_index in replacements
                if start < size_offset
            )
            patched_offset = size_offset + shift_before
            struct.pack_into("<i", rebuilt, patched_offset, memory_size + script_delta)
            struct.pack_into("<i", rebuilt, patched_offset + 4, storage_size + script_delta)
            for raw_field_offset, relocated_value in relocations:
                field_shift_before = sum(
                    len(replacement) - (end - start)
                    for start, end, replacement, _kind, _export_index in replacements
                    if start < raw_field_offset
                )
                struct.pack_into(
                    "<I",
                    rebuilt,
                    raw_field_offset + field_shift_before,
                    relocated_value,
                )

        destination = output / Path(relative.replace("/", "\\"))
        _copy_companions(source_path, destination)
        patch_uasset_serial_size(
            source_uasset,
            destination.with_suffix(".uasset"),
            len(data),
            len(rebuilt),
            export_deltas,
        )
        destination.with_suffix(".uexp").parent.mkdir(parents=True, exist_ok=True)
        destination.with_suffix(".uexp").write_bytes(rebuilt)
        print(
            f"CHANGED\traw={len(categories['raw'])}\ttextconst={len(categories['textconst'])}\t{relative}"
        )

    print(
        f"SUMMARY\tassets={len(grouped)}\traw={raw_changed}\ttextconst={textconst_changed}\toutput={output}"
    )
    return raw_changed, textconst_changed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("raw_mapping", type=Path)
    parser.add_argument("textconst_mapping", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = args.root.resolve()
    if not root.is_dir():
        raise SystemExit(f"input directory not found: {root}")
    apply_mappings(
        root,
        args.raw_mapping.resolve(),
        args.textconst_mapping.resolve(),
        args.output.resolve(),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
