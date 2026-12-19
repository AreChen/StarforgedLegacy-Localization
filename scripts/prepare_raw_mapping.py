"""Filter, merge, and validate raw FString mappings for a disjoint asset scope."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

try:
    from .merge_stringtable_mappings import _validate_target
    from .raw_fstring import read_serialized_value
except ImportError:  # Direct execution: python scripts/prepare_raw_mapping.py ...
    from merge_stringtable_mappings import _validate_target
    from raw_fstring import read_serialized_value


def load_inventory(path: Path) -> list[dict]:
    records: list[dict] = []
    identities: set[tuple[str, int]] = set()
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        item = json.loads(line)
        identity = (item.get("asset"), item.get("offset"))
        if not isinstance(identity[0], str) or not isinstance(identity[1], int):
            raise ValueError(f"invalid inventory identity at {path}:{line_number}")
        if identity in identities:
            raise ValueError(f"duplicate inventory identity: {identity}")
        identities.add(identity)
        records.append(item)
    return records


def load_mappings(paths: list[Path], include: str | None) -> dict[tuple[str, int], dict]:
    merged: dict[tuple[str, int], dict] = {}
    for path in paths:
        payload = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(payload, list):
            raise ValueError(f"mapping must be a JSON array: {path}")
        for index, item in enumerate(payload):
            required = ("asset", "offset", "source", "target")
            if any(field not in item for field in required):
                raise ValueError(f"mapping missing fields at {path}:{index}")
            if include and include not in item["asset"]:
                continue
            identity = (item["asset"], item["offset"])
            if identity in merged:
                raise ValueError(f"duplicate mapping identity: {identity}")
            _validate_target(item["source"], item["target"], identity)
            merged[identity] = {field: item[field] for field in required}
    return merged


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inventory", type=Path)
    parser.add_argument("mappings", nargs="+", type=Path)
    parser.add_argument("--include")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    inventory = load_inventory(args.inventory.resolve())
    inventory_by_identity = {(item["asset"], item["offset"]): item for item in inventory}
    selected = load_mappings([path.resolve() for path in args.mappings], args.include)
    for identity, item in selected.items():
        if identity not in inventory_by_identity:
            raise ValueError(f"mapping identity is not in inventory: {identity}")
        expected = inventory_by_identity[identity]["source"]
        if item["source"] != expected:
            raise ValueError(f"source mismatch for {identity}: {item['source']!r} != {expected!r}")

    ordered = [
        selected[(item["asset"], item["offset"])]
        for item in inventory
        if (item["asset"], item["offset"]) in selected
    ]
    args.output.resolve().parent.mkdir(parents=True, exist_ok=True)
    args.output.resolve().write_text(
        json.dumps(ordered, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(
        f"PREPARED inventory={len(inventory)} selected={len(ordered)} "
        f"output={args.output.resolve()}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
