"""Merge and validate independent StringTable translation mappings.

The translators work in disjoint asset groups. This command is the single
deterministic merge point: it checks exact source text, rejects duplicate
asset/key mappings, preserves format tokens, and emits entries in the source
inventory order so review diffs remain stable.
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from typing import Iterable

try:
    from .richtext import validate_richtext
except ImportError:
    from richtext import validate_richtext


_BRACE_TOKEN = re.compile(r"\{[^{}]*\}")
_TAG_TOKEN = re.compile(r"<[^>]*>")
# A conversion such as ``%d`` is a token, while ``50% damage`` is ordinary
# prose.  The trailing guard prevents the latter from being mistaken for a
# printf conversion merely because the next word begins with ``d``.
_PRINTF_TOKEN = re.compile(r"%(?:\d+\$)?[+#0\- ]*\d*(?:\.\d+)?[sdif](?![A-Za-z])")


def _load_json_list(path: Path, label: str) -> list[dict]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, list):
        raise ValueError(f"{label} must be a JSON array: {path}")
    for index, item in enumerate(payload):
        if not isinstance(item, dict):
            raise ValueError(f"{label}[{index}] is not an object: {path}")
    return payload


def load_inventory(path: Path) -> list[dict[str, str]]:
    records: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            item = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"invalid inventory JSON at {path}:{line_number}") from exc
        required = ("asset", "key", "source")
        if any(not isinstance(item.get(field), str) for field in required):
            raise ValueError(f"inventory record missing string fields at {path}:{line_number}")
        identity = (item["asset"], item["key"])
        if identity in seen:
            raise ValueError(f"duplicate inventory identity: {identity}")
        seen.add(identity)
        records.append({field: item[field] for field in required})
    return records


def _format_signature(text: str) -> dict[str, object]:
    return {
        "braces": Counter(_BRACE_TOKEN.findall(text)),
        "tags": Counter(_TAG_TOKEN.findall(text)),
        "printf": Counter(_PRINTF_TOKEN.findall(text)),
        "percent": text.count("%"),
        "newlines": text.count("\n"),
    }


def _validate_target(source: str, target: str, identity: tuple[str, str]) -> None:
    if "\x00" in target:
        raise ValueError(f"target contains NUL: {identity}")
    validate_richtext(target)
    source_signature = _format_signature(source)
    target_signature = _format_signature(target)
    if source_signature != target_signature:
        raise ValueError(
            f"format token mismatch for {identity}: "
            f"source={source_signature!r}, target={target_signature!r}"
        )


def merge_mappings(
    inventory_path: Path,
    mapping_paths: Iterable[Path],
    output_path: Path,
    report_path: Path | None = None,
    allow_unmapped: bool = False,
) -> int:
    inventory = load_inventory(inventory_path)
    inventory_by_identity = {
        (item["asset"], item["key"]): item for item in inventory
    }
    merged_by_identity: dict[tuple[str, str], dict[str, str]] = {}
    source_files: dict[tuple[str, str], str] = {}

    for mapping_path in mapping_paths:
        for index, item in enumerate(_load_json_list(mapping_path, "mapping")):
            required = ("asset", "key", "source", "target")
            if any(not isinstance(item.get(field), str) for field in required):
                raise ValueError(f"mapping record missing string fields at {mapping_path}:{index}")
            identity = (item["asset"], item["key"])
            if identity not in inventory_by_identity:
                raise ValueError(f"mapping identity is not in inventory: {identity}")
            if identity in merged_by_identity:
                raise ValueError(
                    f"duplicate mapping identity {identity}: "
                    f"{source_files[identity]} and {mapping_path}"
                )
            expected_source = inventory_by_identity[identity]["source"]
            if item["source"] != expected_source:
                raise ValueError(
                    f"source mismatch for {identity}: inventory has {expected_source!r}, "
                    f"mapping has {item['source']!r}"
                )
            _validate_target(item["source"], item["target"], identity)
            merged_by_identity[identity] = {
                "asset": item["asset"],
                "key": item["key"],
                "source": item["source"],
                "target": item["target"],
            }
            source_files[identity] = str(mapping_path)

    missing = [
        identity for identity in inventory_by_identity
        if identity not in merged_by_identity
    ]
    if missing and not allow_unmapped:
        preview = ", ".join(f"{asset}::{key}" for asset, key in missing[:5])
        suffix = " ..." if len(missing) > 5 else ""
        raise ValueError(f"{len(missing)} inventory entries are unmapped: {preview}{suffix}")

    merged = [
        merged_by_identity[(item["asset"], item["key"])]
        for item in inventory
        if (item["asset"], item["key"]) in merged_by_identity
    ]
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(merged, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    report = {
        "inventory": str(inventory_path),
        "mappingFiles": [str(path) for path in mapping_paths],
        "inventoryEntries": len(inventory),
        "mappedEntries": len(merged),
        "unmappedEntries": len(missing),
        "allowUnmapped": allow_unmapped,
    }
    if report_path is not None:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
            newline="\n",
        )
    print(
        f"MERGED inventory={len(inventory)} mapped={len(merged)} "
        f"unmapped={len(missing)} output={output_path}"
    )
    return len(merged)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inventory", type=Path)
    parser.add_argument("mappings", nargs="+", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--allow-unmapped", action="store_true")
    args = parser.parse_args()
    merge_mappings(
        args.inventory.resolve(),
        [path.resolve() for path in args.mappings],
        args.output.resolve(),
        args.report.resolve() if args.report else None,
        args.allow_unmapped,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
