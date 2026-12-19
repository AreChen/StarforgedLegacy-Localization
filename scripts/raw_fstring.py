"""Patch explicitly identified serialized FString values in cooked assets.

This is a deliberately narrow fallback for DataTables and other cooked
exports that UAssetAPI cannot currently parse for this UE5.7 build. A mapping
must provide the exact byte offset reported by the binary inventory, the exact
source text, and the target text. The length prefix and terminator are checked
before any bytes are changed.
"""

from __future__ import annotations

import argparse
import json
import shutil
import struct
from dataclasses import dataclass
from pathlib import Path

try:
    from .asset_size import export_index_for_range, patch_uasset_serial_size, read_export_layouts
except ImportError:  # Direct execution: python scripts/raw_fstring.py ...
    from asset_size import export_index_for_range, patch_uasset_serial_size, read_export_layouts


@dataclass(frozen=True)
class SerializedValue:
    start: int
    end: int
    encoding: str
    text: str


def _read_i32(data: bytes, offset: int) -> int:
    if offset < 0 or offset + 4 > len(data):
        raise ValueError(f"missing serialized length at offset {offset}")
    return struct.unpack_from("<i", data, offset)[0]


def read_serialized_value(data: bytes, start: int) -> SerializedValue:
    length = _read_i32(data, start - 4)
    if length > 0:
        end = start + length
        if end > len(data) or data[end - 1] != 0:
            raise ValueError(f"invalid UTF-8 FString terminator at offset {start}")
        raw = data[start:end - 1]
        return SerializedValue(start, end, "utf-8", raw.decode("utf-8"))
    if length < -1:
        end = start + (-length * 2)
        if end > len(data) or data[end - 2:end] != b"\x00\x00":
            raise ValueError(f"invalid UTF-16 FString terminator at offset {start}")
        raw = data[start:end - 2]
        return SerializedValue(start, end, "utf-16-le", raw.decode("utf-16-le"))
    raise ValueError(f"unsupported FString length {length} at offset {start}")


def encode_serialized_value(text: str, encoding: str) -> bytes:
    if "\x00" in text:
        raise ValueError("translation contains an embedded NUL")
    # UE's positive FString form is a narrow byte representation.  For CJK
    # targets, writing UTF-8 bytes under a positive length makes the runtime
    # treat each byte as a separate glyph.  Promote non-ASCII targets to the
    # negative-length UTF-16 form, just like the StringTable writer.
    if encoding == "utf-8" and not text.isascii():
        encoding = "utf-16-le"
    if encoding == "utf-8":
        raw = text.encode("utf-8")
        return struct.pack("<i", len(raw) + 1) + raw + b"\x00"
    if encoding == "utf-16-le":
        raw = text.encode("utf-16-le")
        return struct.pack("<i", -(len(raw) // 2 + 1)) + raw + b"\x00\x00"
    raise ValueError(f"unsupported FString encoding: {encoding}")


def _load_mappings(path: Path) -> list[dict]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, list):
        raise ValueError("raw FString mapping JSON must be a list")
    mappings = []
    for index, item in enumerate(payload):
        if not isinstance(item, dict):
            raise ValueError(f"mapping {index} is not an object")
        for field in ("asset", "offset", "source", "target"):
            if field not in item:
                raise ValueError(f"mapping {index} is missing {field}")
        if not isinstance(item["asset"], str) or not isinstance(item["offset"], int):
            raise ValueError(f"mapping {index} has invalid asset or offset")
        if not isinstance(item["source"], str) or not isinstance(item["target"], str):
            raise ValueError(f"mapping {index} has invalid source or target")
        mappings.append(item)
    return mappings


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


def apply_mappings(root: Path, mapping_path: Path, output: Path) -> int:
    mappings = _load_mappings(mapping_path)
    grouped: dict[str, list[dict]] = {}
    for mapping in mappings:
        grouped.setdefault(mapping["asset"], []).append(mapping)

    if root.resolve() == output.resolve():
        raise ValueError("output must be different from input")
    output.mkdir(parents=True, exist_ok=True)
    script_objects = root / "scriptobjects.bin"
    if script_objects.is_file():
        shutil.copy2(script_objects, output / "scriptobjects.bin")

    changed = 0
    for relative, file_mappings in sorted(grouped.items()):
        source_path = _safe_asset(root, relative)
        data = source_path.read_bytes()
        replacements: list[tuple[int, int, bytes]] = []
        export_layouts = read_export_layouts(
            source_path.with_suffix(".uasset"),
            len(data),
        )
        export_deltas: dict[int, int] = {}
        seen_offsets: set[int] = set()
        verification_items: list[tuple[int, int, bytes, str]] = []
        for mapping in file_mappings:
            start = mapping["offset"]
            if start in seen_offsets:
                raise ValueError(f"duplicate mapping offset in {relative}: {start}")
            seen_offsets.add(start)
            value = read_serialized_value(data, start)
            if value.text != mapping["source"]:
                raise ValueError(
                    f"source mismatch at {relative}:{start}: "
                    f"asset has {value.text!r}, mapping has {mapping['source']!r}"
                )
            replacement = encode_serialized_value(mapping["target"], value.encoding)
            replacements.append((value.start - 4, value.end, replacement))
            verification_items.append((value.start, value.end, replacement, mapping["target"]))
            export_index = export_index_for_range(
                export_layouts,
                source_path.with_suffix(".uasset").stat().st_size,
                value.start - 4,
                value.end,
            )
            old_length = value.end - (value.start - 4)
            export_deltas[export_index] = export_deltas.get(export_index, 0) + len(replacement) - old_length

        rebuilt = bytearray()
        cursor = 0
        for start, end, replacement in sorted(replacements):
            if start < cursor:
                raise ValueError(f"overlapping mapping at {relative}:{start}")
            rebuilt.extend(data[cursor:start])
            rebuilt.extend(replacement)
            cursor = end
        rebuilt.extend(data[cursor:])

        shift = 0
        for start, end, replacement, target in sorted(verification_items):
            relocated_start = start + shift
            verified = read_serialized_value(rebuilt, relocated_start)
            if verified.text != target:
                raise ValueError(
                    f"read-back mismatch at {relative}:{relocated_start}: "
                    f"asset has {verified.text!r}, mapping has {target!r}"
                )
            shift += len(replacement) - (end - (start - 4))

        destination = output / Path(relative.replace("/", "\\"))
        _copy_companions(source_path, destination)
        source_uasset = source_path.with_suffix(".uasset")
        destination_uasset = destination.with_suffix(".uasset")
        if source_uasset.is_file() and destination_uasset.is_file():
            patch_uasset_serial_size(
                source_uasset,
                destination_uasset,
                len(data),
                len(rebuilt),
                export_deltas,
            )
        destination.with_suffix(".uexp").parent.mkdir(parents=True, exist_ok=True)
        destination.with_suffix(".uexp").write_bytes(rebuilt)
        changed += len(replacements)
        print(f"CHANGED\t{len(replacements)}\t{relative}")

    print(f"SUMMARY\tassets={len(grouped)}\tentries={changed}\toutput={output}")
    return changed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("mapping", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = args.root.resolve()
    if not root.is_dir():
        raise SystemExit(f"input directory not found: {root}")
    apply_mappings(root, args.mapping.resolve(), args.output.resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
