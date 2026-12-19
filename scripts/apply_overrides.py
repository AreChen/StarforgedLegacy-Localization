"""Apply shared term and identity-specific translation overrides to a mapping."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def _load_list(path: Path) -> list[dict[str, Any]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, list) or any(not isinstance(item, dict) for item in payload):
        raise ValueError(f"expected a JSON array of objects: {path}")
    return payload


def _load_terms(path: Path | None) -> dict[str, str]:
    if path is None:
        return {}
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or any(
        not isinstance(source, str) or not isinstance(target, str)
        for source, target in payload.items()
    ):
        raise ValueError(f"expected a JSON object mapping source to target: {path}")
    return payload


def apply(
    base_path: Path,
    output_path: Path,
    term_path: Path | None,
    identity_paths: list[Path],
) -> None:
    records = _load_list(base_path)
    terms = _load_terms(term_path)
    term_hits = 0
    for record in records:
        source = record.get("source")
        if source in terms:
            record["target"] = terms[source]
            term_hits += 1

    identity_fields = "key" if any("key" in item for item in records) else "offset"
    by_identity = {(item.get("asset"), item.get(identity_fields)): item for item in records}
    identity_hits = 0
    for path in identity_paths:
        for override in _load_list(path):
            identity = (override.get("asset"), override.get(identity_fields))
            if identity not in by_identity:
                raise ValueError(f"override identity is not in base mapping: {identity} ({path})")
            if not isinstance(override.get("target"), str):
                raise ValueError(f"override target is not a string: {path}: {identity}")
            if "source" in override and override["source"] != by_identity[identity].get("source"):
                raise ValueError(f"override source mismatch: {path}: {identity}")
            by_identity[identity]["target"] = override["target"]
            identity_hits += 1

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        f"OVERRIDES records={len(records)} term_hits={term_hits} "
        f"identity_hits={identity_hits} output={output_path.resolve()}"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--terms", type=Path)
    parser.add_argument("--identity", type=Path, action="append", default=[])
    args = parser.parse_args()
    apply(args.base.resolve(), args.output.resolve(), args.terms.resolve() if args.terms else None, [p.resolve() for p in args.identity])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
