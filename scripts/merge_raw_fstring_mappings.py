"""Merge and validate independent raw FString mapping files."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

try:
    from .merge_stringtable_mappings import _validate_target
except ImportError:  # Direct execution: python scripts/merge_raw_fstring_mappings.py ...
    from merge_stringtable_mappings import _validate_target


def load_inventory(path: Path) -> list[dict]:
    records: list[dict] = []
    seen: set[tuple[str, int]] = set()
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        item = json.loads(line)
        if not isinstance(item.get("asset"), str) or not isinstance(item.get("offset"), int):
            raise ValueError(f"invalid serialized inventory record at {path}:{line_number}")
        identity = (item["asset"], item["offset"])
        if identity in seen:
            raise ValueError(f"duplicate serialized inventory identity: {identity}")
        seen.add(identity)
        records.append(item)
    return records


def merge_mappings(inventory_path: Path, mapping_paths: list[Path], output_path: Path) -> int:
    inventory = load_inventory(inventory_path)
    by_identity = {(item["asset"], item["offset"]): item for item in inventory}
    merged: dict[tuple[str, int], dict] = {}
    for path in mapping_paths:
        payload = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(payload, list):
            raise ValueError(f"raw mapping must be a JSON array: {path}")
        for index, item in enumerate(payload):
            required = ("asset", "offset", "source", "target")
            if any(field not in item for field in required):
                raise ValueError(f"raw mapping missing fields at {path}:{index}")
            if not isinstance(item["asset"], str) or not isinstance(item["offset"], int):
                raise ValueError(f"raw mapping has invalid identity at {path}:{index}")
            identity = (item["asset"], item["offset"])
            if identity not in by_identity:
                raise ValueError(f"raw mapping identity is not in serialized inventory: {identity}")
            if identity in merged:
                raise ValueError(f"duplicate raw mapping identity: {identity}")
            expected = by_identity[identity]["source"]
            if item["source"] != expected:
                raise ValueError(f"source mismatch for {identity}: {item['source']!r} != {expected!r}")
            _validate_target(item["source"], item["target"], identity)
            merged[identity] = {
                "asset": item["asset"],
                "offset": item["offset"],
                "source": item["source"],
                "target": item["target"],
            }
    ordered = [
        merged[(item["asset"], item["offset"])]
        for item in inventory
        if (item["asset"], item["offset"]) in merged
    ]
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(ordered, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"MERGED raw inventory={len(inventory)} mapped={len(ordered)} output={output_path}")
    return len(ordered)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inventory", type=Path)
    parser.add_argument("mappings", nargs="+", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    merge_mappings(args.inventory.resolve(), [path.resolve() for path in args.mappings], args.output.resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
