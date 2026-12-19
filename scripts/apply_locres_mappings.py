"""Apply reviewed native localization entries to a copied UE locres file."""

from __future__ import annotations

import argparse
import json
import zlib
from pathlib import Path

from pylocres import Entry, LocresFile, Namespace


def source_hash(text: str) -> int:
    """UE FCrc::StrCrc32<TCHAR>: zero-extend each UTF-16 code unit to 32 bits.

    pylocres.entry_hash is CityHash and is NOT an FText source-string CRC.
    Namespace/key hashing inside the locres writer still uses its own algorithm.
    """
    units = text.encode('utf-16-le', errors='surrogatepass')
    expanded = b''.join(units[i:i+2] + b'\0\0' for i in range(0, len(units), 2))
    return zlib.crc32(expanded)


REQUIRED_FIELDS = {"namespace", "key", "source", "target"}


def _load_mappings(path: Path, *, allow_fallback=False) -> list[dict[str, str]]:
    rows = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(rows, list) or not rows:
        raise ValueError(f"mapping must be a non-empty JSON array: {path}")
    validated: list[dict[str, str]] = []
    for index, row in enumerate(rows):
        if not isinstance(row, dict) or not REQUIRED_FIELDS <= set(row):
            raise ValueError(f"mapping row {index} is missing required fields")
        if any(not isinstance(row[field], str) or (not row[field] and field != 'namespace') for field in REQUIRED_FIELDS):
            raise ValueError(f"mapping row {index} contains an empty/non-string field")
        if not allow_fallback and row["source"] == row["target"]:
            raise ValueError(f"mapping row {index} is an identity translation")
        validated.append(
            {field: row[field] for field in REQUIRED_FIELDS}
            | ({"file": row["file"]} if isinstance(row.get("file"), str) else {})
        )
    return validated


def apply(source_path: Path, mapping_path: Path, output_path: Path, *, allow_fallback=False) -> int:
    source_path = source_path.resolve()
    mapping_path = mapping_path.resolve()
    output_path = output_path.resolve()
    if not source_path.is_file():
        raise FileNotFoundError(f"source locres not found: {source_path}")
    if source_path == output_path:
        raise ValueError("refusing to overwrite the source locres")

    rows = _load_mappings(mapping_path, allow_fallback=allow_fallback)
    source_files = {row["file"] for row in rows if "file" in row}
    if len(source_files) > 1:
        raise ValueError("all rows in one invocation must target the same locres path")

    locres = LocresFile()
    locres.read(source_path)
    for row in rows:
        namespace = locres[row["namespace"]]
        if namespace is None:
            namespace = Namespace(row["namespace"])
            locres.add(namespace)

        expected_hash = source_hash(row["source"])
        existing = namespace[row["key"]]
        if existing is not None:
            if existing.hash != expected_hash or existing.translation != row["target"]:
                raise ValueError(
                    f"refusing to replace existing locres entry "
                    f"{row['namespace']}:{row['key']}"
                )
            continue
        namespace.add(Entry(row["key"], row["target"], expected_hash, is_hash=True))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(locres.to_binary())

    check = LocresFile()
    check.read(output_path)
    for row in rows:
        namespace = check[row["namespace"]]
        entry = namespace[row["key"]] if namespace is not None else None
        if entry is None or entry.hash != source_hash(row["source"]) or entry.translation != row["target"]:
            raise ValueError(
                f"locres read-back mismatch for {row['namespace']}:{row['key']}"
            )

    print(
        f"VERIFIED locres={output_path} added_or_present={len(rows)} "
        f"namespaces={len(check.namespaces)}"
    )
    return len(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("mapping", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    apply(args.source, args.mapping, args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
