"""Add explicitly identified StringTable aliases to a legacy UE package.

This is intentionally narrower than the translation writer: it appends only
the four base-currency keys observed in the run-summary blueprint and keeps
the original table bytes unchanged otherwise.  The caller must provide a
separate input and output directory; the live game containers are never
opened by this script.
"""

from __future__ import annotations

import argparse
import shutil
import struct
from pathlib import Path

try:
    from .asset_size import patch_uasset_serial_size
    from .stringtable import _encode_string, parse_string_table
except ImportError:  # Direct execution: python scripts/add_stringtable_aliases.py ...
    from asset_size import patch_uasset_serial_size
    from stringtable import _encode_string, parse_string_table


DEFAULT_ASSET = (
    "Untitled_Space_Game/Content/SpaceGame/StringTables/ST_Rewards.uexp"
)

# WBP_RunSummary_Shell contains these exact GameplayTag names.  They are
# display aliases, not GameplayTag translations: changing the tag names would
# break native lookups, while adding the missing table keys preserves them.
DEFAULT_ALIASES = (
    ("Currency.Artifacts", "遗物"),
    ("Currency.Materials", "材料"),
    ("Currency.Money", "信用点"),
    ("Currency.Science", "科研点"),
)


def _safe_path(root: Path, relative: str) -> Path:
    candidate = (root / relative.replace("/", "\\")).resolve()
    try:
        candidate.relative_to(root.resolve())
    except ValueError as exc:
        raise ValueError(f"asset path escapes root: {relative}") from exc
    return candidate


def add_aliases(input_root: Path, output_root: Path) -> dict[str, int | str]:
    input_root = input_root.resolve()
    output_root = output_root.resolve()
    if input_root == output_root:
        raise ValueError("input and output must be different directories")
    if not input_root.is_dir():
        raise FileNotFoundError(input_root)
    if output_root.exists():
        raise FileExistsError(f"output already exists: {output_root}")

    shutil.copytree(input_root, output_root)
    source_uexp = _safe_path(input_root, DEFAULT_ASSET)
    target_uexp = _safe_path(output_root, DEFAULT_ASSET)
    source_uasset = source_uexp.with_suffix(".uasset")
    target_uasset = target_uexp.with_suffix(".uasset")
    if not source_uexp.is_file() or not source_uasset.is_file():
        raise FileNotFoundError(f"missing StringTable companions for {DEFAULT_ASSET}")

    original = source_uexp.read_bytes()
    table = parse_string_table(original)
    existing = {entry.key for entry in table.entries}
    collisions = [key for key, _ in DEFAULT_ALIASES if key in existing]
    if collisions:
        raise ValueError(f"aliases already exist in {DEFAULT_ASSET}: {collisions}")
    count_offset = table.table_string.end_offset
    # Some cooked StringTables carry a short export-tail after the last entry.
    # Keep it at the end while inserting aliases before it.
    body = original[: table.body_offset]
    tail = original[table.body_offset :]
    rebuilt = bytearray(body)
    struct.pack_into("<i", rebuilt, count_offset, len(table.entries) + len(DEFAULT_ALIASES))
    for key, value in DEFAULT_ALIASES:
        rebuilt.extend(_encode_string(key, "utf-8"))
        rebuilt.extend(_encode_string(value, "utf-16-le"))
    rebuilt.extend(tail)

    target_uexp.write_bytes(rebuilt)
    patch_uasset_serial_size(
        source_uasset,
        target_uasset,
        len(original),
        len(rebuilt),
    )

    verified = parse_string_table(target_uexp.read_bytes())
    expected = dict(DEFAULT_ALIASES)
    actual = {entry.key: entry.value for entry in verified.entries}
    for key, value in expected.items():
        if actual.get(key) != value:
            raise ValueError(f"alias verification failed for {key!r}: {actual.get(key)!r}")

    result = {
        "asset": DEFAULT_ASSET,
        "original_entries": len(table.entries),
        "added_entries": len(DEFAULT_ALIASES),
        "final_entries": len(verified.entries),
        "original_bytes": len(original),
        "final_bytes": len(rebuilt),
        "output": str(output_root),
    }
    print(
        "ALIASES\tasset={asset}\tadded={added_entries}\tentries={final_entries} "
        "bytes={original_bytes}->{final_bytes}\toutput={output}".format(**result)
    )
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    add_aliases(args.input, args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
