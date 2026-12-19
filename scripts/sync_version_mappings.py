"""Build version-specific localization mappings from stable source identities.

Cooked offsets change between game builds, while the asset path and source text
usually remain stable.  This tool migrates reviewed targets to the current
inventory and applies explicit overrides for new or materially changed text.
It never falls back to the English source as a fake translation.
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter, defaultdict, deque
from pathlib import Path
from typing import Any

try:
    from .richtext import validate_richtext
except ImportError:
    from richtext import validate_richtext


_BRACE_TOKEN = re.compile(r"\{[^{}]*\}")
_TAG_TOKEN = re.compile(r"<[^>]*>")
_PRINTF_TOKEN = re.compile(r"%(?:\d+\$)?[+#0\- ]*\d*(?:\.\d+)?[sdif](?![A-Za-z])")


def _load(path: Path) -> Any:
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".jsonl":
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    return json.loads(text)


def _write(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def _override_records(path: Path) -> list[dict[str, str]]:
    payload = _load(path)
    if isinstance(payload, dict):
        records: list[dict[str, str]] = []
        for identity, target in payload.items():
            if "\n" not in identity:
                raise ValueError(
                    "object override keys must be '<asset>\\n<source>': "
                    f"{identity!r}"
                )
            asset, source = identity.split("\n", 1)
            records.append({"asset": asset, "source": source, "target": target})
        payload = records
    if not isinstance(payload, list):
        raise ValueError(f"override file must be a JSON array or object: {path}")
    result: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for index, item in enumerate(payload):
        if not isinstance(item, dict) or any(
            not isinstance(item.get(field), str) for field in ("asset", "source", "target")
        ):
            raise ValueError(f"invalid override at {path}:{index}")
        identity = (item["asset"], item["source"])
        if identity in seen:
            raise ValueError(f"duplicate override identity: {identity}")
        seen.add(identity)
        result.append({field: item[field] for field in ("asset", "source", "target")})
    return result


def _validate_serialized_inventory(items: list[dict[str, Any]]) -> None:
    seen: set[tuple[str, int]] = set()
    for index, item in enumerate(items):
        if not isinstance(item.get("asset"), str) or not isinstance(item.get("source"), str):
            raise ValueError(f"serialized inventory item {index} is missing asset/source")
        if not isinstance(item.get("offset"), int):
            raise ValueError(f"serialized inventory item {index} is missing offset")
        identity = (item["asset"], item["offset"])
        if identity in seen:
            raise ValueError(f"duplicate serialized inventory identity: {identity}")
        seen.add(identity)


def _validate_target(source: str, target: str, identity: object) -> None:
    if "\x00" in target:
        raise ValueError(f"target contains NUL: {identity}")
    validate_richtext(target)
    for pattern, label in (
        (_BRACE_TOKEN, "brace"),
        (_TAG_TOKEN, "tag"),
        (_PRINTF_TOKEN, "printf"),
    ):
        if Counter(pattern.findall(source)) != Counter(pattern.findall(target)):
            raise ValueError(f"{label} token mismatch for {identity}")
    if source.count("%") != target.count("%"):
        raise ValueError(f"percent token mismatch for {identity}")
    if source.count("\n") != target.count("\n"):
        raise ValueError(f"newline token mismatch for {identity}")


def _replace_tokens(target: str, pattern: re.Pattern[str], replacements: list[str]) -> str:
    iterator = iter(replacements)

    def replace(_match: re.Match[str]) -> str:
        return next(iterator, "")

    result = pattern.sub(replace, target)
    remaining = list(iterator)
    if remaining:
        result += " " + " ".join(remaining)
    return result


def _reconcile_target(old_source: str, new_source: str, old_target: str) -> str:
    """Keep an older reviewed translation structurally valid after a source edit.

    This is intentionally conservative.  New prose is not machine-translated;
    the function only carries over the reviewed Chinese text and updates
    placeholders so a later human override can be validated and applied.
    Changed rich-text markup requires an explicit reviewed override: a tag
    multiset cannot determine where status names/icons belong in Chinese.
    """

    if _TAG_TOKEN.findall(old_source) != _TAG_TOKEN.findall(new_source):
        raise ValueError('changed rich-text tags need an explicit reviewed override')
    validate_richtext(old_target)
    target = _replace_tokens(old_target, _BRACE_TOKEN, _BRACE_TOKEN.findall(new_source))

    desired_newlines = new_source.count("\n")
    current_newlines = target.count("\n")
    if current_newlines < desired_newlines:
        target += "\n" * (desired_newlines - current_newlines)
    elif current_newlines > desired_newlines:
        remove = current_newlines - desired_newlines
        chars = list(target)
        index = len(chars) - 1
        while index >= 0 and remove:
            if chars[index] == "\n":
                chars.pop(index)
                remove -= 1
            index -= 1
        target = "".join(chars)
    return target


def sync_stringtable(
    old_mapping_path: Path,
    new_inventory_path: Path,
    override_paths: list[Path],
    output_path: Path,
    allow_reconciled: bool,
) -> int:
    old_mapping = _load(old_mapping_path)
    inventory = _load(new_inventory_path)
    if not isinstance(old_mapping, list) or not isinstance(inventory, list):
        raise ValueError("StringTable mapping and inventory must be arrays")

    old_by_id = {(item["asset"], item["key"]): item for item in old_mapping}
    override_by_id: dict[tuple[str, str], str] = {}
    for override_path in override_paths:
        overrides_payload = _load(override_path)
        if not isinstance(overrides_payload, dict):
            raise ValueError(f"StringTable overrides must be an object: {override_path}")
        nested = all(isinstance(value, dict) for value in overrides_payload.values())
        if nested:
            for asset, entries in overrides_payload.items():
                for key, target in entries.items():
                    if not isinstance(asset, str) or not isinstance(key, str) or not isinstance(target, str):
                        raise ValueError(f"invalid StringTable override identity: {asset!r}::{key!r}")
                    identity = (asset, key)
                    if identity in override_by_id and override_by_id[identity] != target:
                        raise ValueError(f"conflicting StringTable override: {identity}")
                    override_by_id[identity] = target
        else:
            for identity_text, target in overrides_payload.items():
                if "\n" not in identity_text or not isinstance(target, str):
                    raise ValueError(f"invalid StringTable override identity: {identity_text!r}")
                asset, key = identity_text.split("\n", 1)
                identity = (asset, key)
                if identity in override_by_id and override_by_id[identity] != target:
                    raise ValueError(f"conflicting StringTable override: {identity}")
                override_by_id[identity] = target

    result: list[dict[str, str]] = []
    reconciled = 0
    missing: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for index, item in enumerate(inventory):
        required = ("asset", "key", "source")
        if any(not isinstance(item.get(field), str) for field in required):
            raise ValueError(f"invalid StringTable inventory at {index}")
        identity = (item["asset"], item["key"])
        if identity in seen:
            raise ValueError(f"duplicate StringTable inventory identity: {identity}")
        seen.add(identity)
        old = old_by_id.get(identity)
        if identity in override_by_id:
            target = override_by_id[identity]
        elif old is None:
            missing.append(identity)
            continue
        elif old["source"] == item["source"]:
            target = old["target"]
        else:
            if not allow_reconciled:
                missing.append(identity)
                continue
            target = _reconcile_target(old["source"], item["source"], old["target"])
            reconciled += 1
        _validate_target(item["source"], target, identity)
        result.append(
            {
                "asset": item["asset"],
                "key": item["key"],
                "source": item["source"],
                "target": target,
            }
        )

    if missing:
        preview = ", ".join(f"{a}::{k}" for a, k in missing[:8])
        raise ValueError(f"{len(missing)} StringTable entries need explicit overrides: {preview}")
    _write(output_path, result)
    print(
        f"SYNC StringTable inventory={len(inventory)} mapped={len(result)} "
        f"reconciled={reconciled} output={output_path}"
    )
    return len(result)


def sync_serialized(
    old_mapping_path: Path,
    new_inventory_path: Path,
    override_paths: list[Path],
    output_path: Path,
) -> int:
    old_mapping = _load(old_mapping_path)
    inventory = _load(new_inventory_path)
    if not isinstance(old_mapping, list) or not isinstance(inventory, list):
        raise ValueError("serialized mapping and inventory must be arrays")
    _validate_serialized_inventory(inventory)
    overrides: list[dict[str, str]] = []
    for override_path in override_paths:
        overrides.extend(_override_records(override_path))
    override_by_key = {(item["asset"], item["source"]): item["target"] for item in overrides}
    old_targets: dict[tuple[str, str], deque[str]] = defaultdict(deque)
    for index, item in enumerate(old_mapping):
        required = ("asset", "offset", "source", "target")
        if any(field not in item for field in required):
            raise ValueError(f"invalid serialized mapping at {old_mapping_path}:{index}")
        old_targets[(item["asset"], item["source"])].append(item["target"])
    # A single source string is often serialized more than once in a cooked
    # DataTable (for example, a reward label reused by several mission rows).
    # Once the occurrence-aware queue is exhausted, the first reviewed target
    # is still the correct source-identity fallback for the extra occurrences.
    old_fallback = {key: targets[0] for key, targets in old_targets.items()}

    result: list[dict[str, Any]] = []
    for item in inventory:
        key = (item["asset"], item["source"])
        if key in override_by_key:
            target = override_by_key[key]
        elif old_targets[key]:
            target = old_targets[key].popleft()
        elif key in old_fallback:
            target = old_fallback[key]
        else:
            continue
        _validate_target(item["source"], target, (item["asset"], item["offset"]))
        result.append(
            {
                "asset": item["asset"],
                "offset": item["offset"],
                "source": item["source"],
                "target": target,
            }
        )
    _write(output_path, result)
    print(
        f"SYNC serialized inventory={len(inventory)} mapped={len(result)} "
        f"overrides={len(overrides)} output={output_path}"
    )
    return len(result)


def sync_textconst(
    inventory_path: Path,
    override_path: Path,
    output_path: Path,
) -> int:
    inventory = _load(inventory_path)
    overrides = _override_records(override_path)
    if not isinstance(inventory, list):
        raise ValueError("TextConst inventory must be a JSONL array")
    override_by_source: dict[str, str] = {}
    for item in overrides:
        if item["source"] in override_by_source and override_by_source[item["source"]] != item["target"]:
            raise ValueError(f"TextConst source has conflicting targets: {item['source']!r}")
        override_by_source[item["source"]] = item["target"]
    result: list[dict[str, Any]] = []
    for index, item in enumerate(inventory):
        if not isinstance(item.get("asset"), str) or not isinstance(item.get("offset"), int):
            raise ValueError(f"invalid TextConst inventory at {index}")
        target = override_by_source.get(item.get("source"))
        if target is None:
            continue
        _validate_target(item["source"], target, (item["asset"], item["offset"]))
        result.append(
            {
                "asset": item["asset"],
                "offset": item["offset"],
                "source": item["source"],
                "target": target,
            }
        )
    _write(output_path, result)
    print(f"SYNC textconst inventory={len(inventory)} mapped={len(result)} output={output_path}")
    return len(result)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    st = subparsers.add_parser("stringtable")
    st.add_argument("old_mapping", type=Path)
    st.add_argument("new_inventory", type=Path)
    st.add_argument("overrides", nargs="+", type=Path)
    st.add_argument("--output", type=Path, required=True)
    st.add_argument("--allow-reconciled", action="store_true")

    raw = subparsers.add_parser("serialized")
    raw.add_argument("old_mapping", type=Path)
    raw.add_argument("new_inventory", type=Path)
    raw.add_argument("overrides", nargs="+", type=Path)
    raw.add_argument("--output", type=Path, required=True)

    textconst = subparsers.add_parser("textconst")
    textconst.add_argument("inventory", type=Path)
    textconst.add_argument("overrides", type=Path)
    textconst.add_argument("--output", type=Path, required=True)

    args = parser.parse_args()
    if args.command == "stringtable":
        sync_stringtable(
            args.old_mapping.resolve(),
            args.new_inventory.resolve(),
            [path.resolve() for path in args.overrides],
            args.output.resolve(),
            args.allow_reconciled,
        )
    elif args.command == "serialized":
        sync_serialized(
            args.old_mapping.resolve(),
            args.new_inventory.resolve(),
            [path.resolve() for path in args.overrides],
            args.output.resolve(),
        )
    else:
        sync_textconst(args.inventory.resolve(), args.overrides.resolve(), args.output.resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
