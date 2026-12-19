"""Build a current-version locres mapping from verified FText identities.

Asset rows are selected by exact namespace, key, and source.  Reviewed source
fallbacks are used only when every supplied catalog agrees on the target.
Native rows from the previous build are retained only when their namespace,
key, and UTF-16 source literals are all present in the current executable.
"""

from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

try:
    from .sync_version_mappings import _validate_target
except ImportError:
    from sync_version_mappings import _validate_target


def _load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def _write(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def _rows(path: Path) -> list[dict[str, Any]]:
    payload = _load(path)
    if not isinstance(payload, list) or any(not isinstance(row, dict) for row in payload):
        raise ValueError(f"expected a JSON array of objects: {path}")
    return payload


def sync(
    inventory_path: Path,
    old_mapping_path: Path,
    override_paths: list[Path],
    fallback_paths: list[Path],
    native_executable: Path | None,
) -> tuple[list[dict[str, str]], dict[str, Any]]:
    inventory = _rows(inventory_path)
    old_rows = _rows(old_mapping_path)
    overrides: dict[tuple[str, str, str], str] = {}
    for path in override_paths:
        for index, row in enumerate(_rows(path)):
            if any(not isinstance(row.get(field), str) for field in ("namespace", "key", "source", "target")):
                raise ValueError(f"invalid locres override at {path}:{index}")
            identity = (row["namespace"], row["key"], row["source"])
            prior = overrides.get(identity)
            if prior is not None and prior != row["target"]:
                raise ValueError(f"conflicting locres override: {identity}")
            overrides[identity] = row["target"]

    old_exact: dict[tuple[str, str, str], dict[str, Any]] = {}
    old_native: list[dict[str, Any]] = []
    for index, row in enumerate(old_rows):
        if any(not isinstance(row.get(field), str) for field in ("namespace", "key", "source", "target")):
            raise ValueError(f"invalid old locres mapping at {old_mapping_path}:{index}")
        identity = (row["namespace"], row["key"], row["source"])
        old_exact[identity] = row
        if row.get("origin", "").startswith("0x"):
            old_native.append(row)

    fallback_targets: dict[str, set[str]] = defaultdict(set)
    for path in fallback_paths:
        for row in _rows(path):
            source = row.get("source")
            target = row.get("target")
            if isinstance(source, str) and isinstance(target, str) and source != target:
                fallback_targets[source].add(target)
    unique_fallback = {
        source: next(iter(targets))
        for source, targets in fallback_targets.items()
        if len(targets) == 1
    }

    candidates: list[tuple[int, dict[str, str]]] = []
    unknown: list[dict[str, Any]] = []
    inventory_identities: set[tuple[str, str, str]] = set()
    counts = {"override": 0, "oldExact": 0, "sourceFallback": 0}
    for index, row in enumerate(inventory):
        if any(not isinstance(row.get(field), str) for field in ("namespace", "key", "source")):
            raise ValueError(f"invalid FText inventory row {index}")
        identity = (row["namespace"], row["key"], row["source"])
        inventory_identities.add(identity)
        priority = 0
        reason = ""
        target: str | None = None
        if identity in overrides:
            target = overrides[identity]
            priority = 3
            reason = "override"
        elif identity in old_exact:
            target = old_exact[identity]["target"]
            priority = 2
            reason = "oldExact"
        elif row["source"] in unique_fallback:
            target = unique_fallback[row["source"]]
            priority = 1
            reason = "sourceFallback"
        if target is None or target == row["source"]:
            if re.search(r"[A-Za-z]{3}", row["source"]):
                unknown.append(row)
            continue
        _validate_target(row["source"], target, identity)
        occurrence = (row.get("occurrences") or [{}])[0]
        candidates.append(
            (
                priority,
                {
                    "namespace": row["namespace"],
                    "key": row["key"],
                    "source": row["source"],
                    "target": target,
                    "origin": occurrence.get("asset", "asset-inventory"),
                },
            )
        )
        counts[reason] += 1

    unused_overrides = sorted(set(overrides) - inventory_identities)
    if unused_overrides:
        preview = ", ".join(f"{namespace!r}:{key}:{source!r}" for namespace, key, source in unused_overrides[:5])
        raise ValueError(
            f"{len(unused_overrides)} locres overrides do not match the current inventory: {preview}"
        )

    native_kept = 0
    native_missing: list[dict[str, str]] = []
    if native_executable is not None:
        executable = native_executable.read_bytes()
        for row in old_native:
            literals = (row["namespace"], row["key"], row["source"])
            if all((literal + "\x00").encode("utf-16-le") in executable for literal in literals):
                _validate_target(
                    row["source"], row["target"],
                    (row["namespace"], row["key"], row["source"]),
                )
                candidates.append(
                    (
                        2,
                        {field: row[field] for field in ("namespace", "key", "source", "target", "origin")},
                    )
                )
                native_kept += 1
            else:
                native_missing.append(
                    {field: row[field] for field in ("namespace", "key", "source", "origin")}
                )

    by_key: dict[tuple[str, str], tuple[int, dict[str, str]]] = {}
    dropped_collisions: list[dict[str, Any]] = []
    for candidate in candidates:
        priority, row = candidate
        key = (row["namespace"], row["key"])
        previous = by_key.get(key)
        if previous is None or priority > previous[0]:
            if previous is not None:
                dropped_collisions.append(previous[1])
            by_key[key] = candidate
        elif row["source"] != previous[1]["source"]:
            dropped_collisions.append(row)

    result = [row for _, row in sorted(by_key.values(), key=lambda item: (item[1]["namespace"], item[1]["key"]))]
    report = {
        "inventoryEntries": len(inventory),
        "oldMappingEntries": len(old_rows),
        "mappedEntries": len(result),
        "selectionCounts": counts,
        "uniqueFallbackSources": len(unique_fallback),
        "ambiguousFallbackSources": sum(len(targets) > 1 for targets in fallback_targets.values()),
        "unknown": unknown,
        "nativeKept": native_kept,
        "nativeMissing": native_missing,
        "droppedIdentityCollisions": dropped_collisions,
    }
    return result, report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inventory", type=Path)
    parser.add_argument("old_mapping", type=Path)
    parser.add_argument("--override", type=Path, action="append", default=[])
    parser.add_argument("--fallback", type=Path, action="append", default=[])
    parser.add_argument("--native-executable", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    rows, report = sync(
        args.inventory.resolve(),
        args.old_mapping.resolve(),
        [path.resolve() for path in args.override],
        [path.resolve() for path in args.fallback],
        args.native_executable.resolve() if args.native_executable else None,
    )
    _write(args.output.resolve(), rows)
    _write(args.report.resolve(), report)
    print(
        f"SYNC LOCRES mapped={report['mappedEntries']} "
        f"unknown={len(report['unknown'])} native={report['nativeKept']} "
        f"native_missing={len(report['nativeMissing'])} "
        f"collisions={len(report['droppedIdentityCollisions'])}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
