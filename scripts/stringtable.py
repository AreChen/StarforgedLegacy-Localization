"""Inventory and patch cooked Unreal StringTable .uexp exports.

Starforged Legacy's ASCII StringTable fields normally use a positive byte
length followed by a NUL byte. Unreal's FString serialization uses the
negative-length UTF-16 form for text outside the ANSI/UTF-8 byte form. The
reader accepts both forms, and the writer automatically promotes a translated
value containing non-ASCII characters to UTF-16 so UE does not render each
UTF-8 byte as a separate glyph.

This script only operates on a caller-provided legacy extraction directory.
It never opens or writes the live game containers.
"""

from __future__ import annotations

import argparse
import json
import shutil
import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

try:
    from .asset_size import patch_uasset_serial_size
except ImportError:  # Direct execution: python scripts/stringtable.py ...
    from asset_size import patch_uasset_serial_size


@dataclass(frozen=True)
class SerializedString:
    length_offset: int
    data_offset: int
    end_offset: int
    encoding: str
    text: str


@dataclass(frozen=True)
class StringTableEntry:
    key: str
    value: str
    key_string: SerializedString
    value_string: SerializedString


@dataclass(frozen=True)
class StringTable:
    table_name: str
    table_string: SerializedString
    entries: tuple[StringTableEntry, ...]
    body_offset: int


def _read_i32(data: bytes, offset: int) -> int:
    if offset < 0 or offset + 4 > len(data):
        raise ValueError(f"missing int32 at offset {offset}")
    return struct.unpack_from("<i", data, offset)[0]


def _read_string(data: bytes, offset: int, label: str) -> SerializedString:
    length = _read_i32(data, offset)
    if length > 0:
        data_offset = offset + 4
        end_data = data_offset + length
        if end_data > len(data) or data[end_data - 1] != 0:
            raise ValueError(f"{label}: invalid UTF-8 terminator at {offset}")
        # Unreal FString serialization stores the positive length including
        # the trailing NUL byte.
        raw = data[data_offset:end_data - 1]
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError(f"{label}: invalid UTF-8 at {offset}") from exc
        return SerializedString(offset, data_offset, end_data, "utf-8", text)

    if length < -1:
        character_count = -length
        byte_count = character_count * 2
        data_offset = offset + 4
        end_data = data_offset + byte_count
        if end_data > len(data) or data[end_data - 2:end_data] != b"\x00\x00":
            raise ValueError(f"{label}: invalid UTF-16 terminator at {offset}")
        raw = data[data_offset:end_data - 2]
        try:
            text = raw.decode("utf-16-le")
        except UnicodeDecodeError as exc:
            raise ValueError(f"{label}: invalid UTF-16 at {offset}") from exc
        return SerializedString(offset, data_offset, end_data, "utf-16-le", text)

    if length == 0:
        return SerializedString(offset, offset + 4, offset + 4, "utf-8", "")

    raise ValueError(f"{label}: unsupported serialized length {length} at {offset}")


def parse_string_table(data: bytes) -> StringTable:
    # Cooked UStringTable exports start with a six-byte version/reserved header.
    # We preserve it byte-for-byte and only parse the serialized fields after it.
    if len(data) < 10:
        raise ValueError("StringTable export is too short")
    table_string = _read_string(data, 6, "table name")
    count_offset = table_string.end_offset
    entry_count = _read_i32(data, count_offset)
    if entry_count < 0 or entry_count > 1_000_000:
        raise ValueError(f"invalid StringTable entry count {entry_count}")

    offset = count_offset + 4
    entries: list[StringTableEntry] = []
    for index in range(entry_count):
        key_string = _read_string(data, offset, f"entry {index} key")
        value_string = _read_string(data, key_string.end_offset, f"entry {index} value")
        entries.append(StringTableEntry(
            key=key_string.text,
            value=value_string.text,
            key_string=key_string,
            value_string=value_string,
        ))
        offset = value_string.end_offset

    return StringTable(
        table_name=table_string.text,
        table_string=table_string,
        entries=tuple(entries),
        body_offset=offset,
    )


