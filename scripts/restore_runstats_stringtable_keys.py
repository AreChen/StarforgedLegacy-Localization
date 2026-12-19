"""Restore the stable StringTable keys embedded in WBP_RunStats.

The four currency labels in WBP_RunStats are serialized as FText
StringTableEntry values.  Their keys must remain the original ASCII keys;
the Chinese text belongs in the StringTable value.  A previous UI pass
translated the keys themselves, which makes Unreal display
``<MISSING STRING TABLE ENTRY>`` at runtime.

This script copies a verified candidate root, patches exactly the four
identified keys, updates the affected cooked-export serial sizes, and
verifies the resulting FText records.  It never opens or writes the live
game container.
"""

from __future__ import annotations

import argparse
import shutil
import struct
from pathlib import Path

try:
    from .asset_size import export_index_for_range, patch_uasset_serial_size, read_export_layouts
    from .raw_fstring import encode_serialized_value, read_serialized_value
except ImportError:  # Direct execution: python scripts/restore_runstats_stringtable_keys.py ...
    from asset_size import export_index_for_range, patch_uasset_serial_size, read_export_layouts
    from raw_fstring import encode_serialized_value, read_serialized_value


RUN_STATS = (
    "Untitled_Space_Game/Content/SpaceGame/Blueprints/UI/WBP_RunStats.uexp"
)

# These are the only four translated keys expected in the current candidate.
# Use escapes so the source file remains unambiguous even in a non-Unicode
# console.  StringTable values already contain the corresponding translations.
KEY_REPAIRS = {
    "\u9057\u7269": "Artifacts",
    "\u6750\u6599": "Materials",
    "\u4fe1\u7528\u70b9": "Credits",
    "\u79d1\u7814\u70b9": "Science",
}
ORIGINAL_KEYS = set(KEY_REPAIRS.values())


def _safe_path(root: Path, relative: str) -> Path:
    candidate = (root / relative.replace("/", "\\")).resolve()
    try:
        candidate.relative_to(root.resolve())
    except ValueError as exc:
        raise ValueError(f"asset path escapes root: {relative}") from exc
    return candidate


def _find_string_table_entries(data: bytes) -> list[tuple[int, int, object]]:
    """Find FText StringTableEntry records using the known TableId FName index.

    In this cooked WBP the FText history is followed by an FName TableId
    (index 1, number 0), then a serialized FString key.  The returned tuple
    is ``(history_offset, key_start, SerializedValue)``.
    """

    entries: list[tuple[int, int, object]] = []
    cursor = 0
    while True:
        history = data.find(b"\x0b", cursor)
        if history < 0:
            break
        cursor = history + 1
        if history + 13 > len(data):
            continue
        table_id_index, table_id_number = struct.unpack_from("<ii", data, history + 1)
        if table_id_index != 1 or table_id_number != 0:
            continue
        key_start = history + 13
        try:
            value = read_serialized_value(data, key_start)
        except (UnicodeDecodeError, ValueError):
            continue
        entries.append((history, key_start, value))
    return entries


def _patch_run_stats(input_root: Path, output_root: Path) -> int:
    source_path = _safe_path(input_root, RUN_STATS)
    target_path = _safe_path(output_root, RUN_STATS)
    source_uasset = source_path.with_suffix(".uasset")
    target_uasset = target_path.with_suffix(".uasset")
    if not source_path.is_file() or not source_uasset.is_file():
        raise FileNotFoundError(f"missing WBP_RunStats companions: {RUN_STATS}")

    original = source_path.read_bytes()
    entries = _find_string_table_entries(original)
    matches = [(history, key_start, value) for history, key_start, value in entries if value.text in KEY_REPAIRS]
    found = {value.text for _history, _key_start, value in matches}
    expected = set(KEY_REPAIRS)
    if found != expected or len(matches) != len(KEY_REPAIRS):
        details = [(history, value.encoding, value.text) for history, _key_start, value in entries]
        raise ValueError(
            "expected exactly four translated WBP_RunStats keys; "
            f"found={details!r}, matched={sorted(found)!r}"
        )

    layouts = read_export_layouts(source_uasset, len(original))
    uasset_size = source_uasset.stat().st_size
    replacements: list[tuple[int, int, bytes, str, str]] = []
    export_deltas: dict[int, int] = {}
    for history, _key_start, value in matches:
        start = value.start - 4
        end = value.end
        target = KEY_REPAIRS[value.text]
        replacement = encode_serialized_value(target, "utf-8")
        export_index = export_index_for_range(layouts, uasset_size, start, end)
        export_deltas[export_index] = export_deltas.get(export_index, 0) + len(replacement) - (end - start)
        replacements.append((start, end, replacement, value.text, target))
        print(
            f"KEYFIX\t{history}\t{value.text.encode('unicode_escape').decode()}"
            f"->{target}\texport={export_index}\tdelta={len(replacement) - (end - start)}"
        )

    rebuilt = bytearray()
    cursor = 0
    for start, end, replacement, _source, _target in sorted(replacements):
        if start < cursor:
            raise ValueError(f"overlapping WBP_RunStats key replacement at {start}")
        rebuilt.extend(original[cursor:start])
        rebuilt.extend(replacement)
        cursor = end
    rebuilt.extend(original[cursor:])

    target_path.write_bytes(rebuilt)
    patch_uasset_serial_size(
        source_uasset,
        target_uasset,
        len(original),
        len(rebuilt),
        export_deltas,
    )

    verified = _find_string_table_entries(bytes(rebuilt))
    verified_keys = {value.text for _history, _key_start, value in verified}
    if not ORIGINAL_KEYS.issubset(verified_keys):
        raise ValueError(
            "WBP_RunStats key verification failed: "
            f"keys={sorted(verified_keys)!r}"
        )
    for _history, _key_start, value in verified:
        if value.text in KEY_REPAIRS and value.encoding != "utf-8":
            raise ValueError(
                f"WBP_RunStats key encoding verification failed for {value.text!r}: "
                f"{value.encoding}"
            )
    print(
        f"SUMMARY\tasset={RUN_STATS}\tkeys={len(replacements)}"
        f"\tbytes={len(original)}->{len(rebuilt)}\toutput={output_root}"
    )
    return len(replacements)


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
    changed = _patch_run_stats(input_root, output_root)
    if changed != 4:
        raise ValueError(f"unexpected number of WBP_RunStats key fixes: {changed}")
    print(f"DONE\tkeys={changed}\toutput={output_root}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    repair(args.input, args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
