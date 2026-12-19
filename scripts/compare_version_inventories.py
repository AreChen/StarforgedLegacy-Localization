"""Compare localization inventories across two cooked game versions.

The text is stable more often than the serialized offset.  This report keeps
the two concerns separate: StringTables are matched by ``asset + key`` while
raw serialized text is migrated by ``asset + source`` with occurrence-aware
matching.  It deliberately emits translation skeletons only; it never invents
targets merely to make a later build pass.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict, deque
from pathlib import Path
from typing import Any, Iterable


def _load_records(path: Path) -> list[dict[str, Any]]:
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".jsonl":
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    payload = json.loads(text)
    if not isinstance(payload, list):
        raise ValueError(f"expected a JSON array: {path}")
    return payload


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def _stable_key(item: dict[str, Any], kind: str) -> tuple[str, ...]:
    if kind == "stringtable":
        return (item["asset"], item["key"])
    return (item["asset"], item["source"])


def _identity_key(item: dict[str, Any], kind: str) -> tuple[str, int] | tuple[str, str]:
    if kind == "stringtable":
        return (item["asset"], item["key"])
    return (item["asset"], item["offset"])


def _validate_unique_inventory(items: Iterable[dict[str, Any]], kind: str, label: str) -> None:
    seen: set[tuple[str, int] | tuple[str, str]] = set()
    for index, item in enumerate(items):
        required = ("asset", "source")
        if any(not isinstance(item.get(field), str) for field in required):
            raise ValueError(f"{label}[{index}] is missing asset/source")
        if kind == "stringtable" and not isinstance(item.get("key"), str):
            raise ValueError(f"{label}[{index}] is missing key")
        if kind != "stringtable" and not isinstance(item.get("offset"), int):
            raise ValueError(f"{label}[{index}] is missing integer offset")
        identity = _identity_key(item, kind)
        if identity in seen:
            raise ValueError(f"duplicate {label} identity: {identity}")
        seen.add(identity)


def _counter(items: Iterable[dict[str, Any]], kind: str) -> Counter[tuple[str, ...]]:
    return Counter(_stable_key(item, kind) for item in items)


def _stringtable_report(
    old_inventory: list[dict[str, Any]],
    new_inventory: list[dict[str, Any]],
    old_mapping: list[dict[str, Any]],
) -> dict[str, Any]:
    old_by_id = {_identity_key(item, "stringtable"): item for item in old_inventory}
    new_by_id = {_identity_key(item, "stringtable"): item for item in new_inventory}
    map_by_id = {_identity_key(item, "stringtable"): item for item in old_mapping}

    reusable: list[dict[str, Any]] = []
    changed: list[dict[str, Any]] = []
    new_entries: list[dict[str, Any]] = []
    removed: list[dict[str, Any]] = []
    for item in new_inventory:
        identity = _identity_key(item, "stringtable")
        old = old_by_id.get(identity)
        mapping = map_by_id.get(identity)
        if old is None:
            new_entries.append(item)
        elif old["source"] != item["source"]:
            changed.append({"old": old, "new": item, "mapping": mapping})
        elif mapping is not None:
            reusable.append({**item, "target": mapping["target"]})

    for item in old_inventory:
        identity = _identity_key(item, "stringtable")
        if identity not in new_by_id:
            removed.append({"old": item, "mapping": map_by_id.get(identity)})

    mapped_missing = [
        {"mapping": mapping, "old": old_by_id.get(identity)}
        for identity, mapping in map_by_id.items()
        if identity not in new_by_id
    ]
    return {
        "kind": "stringtable",
        "oldInventoryEntries": len(old_inventory),
        "newInventoryEntries": len(new_inventory),
        "oldMappingEntries": len(old_mapping),
        "reusable": reusable,
        "changed": changed,
        "new": new_entries,
        "removed": removed,
        "mappedMissing": mapped_missing,
    }


def _migrate_serialized(
    old_inventory: list[dict[str, Any]],
    new_inventory: list[dict[str, Any]],
    old_mapping: list[dict[str, Any]],
    kind: str,
) -> dict[str, Any]:
    old_counts = _counter(old_inventory, kind)
    new_counts = _counter(new_inventory, kind)
    old_buckets: dict[tuple[str, ...], deque[dict[str, Any]]] = defaultdict(deque)
    new_buckets: dict[tuple[str, ...], deque[dict[str, Any]]] = defaultdict(deque)
    for item in old_inventory:
        old_buckets[_stable_key(item, kind)].append(item)
    for item in new_inventory:
        new_buckets[_stable_key(item, kind)].append(item)

    migrated: list[dict[str, Any]] = []
    missing_old: list[dict[str, Any]] = []
    consumed_new: set[tuple[str, int]] = set()
    for mapping in old_mapping:
        bucket = new_buckets.get(_stable_key(mapping, kind))
        if not bucket:
            missing_old.append(mapping)
            continue
        current = bucket.popleft()
        identity = _identity_key(current, kind)
        consumed_new.add(identity)  # type: ignore[arg-type]
        migrated.append(
            {
                "asset": current["asset"],
                "offset": current["offset"],
                "source": current["source"],
                "target": mapping["target"],
                "oldOffset": mapping["offset"],
            }
        )

    new_unmapped = [
        item
        for item in new_inventory
        if _identity_key(item, kind) not in consumed_new
    ]
    changed_asset_counts = Counter(
        item["asset"] for item in missing_old if isinstance(item.get("asset"), str)
    )
    return {
        "kind": kind,
        "oldInventoryEntries": len(old_inventory),
        "newInventoryEntries": len(new_inventory),
        "oldMappingEntries": len(old_mapping),
        "migrated": migrated,
        "missingOldMappings": missing_old,
        "newUnmapped": new_unmapped,
        "summary": {
            "oldAssets": len({item["asset"] for item in old_inventory}),
            "newAssets": len({item["asset"] for item in new_inventory}),
            "oldMappingAssets": len({item["asset"] for item in old_mapping}),
            "migratedEntries": len(migrated),
            "missingOldMappings": len(missing_old),
            "newUnmappedEntries": len(new_unmapped),
            "newAssets": sorted(
                {item["asset"] for item in new_inventory}
                - {item["asset"] for item in old_inventory}
            ),
            "missingMappingAssets": dict(sorted(changed_asset_counts.items())),
            "sourceKeyOverlap": sum(
                min(old_counts[key], new_counts[key]) for key in new_counts
            ),
        },
    }


def compare(
    old_inventory_path: Path,
    new_inventory_path: Path,
    old_mapping_path: Path,
    kind: str,
) -> dict[str, Any]:
    old_inventory = _load_records(old_inventory_path)
    new_inventory = _load_records(new_inventory_path)
    old_mapping = _load_records(old_mapping_path)
    _validate_unique_inventory(old_inventory, kind, "old inventory")
    _validate_unique_inventory(new_inventory, kind, "new inventory")
    if kind == "stringtable":
        return _stringtable_report(old_inventory, new_inventory, old_mapping)
    return _migrate_serialized(old_inventory, new_inventory, old_mapping, kind)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kind", choices=("stringtable", "serialized"), required=True)
    parser.add_argument("--old-inventory", type=Path, required=True)
    parser.add_argument("--new-inventory", type=Path, required=True)
    parser.add_argument("--old-mapping", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    report = compare(
        args.old_inventory.resolve(),
        args.new_inventory.resolve(),
        args.old_mapping.resolve(),
        args.kind,
    )
    _write_json(args.output.resolve(), report)
    if args.kind == "stringtable":
        print(
            "COMPARED StringTable "
            f"reusable={len(report['reusable'])} "
            f"changed={len(report['changed'])} "
            f"new={len(report['new'])} "
            f"removed={len(report['removed'])}"
        )
    else:
        summary = report["summary"]
        print(
            "COMPARED serialized "
            f"migrated={summary['migratedEntries']} "
            f"missing_old={summary['missingOldMappings']} "
            f"new_unmapped={summary['newUnmappedEntries']}"
        )
    print(f"REPORT {args.output.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