def _relative(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def table_path(path: Path) -> bool:
    return "StringTables" in path.parts or path.parts[-3:] == (
        "DataTables", "Codex", "ST_Codex_Enemies.uexp")


def find_tables(root: Path) -> Iterable[tuple[Path, StringTable]]:
    for path in sorted(root.rglob("*.uexp")):
        if not table_path(path):
            continue
        try:
            table = parse_string_table(path.read_bytes())
        except (OSError, ValueError):
            if path.stem == "ST_Codex_Enemies":
                raise
            continue
        yield path, table


def inventory(root: Path, output: Path) -> int:
    records = 0
    table_count = 0
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8", newline="\n") as stream:
        for path, table in find_tables(root):
            table_count += 1
            asset = _relative(path, root)
            for entry in table.entries:
                record = {
                    "asset": asset,
                    "table": table.table_name,
                    "key": entry.key,
                    "source": entry.value,
                    "encoding": entry.value_string.encoding,
                    "valueOffset": entry.value_string.data_offset,
                }
                stream.write(json.dumps(record, ensure_ascii=False) + "\n")
                records += 1
    print(f"tables={table_count} entries={records} output={output}")
    return records


def _encode_string(text: str, encoding: str) -> bytes:
    if "\x00" in text:
        raise ValueError("translation contains an embedded NUL")
    # A positive FString length is the narrow/UTF-8 byte form.  Keeping CJK
    # text in that form makes the game consume E6 99 AE ... as individual
    # characters, which is the mojibake seen in the runtime probe.  Use UE's
    # negative-length UTF-16 representation whenever the target is not ASCII.
    if encoding == "utf-8" and not text.isascii():
        encoding = "utf-16-le"
    if encoding == "utf-8":
        raw = text.encode("utf-8")
        # Unreal FString serialization stores the positive length including
        # the trailing NUL byte.
        return struct.pack("<i", len(raw) + 1) + raw + b"\x00"
    if encoding == "utf-16-le":
        raw = text.encode("utf-16-le")
        # Unreal's negative FString length counts UTF-16 code units including
        # the terminator, not Python Unicode code points.
        units_with_terminator = len(raw) // 2 + 1
        return struct.pack("<i", -units_with_terminator) + raw + b"\x00\x00"
    raise ValueError(f"unsupported StringTable encoding: {encoding}")


def _load_mappings(path: Path) -> list[dict[str, str]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, list):
        raise ValueError("mapping JSON must be a list")
    mappings: list[dict[str, str]] = []
    for index, item in enumerate(payload):
        if not isinstance(item, dict):
            raise ValueError(f"mapping {index} is not an object")
        required = ("asset", "key", "source", "target")
        missing = [name for name in required if not isinstance(item.get(name), str)]
        if missing:
            raise ValueError(f"mapping {index} missing string fields: {', '.join(missing)}")
        mappings.append({name: item[name] for name in required})
    return mappings


def _safe_asset(root: Path, relative: str) -> Path:
    candidate = (root / relative.replace("/", "\\")).resolve()
    root_resolved = root.resolve()
    try:
        candidate.relative_to(root_resolved)
    except ValueError as exc:
        raise ValueError(f"asset path escapes input root: {relative}") from exc
    return candidate


def _copy_companions(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    for suffix in (".uasset", ".uexp", ".ubulk", ".uptnl"):
        companion = source.with_suffix(suffix)
        if companion.is_file():
            target = destination.with_suffix(suffix)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(companion, target)


def append_entries(data: bytes, additions: dict[str, str]) -> bytes:
    table = parse_string_table(data)
    if set(additions).intersection(e.key for e in table.entries):
        raise ValueError("Refusing to overwrite an existing StringTable key")
    insert = b"".join(_encode_string(k, "utf-8") + _encode_string(v, "utf-8")
                      for k, v in additions.items())
    count = table.table_string.end_offset
    return (data[:count] + struct.pack("<i", len(table.entries) + len(additions))
            + data[count + 4:table.body_offset] + insert + data[table.body_offset:])


def apply_mappings(root: Path, mapping_path: Path, output: Path, additions=None) -> int:
    mappings = _load_mappings(mapping_path)
    grouped: dict[str, list[dict[str, str]]] = {}
    for mapping in mappings:
        grouped.setdefault(mapping["asset"], []).append(mapping)

    root_resolved = root.resolve()
    output_resolved = output.resolve()
    if root_resolved == output_resolved:
        raise ValueError("output must be different from input")
    output.mkdir(parents=True, exist_ok=True)
    script_objects = root / "scriptobjects.bin"
    if script_objects.is_file():
        shutil.copy2(script_objects, output / "scriptobjects.bin")

    changed = 0
    for relative, file_mappings in sorted(grouped.items()):
        source_path = _safe_asset(root, relative)
        if source_path.suffix.lower() != ".uexp":
            raise ValueError(f"StringTable mapping asset must be .uexp: {relative}")
        data = source_path.read_bytes()
        table = parse_string_table(data)
        by_key = {entry.key: entry for entry in table.entries}
        replacements: list[tuple[int, int, bytes]] = []
        seen_keys: set[str] = set()
        for mapping in file_mappings:
            key = mapping["key"]
            if key in seen_keys:
                raise ValueError(f"duplicate mapping key in {relative}: {key}")
            seen_keys.add(key)
            entry = by_key.get(key)
            if entry is None:
                raise ValueError(f"StringTable key not found: {relative}::{key}")
            if entry.value != mapping["source"]:
                raise ValueError(
                    f"source mismatch for {relative}::{key}: "
                    f"expected {entry.value!r}, mapping has {mapping['source']!r}"
                )
            replacements.append((
                entry.value_string.length_offset,
                entry.value_string.end_offset,
                _encode_string(mapping["target"], entry.value_string.encoding),
            ))

        rebuilt = bytearray()
        cursor = 0
        for start, end, replacement in sorted(replacements):
            rebuilt.extend(data[cursor:start])
            rebuilt.extend(replacement)
            cursor = end
        rebuilt.extend(data[cursor:])
        if additions and relative in additions:
            rebuilt = append_entries(bytes(rebuilt), additions[relative])

        relative_path = Path(relative.replace("/", "\\"))
        destination_uexp = output / relative_path
        destination_uexp.parent.mkdir(parents=True, exist_ok=True)
        _copy_companions(source_path, destination_uexp)
        source_uasset = source_path.with_suffix(".uasset")
        destination_uasset = destination_uexp.with_suffix(".uasset")
        if source_uasset.is_file() and destination_uasset.is_file():
            patch_uasset_serial_size(
                source_uasset,
                destination_uasset,
                len(data),
                len(rebuilt),
            )
        destination_uexp.write_bytes(rebuilt)
        changed += len(replacements)
        print(f"CHANGED\t{len(replacements)}\t{relative}")

    print(f"SUMMARY\tassets={len(grouped)}\tentries={changed}\toutput={output}")
    return changed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    inventory_parser = subparsers.add_parser("inventory")
    inventory_parser.add_argument("root", type=Path)
    inventory_parser.add_argument("--output", type=Path, required=True)

    apply_parser = subparsers.add_parser("apply")
    apply_parser.add_argument("root", type=Path)
    apply_parser.add_argument("mapping", type=Path)
    apply_parser.add_argument("--output", type=Path, required=True)

    args = parser.parse_args()
    root = args.root.resolve()
    if not root.is_dir():
        raise SystemExit(f"input directory not found: {root}")
    if args.command == "inventory":
        inventory(root, args.output.resolve())
        return 0
    apply_mappings(root, args.mapping.resolve(), args.output.resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
