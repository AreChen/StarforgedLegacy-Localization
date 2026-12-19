"""Inventory and patch localized Blueprint EX_TextConst source operands."""

from __future__ import annotations

import argparse
import json
import shutil
import struct
from pathlib import Path

try:
    from .asset_size import export_index_for_range, patch_uasset_serial_size, read_export_layouts
    from .merge_stringtable_mappings import _validate_target
except ImportError:  # Direct execution: python scripts/textconst.py ...
    from asset_size import export_index_for_range, patch_uasset_serial_size, read_export_layouts
    from merge_stringtable_mappings import _validate_target


EX_TEXT_CONST = 0x29
EX_LOCALIZED_TEXT = 0x01
EX_STRING_CONST = 0x1F
EX_UNICODE_STRING_CONST = 0x34

# Known cooked Blueprint bytecode entry tokens observed in the 0.3.2 assets.
# These are the first opcode after a valid StructExport bytecode-size pair;
# requiring one prevents property-stream integers from being mistaken for the
# size fields.  The observed entries are EX_Let (0x0F), EX_LetBool (0x14),
# EX_Context (0x19), EX_PushExecutionFlow (0x4C), and EX_ComputedJump (0x4E).
SCRIPT_ENTRY_OPCODES = {0x0F, 0x14, 0x19, 0x4C, 0x4E}
PREFERRED_SCRIPT_TRAILER_SIZE = 16


def _safe_asset(root: Path, relative: str) -> Path:
    candidate = (root / relative.replace("/", "\\")).resolve()
    try:
        candidate.relative_to(root.resolve())
    except ValueError as exc:
        raise ValueError(f"asset path escapes root: {relative}") from exc
    return candidate


def parse_localized_textconst(data: bytes, offset: int, expected: str | None = None) -> dict:
    """Read one cooked EX_TextConst localized-text source operand.

    The operand layout in these cooked Blueprint exports is:
    ``EX_TextConst, LocalizedText, EX_StringConst, source, NUL,
    EX_StringConst, key, NUL, EX_StringConst, namespace, NUL``.
    """

    if offset < 3 or data[offset - 3:offset] != bytes((EX_TEXT_CONST, EX_LOCALIZED_TEXT, EX_STRING_CONST)):
        raise ValueError(f"not a localized EX_TextConst at offset {offset}")
    end = data.find(b"\x00", offset)
    if end < 0:
        raise ValueError(f"missing source terminator at offset {offset}")
    try:
        source = data[offset:end].decode("ascii")
    except UnicodeDecodeError as exc:
        raise ValueError(f"localized EX_TextConst source is not ASCII at offset {offset}") from exc
    if expected is not None and source != expected:
        raise ValueError(f"source mismatch at offset {offset}: {source!r} != {expected!r}")

    key_opcode = end + 1
    if key_opcode >= len(data) or data[key_opcode] != EX_STRING_CONST:
        raise ValueError(f"missing localized key opcode at offset {offset}")
    key_start = key_opcode + 1
    key_end = data.find(b"\x00", key_start)
    if key_end < 0:
        raise ValueError(f"missing localized key terminator at offset {offset}")
    try:
        key = data[key_start:key_end].decode("ascii")
    except UnicodeDecodeError as exc:
        raise ValueError(f"localized key is not ASCII at offset {offset}") from exc

    namespace_opcode = key_end + 1
    if namespace_opcode >= len(data) or data[namespace_opcode] != EX_STRING_CONST:
        raise ValueError(f"missing localized namespace opcode at offset {offset}")
    namespace_start = namespace_opcode + 1
    namespace_end = data.find(b"\x00", namespace_start)
    if namespace_end < 0:
        raise ValueError(f"missing localized namespace terminator at offset {offset}")
    try:
        namespace = data[namespace_start:namespace_end].decode("ascii")
    except UnicodeDecodeError as exc:
        raise ValueError(f"localized namespace is not ASCII at offset {offset}") from exc

    return {
        "source": source,
        "key": key,
        "namespace": namespace,
        "source_end": end + 1,
    }


def _load_candidates(path: Path) -> list[dict]:
    records: list[dict] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            records.append(json.loads(line))
    return records


def inventory(candidates: Path, root: Path, output: Path) -> int:
    records = 0
    seen: set[tuple[str, int]] = set()
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8", newline="\n") as stream:
        for candidate in _load_candidates(candidates):
            relative = candidate.get("file")
            offset = candidate.get("offset")
            expected = candidate.get("text")
            if (
                not isinstance(relative, str)
                or not relative.casefold().endswith(".uexp")
                or not isinstance(offset, int)
                or not isinstance(expected, str)
            ):
                continue
            identity = (relative, offset)
            if identity in seen:
                continue
            try:
                path = _safe_asset(root, relative)
                parsed = parse_localized_textconst(path.read_bytes(), offset, expected)
            except (OSError, ValueError):
                continue
            item = {
                "asset": relative,
                "offset": offset,
                "source": parsed["source"],
                "encoding": "localized-textconst-ascii",
                "key": parsed["key"],
                "namespace": parsed["namespace"],
            }
            stream.write(json.dumps(item, ensure_ascii=False) + "\n")
            seen.add(identity)
            records += 1
    print(f"textconst={records} output={output}")
    return records


