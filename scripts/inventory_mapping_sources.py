"""Relocate reviewed raw FString translations onto a fresh cooked build.

Cooked offsets are deliberately treated as version-specific.  The reviewed
catalogs contribute only ``asset + source -> target`` identities; this tool
finds every exact serialized occurrence in the current extraction and emits a
fresh mapping suitable for :mod:`raw_fstring`.
"""

from __future__ import annotations

import argparse
import json
import struct
from pathlib import Path
from typing import Any

try:
    from .raw_fstring import read_serialized_value
    from .sync_version_mappings import _validate_target
except ImportError:  # Direct execution: python scripts/inventory_mapping_sources.py ...
    from raw_fstring import read_serialized_value
    from sync_version_mappings import _validate_target


def _load_catalog(path: Path) -> list[dict[str, Any]]:
    payload = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(payload, list):
        raise ValueError(f"mapping catalog must be a JSON array: {path}")
    return payload


def _needles(text: str) -> tuple[bytes, ...]:
    if "\x00" in text:
        raise ValueError("source contains an embedded NUL")
    utf8 = text.encode("utf-8")
    utf16 = text.encode("utf-16-le")
    units = len(utf16) // 2 + 1
    return (
        struct.pack("<i", len(utf8) + 1) + utf8 + b"\x00",
        struct.pack("<i", -units) + utf16 + b"\x00\x00",
    )


def _file_index(root: Path) -> dict[str, Path]:
    return {
        path.relative_to(root).as_posix().casefold(): path
        for path in root.rglob("*.uexp")
    }


def _occurrences(data: bytes, source: str) -> list[int]:
    offsets: set[int] = set()
    for needle in _needles(source):
        cursor = 0
        while True:
            serialized_start = data.find(needle, cursor)
            if serialized_start < 0:
                break
            offset = serialized_start + 4
            value = read_serialized_value(data, offset)
            if value.text != source or value.end != serialized_start + len(needle):
                raise ValueError(f"serialized read-back mismatch at {offset}")
            offsets.add(offset)
            cursor = serialized_start + 1
    return sorted(offsets)


def relocate(
    root: Path,
    catalogs: list[Path],
    previous_root: Path | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    root = root.resolve()
    actual_files = _file_index(root)
    previous_files = _file_index(previous_root.resolve()) if previous_root else {}
    reviewed: dict[tuple[str, str], dict[str, Any]] = {}
    original_assets: dict[str, str] = {}
    for catalog in catalogs:
        for index, row in enumerate(_load_catalog(catalog)):
            if not isinstance(row, dict) or any(
                not isinstance(row.get(field), str)
                for field in ("asset", "source", "target")
            ):
                raise ValueError(f"invalid mapping row at {catalog}:{index}")
            asset = row["asset"].replace("\\", "/")
            source = row["source"]
            target = row["target"]
            if source == target:
                continue
            identity = (asset.casefold(), source)
            previous = reviewed.get(identity)
            if previous is not None and previous["target"] != target:
                raise ValueError(
                    f"conflicting targets for {asset}::{source!r}: "
                    f"{previous['target']!r} != {target!r}"
                )
            _validate_target(source, target, identity)
            if previous is None:
                reviewed[identity] = {
                    "target": target,
                    "offsets": set(),
                    "allCurrentOccurrences": False,
                }
            if isinstance(row.get("offset"), int):
                reviewed[identity]["offsets"].add(row["offset"])
            if row.get("allCurrentOccurrences") is True:
                reviewed[identity]["allCurrentOccurrences"] = True
            original_assets[asset.casefold()] = asset

    grouped: dict[str, list[tuple[str, str]]] = {}
    for (asset_folded, source), review in reviewed.items():
        grouped.setdefault(asset_folded, []).append((source, review))

    result: list[dict[str, Any]] = []
    missing_assets: list[str] = []
    missing_sources: list[dict[str, str]] = []
    ambiguous_occurrences: list[dict[str, Any]] = []
    for asset_folded, translations in sorted(grouped.items()):
        path = actual_files.get(asset_folded)
        if path is None:
            missing_assets.append(original_assets[asset_folded])
            continue
        data = path.read_bytes()
        actual_asset = path.relative_to(root).as_posix()
        for source, review in translations:
            target = review["target"]
            offsets = _occurrences(data, source)
            if not offsets:
                missing_sources.append({"asset": actual_asset, "source": source})
                continue
            catalog_offsets = sorted(review["offsets"])
            selected_offsets: list[int] = []
            previous_path = previous_files.get(asset_folded)
            if review["allCurrentOccurrences"]:
                selected_offsets = offsets
            elif previous_path is not None:
                previous_offsets = _occurrences(previous_path.read_bytes(), source)
                ordinals = [
                    previous_offsets.index(offset)
                    for offset in catalog_offsets
                    if offset in previous_offsets
                ]
                if len(ordinals) == len(catalog_offsets) and all(ordinal < len(offsets) for ordinal in ordinals):
                    selected_offsets = [offsets[ordinal] for ordinal in ordinals]
            if not selected_offsets and len(catalog_offsets) == len(offsets):
                selected_offsets = offsets
            if not selected_offsets:
                ambiguous_occurrences.append(
                    {
                        "asset": actual_asset,
                        "source": source,
                        "catalogOffsets": catalog_offsets,
                        "currentOffsets": offsets,
                    }
                )
                continue
            for offset in selected_offsets:
                result.append(
                    {
                        "asset": actual_asset,
                        "offset": offset,
                        "source": source,
                        "target": target,
                    }
                )

    result.sort(key=lambda item: (item["asset"].casefold(), item["offset"]))
    report = {
        "catalogs": [str(path) for path in catalogs],
        "reviewedIdentities": len(reviewed),
        "mappedOccurrences": len(result),
        "mappedAssets": len({item["asset"] for item in result}),
        "missingAssets": missing_assets,
        "missingSources": missing_sources,
        "ambiguousOccurrences": ambiguous_occurrences,
    }
    return result, report


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("catalogs", nargs="+", type=Path)
    parser.add_argument("--previous-root", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    rows, report = relocate(
        args.root.resolve(),
        [path.resolve() for path in args.catalogs],
        args.previous_root.resolve() if args.previous_root else None,
    )
    _write_json(args.output.resolve(), rows)
    _write_json(args.report.resolve(), report)
    print(
        f"RELOCATED reviewed={report['reviewedIdentities']} "
        f"occurrences={report['mappedOccurrences']} assets={report['mappedAssets']} "
        f"missing_assets={len(report['missingAssets'])} "
        f"missing_sources={len(report['missingSources'])} "
        f"ambiguous={len(report['ambiguousOccurrences'])}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
