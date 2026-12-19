"""Inventory cooked asset FText namespace/key/source identities.

The scanner recognizes the localized forms used by this project:
history-0 property FText values with GUID or semantic keys and localized Blueprint
``EX_TextConst`` operands.  It does not classify arbitrary ASCII/FName data as
display text.
"""

from __future__ import annotations

import argparse
import json
import re
import struct
from pathlib import Path
from typing import Any

try:
    from .raw_fstring import read_serialized_value
    from .textconst import parse_localized_textconst
except ImportError:  # Direct execution
    from raw_fstring import read_serialized_value
    from textconst import parse_localized_textconst


GUID_FSTRING = re.compile(rb"[0-9A-Fa-f]{32}\x00")
TEXTCONST_PREFIX = b"\x29\x01\x1f"


def named_properties(data: bytes):
    """Recognize base-history FText with a nonempty namespace and named key.

    Some new presentation rows use semantic keys rather than GUIDs. Require
    the serialized FText flags/history header and all three full FStrings;
    arbitrary adjacent strings and history-11 StringTable lookups are excluded.
    """
    # Restrict candidates before decoding: current semantic namespaces are narrow
    # ASCII FStrings of 1..127 characters. This avoids millions of zero-padding
    # candidates in unrelated meshes/textures and keeps full-build scans bounded.
    pattern = re.compile(rb"\x00{5}[\x02-\x80]\x00{3}[A-Za-z_\[]")
    for match in pattern.finditer(data):
        header = match.start()
        try:
            namespace = read_serialized_value(data, header + 9)
            key = read_serialized_value(data, namespace.end + 4)
            source_offset = key.end + 4
            source = read_serialized_value(data, source_offset)
        except (UnicodeError, ValueError, struct.error):
            continue
        if not namespace.text or not re.fullmatch(r"[\w./:\[\]-]{1,128}", namespace.text):
            continue
        if not re.fullmatch(r"[\w./:-]{1,128}", key.text) or re.fullmatch(r"[0-9A-Fa-f]{32}", key.text):
            continue
        if not source.text or not all(c.isprintable() or c in "\r\n\t" for c in source.text):
            continue
        yield namespace.text, key.text, source.text, source_offset


def _property_identity(data: bytes, source_start: int) -> tuple[str, str]:
    key_start = source_start - 37
    key = read_serialized_value(data, key_start)
    if not re.fullmatch(r"[0-9A-Fa-f]{32}", key.text):
        raise ValueError("localized property key is not a GUID")
    namespace_end = key_start - 4
    candidates: list[str] = []
    for namespace_start in range(max(9, namespace_end - 256), namespace_end + 1):
        try:
            namespace = read_serialized_value(data, namespace_start)
        except (UnicodeError, ValueError):
            continue
        if (
            namespace.end == namespace_end
            and data[namespace_start - 5] == 0
            and all(char.isprintable() for char in namespace.text)
        ):
            candidates.append(namespace.text)
    if len(candidates) != 1:
        raise ValueError(f"ambiguous localized property namespace: {candidates}")
    return candidates[0], key.text


def inventory(root: Path) -> tuple[list[dict[str, Any]], dict[str, int]]:
    root = root.resolve()
    identities: dict[tuple[str, str, str], dict[str, Any]] = {}
    key_sources: dict[tuple[str, str], set[str]] = {}
    stats = {
        "files": 0,
        "propertyOccurrences": 0,
        "namedPropertyOccurrences": 0,
        "textConstOccurrences": 0,
        "rejectedPropertyCandidates": 0,
        "rejectedTextConstCandidates": 0,
    }

    def add(namespace: str, key: str, source: str, origin: str, offset: int, kind: str) -> None:
        identity = (namespace, key, source)
        key_sources.setdefault((namespace, key), set()).add(source)
        record = identities.get(identity)
        occurrence = {"asset": origin, "offset": offset, "kind": kind}
        if record is None:
            identities[identity] = {
                "namespace": namespace,
                "key": key,
                "source": source,
                "occurrences": [occurrence],
            }
        else:
            record["occurrences"].append(occurrence)

    game_root = root / "Untitled_Space_Game" / "Content" / "SpaceGame"
    search_root = game_root if game_root.is_dir() else root
    for path in sorted(search_root.rglob("*.uexp")):
        stats["files"] += 1
        data = path.read_bytes()
        origin = path.relative_to(root).as_posix()
        # VFX/mesh payloads can contain adjacent serialized namespace-like names
        # without being FText. Named display properties are scoped to gameplay
        # data and widget Blueprints, never the generic binary Assets subtree.
        if "/Assets/" not in origin:
            for namespace, key, source, offset in named_properties(data):
                add(namespace, key, source, origin, offset, "property")
                stats["propertyOccurrences"] += 1
                stats["namedPropertyOccurrences"] += 1
        for match in GUID_FSTRING.finditer(data):
            source_start = match.end() + 4
            try:
                source = read_serialized_value(data, source_start).text
                namespace, key = _property_identity(data, source_start)
            except (UnicodeError, ValueError):
                stats["rejectedPropertyCandidates"] += 1
                continue
            add(namespace, key, source, origin, source_start, "property")
            stats["propertyOccurrences"] += 1
        cursor = 0
        while True:
            prefix = data.find(TEXTCONST_PREFIX, cursor)
            if prefix < 0:
                break
            source_start = prefix + len(TEXTCONST_PREFIX)
            try:
                parsed = parse_localized_textconst(data, source_start)
            except ValueError:
                stats["rejectedTextConstCandidates"] += 1
                cursor = prefix + 1
                continue
            add(
                parsed["namespace"],
                parsed["key"],
                parsed["source"],
                origin,
                source_start,
                "textconst",
            )
            stats["textConstOccurrences"] += 1
            cursor = parsed["source_end"]

    rows = sorted(
        identities.values(),
        key=lambda row: (row["namespace"], row["key"], row["source"]),
    )
    stats["identities"] = len(rows)
    stats["identityKeys"] = len(key_sources)
    stats["identityCollisions"] = sum(
        len(sources) - 1 for sources in key_sources.values() if len(sources) > 1
    )
    return rows, stats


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
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    rows, stats = inventory(args.root.resolve())
    _write_json(args.output.resolve(), rows)
    _write_json(args.report.resolve(), stats)
    print(
        f"FTEXT files={stats['files']} identities={stats['identities']} "
        f"properties={stats['propertyOccurrences']} "
        f"textconst={stats['textConstOccurrences']} "
        f"rejected={stats['rejectedPropertyCandidates'] + stats['rejectedTextConstCandidates']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