def _load_mappings(path: Path) -> list[dict]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, list):
        raise ValueError(f"mapping must be a JSON array: {path}")
    result: list[dict] = []
    for index, item in enumerate(payload):
        if not isinstance(item, dict) or not all(field in item for field in ("asset", "offset", "source", "target")):
            raise ValueError(f"mapping {index} is missing required fields")
        _validate_target(item["source"], item["target"], (item["asset"], item["offset"]))
        result.append({field: item[field] for field in ("asset", "offset", "source", "target")})
    return result


def merge_mappings(inventory_path: Path, mapping_paths: list[Path], output: Path) -> int:
    inventory_rows = [
        json.loads(line)
        for line in inventory_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    by_identity = {(item["asset"], item["offset"]): item for item in inventory_rows}
    selected: dict[tuple[str, int], dict] = {}
    for path in mapping_paths:
        for item in _load_mappings(path):
            identity = (item["asset"], item["offset"])
            if identity in selected:
                raise ValueError(f"duplicate textconst mapping identity: {identity}")
            inventory_item = by_identity.get(identity)
            if inventory_item is None:
                raise ValueError(f"textconst mapping identity is not in inventory: {identity}")
            if item["source"] != inventory_item["source"]:
                raise ValueError(f"textconst source mismatch for {identity}")
            selected[identity] = item
    ordered = [selected[(item["asset"], item["offset"])] for item in inventory_rows if (item["asset"], item["offset"]) in selected]
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(ordered, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"MERGED textconst_inventory={len(inventory_rows)} mapped={len(ordered)} output={output}")
    return len(ordered)


def _encode_operand(target: str) -> bytes:
    if "\x00" in target:
        raise ValueError("textconst target contains an embedded NUL")
    if target.isascii():
        return bytes((EX_STRING_CONST,)) + target.encode("ascii") + b"\x00"
    return bytes((EX_UNICODE_STRING_CONST,)) + target.encode("utf-16-le") + b"\x00\x00"


def _copy_companions(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    for suffix in (".uasset", ".uexp", ".ubulk", ".uptnl"):
        companion = source.with_suffix(suffix)
        if companion.is_file():
            shutil.copy2(companion, destination.with_suffix(suffix))


def _find_script_size_pair(
    data: bytes,
    export_start: int,
    export_end: int,
    changed_ranges: list[tuple[int, int]],
) -> tuple[int, int, int]:
    """Locate the two StructExport bytecode length fields.

    Cooked Blueprint StructExports store ``ScriptBytecodeSize`` and the
    serialized script size immediately before the bytecode stream.  The
    latter must cover every changed TextConst and is followed by a small
    export-specific trailer (FunctionFlags and, in some assets, extra data).
    This deliberately rejects ambiguous layouts instead of guessing and
    producing another loadable-looking but invalid Blueprint.
    """

    first_changed = min(start for start, _ in changed_ranges)
    last_changed = max(end for _, end in changed_ranges)
    # Some exports put the pair at a non-aligned offset after variable-length
    # fields, so scan byte-wise rather than assuming four-byte alignment.
    candidates: list[tuple[int, int, int, int]] = []
    for offset in range(export_start, first_changed):
        if offset + 8 > len(data):
            break
        memory_size, storage_size = struct.unpack_from("<ii", data, offset)
        script_start = offset + 8
        script_end = script_start + storage_size
        trailer = export_end - script_end
        if memory_size < 0 or memory_size > 16 * 1024 * 1024:
            continue
        if storage_size <= 0 or script_start > first_changed or script_end < last_changed:
            continue
        if trailer < 4 or trailer > 64:
            continue
        candidates.append((trailer, offset, memory_size, storage_size))

    # A valid Blueprint script begins with one of the known entry opcodes in
    # the cooked exports used by this project. Require that explicit opcode
    # instead of accepting an incidental integer pair found in the preceding
    # property stream. This is necessary for assets where the real size pair is
    # not four-byte aligned relative to the export start (for example
    # BuffTooltip and Codex ActionPanel), and it keeps property-only
    # EX_TextConst values out of the bytecode-size update path.
    script_candidates = [
        candidate
        for candidate in candidates
        if data[candidate[1] + 8] in SCRIPT_ENTRY_OPCODES
    ]
    # In the inspected cooked StructExports the real script pair has a
    # 16-byte function trailer. Prefer that shape when an incidental property
    # pattern also happens to start with a known opcode; retain the broader
    # fallback for a future export with a different, still-valid trailer.
    preferred_candidates = [
        candidate for candidate in script_candidates if candidate[0] == PREFERRED_SCRIPT_TRAILER_SIZE
    ]
    candidates = preferred_candidates or script_candidates

    if not candidates:
        raise ValueError(
            "cannot locate unambiguous StructExport bytecode sizes for "
            f"range {first_changed}:{last_changed} in export {export_start}:{export_end}"
        )
    candidates.sort()
    best = candidates[0]
    if len(candidates) > 1 and candidates[1][0] == best[0]:
        raise ValueError(
            "ambiguous StructExport bytecode size fields for "
            f"range {first_changed}:{last_changed}: {candidates}"
        )
    _, offset, memory_size, storage_size = best
    return offset, memory_size, storage_size


def apply_mappings(root: Path, mapping_path: Path, output: Path) -> int:
    mappings = _load_mappings(mapping_path)
    grouped: dict[str, list[dict]] = {}
    for mapping in mappings:
        grouped.setdefault(mapping["asset"], []).append(mapping)
    root = root.resolve()
    output = output.resolve()
    if root == output:
        raise ValueError("output must be different from input")
    output.mkdir(parents=True, exist_ok=True)
    script_objects = root / "scriptobjects.bin"
    if script_objects.is_file():
        shutil.copy2(script_objects, output / "scriptobjects.bin")

    changed = 0
    for relative, file_mappings in sorted(grouped.items()):
        if not relative.casefold().endswith(".uexp"):
            raise ValueError(f"localized textconst mapping must target .uexp: {relative}")
        source_path = _safe_asset(root, relative)
        data = source_path.read_bytes()
        replacements: list[tuple[int, int, bytes]] = []
        export_layouts = read_export_layouts(source_path.with_suffix(".uasset"), len(data))
        export_deltas: dict[int, int] = {}
        changed_ranges_by_export: dict[int, list[tuple[int, int]]] = {}
        seen_offsets: set[int] = set()
        for mapping in file_mappings:
            offset = mapping["offset"]
            if offset in seen_offsets:
                raise ValueError(f"duplicate textconst offset in {relative}: {offset}")
            seen_offsets.add(offset)
            parsed = parse_localized_textconst(data, offset, mapping["source"])
            start = offset - 1
            end = parsed["source_end"]
            replacement = _encode_operand(mapping["target"])
            replacements.append((start, end, replacement))
            export_index = export_index_for_range(
                export_layouts,
                source_path.with_suffix(".uasset").stat().st_size,
                start,
                end,
            )
            export_deltas[export_index] = export_deltas.get(export_index, 0) + len(replacement) - (end - start)
            changed_ranges_by_export.setdefault(export_index, []).append((start, end))

        script_size_fields: dict[int, tuple[int, int, int]] = {}
        for export_index, ranges in changed_ranges_by_export.items():
            layout = export_layouts[export_index]
            export_start = 4 + layout.serial_offset - source_path.with_suffix(".uasset").stat().st_size
            export_end = export_start + layout.serial_size
            script_size_fields[export_index] = _find_script_size_pair(
                data,
                export_start,
                export_end,
                ranges,
            )

        rebuilt = bytearray()
        cursor = 0
        for start, end, replacement in sorted(replacements):
            if start < cursor:
                raise ValueError(f"overlapping textconst mapping at {relative}:{start}")
            rebuilt.extend(data[cursor:start])
            rebuilt.extend(replacement)
            cursor = end
        rebuilt.extend(data[cursor:])

        for export_index, (offset, memory_size, storage_size) in script_size_fields.items():
            delta = export_deltas[export_index]
            struct.pack_into("<i", rebuilt, offset, memory_size + delta)
            struct.pack_into("<i", rebuilt, offset + 4, storage_size + delta)

        destination = output / Path(relative.replace("/", "\\"))
        _copy_companions(source_path, destination)
        patch_uasset_serial_size(
            source_path.with_suffix(".uasset"),
            destination.with_suffix(".uasset"),
            len(data),
            len(rebuilt),
            export_deltas,
        )
        destination.write_bytes(rebuilt)
        changed += len(replacements)
        print(f"CHANGED\t{len(replacements)}\t{relative}")
    print(f"SUMMARY\tassets={len(grouped)}\tentries={changed}\toutput={output}")
    return changed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    inventory_parser = subparsers.add_parser("inventory")
    inventory_parser.add_argument("candidates", type=Path)
    inventory_parser.add_argument("root", type=Path)
    inventory_parser.add_argument("--output", type=Path, required=True)

    merge_parser = subparsers.add_parser("merge")
    merge_parser.add_argument("inventory", type=Path)
    merge_parser.add_argument("mappings", nargs="+", type=Path)
    merge_parser.add_argument("--output", type=Path, required=True)

    apply_parser = subparsers.add_parser("apply")
    apply_parser.add_argument("root", type=Path)
    apply_parser.add_argument("mapping", type=Path)
    apply_parser.add_argument("--output", type=Path, required=True)

    args = parser.parse_args()
    if args.command == "inventory":
        inventory(args.candidates.resolve(), args.root.resolve(), args.output.resolve())
    elif args.command == "merge":
        merge_mappings(args.inventory.resolve(), [path.resolve() for path in args.mappings], args.output.resolve())
    else:
        apply_mappings(args.root.resolve(), args.mapping.resolve(), args.output.resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
