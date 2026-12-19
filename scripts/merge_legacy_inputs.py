"""Merge translated legacy asset roots with byte-identical collision checks."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from pathlib import Path


def _resolved(path: Path) -> Path:
    return path.expanduser().resolve()


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _files(root: Path) -> list[tuple[str, Path]]:
    records: list[tuple[str, Path]] = []
    for path in sorted(root.rglob("*")):
        if path.is_file():
            records.append((path.relative_to(root).as_posix(), path))
    return records


def merge(sources: list[Path], output: Path, report_path: Path | None) -> dict:
    source_roots = [_resolved(source) for source in sources]
    output_root = _resolved(output)
    if not source_roots:
        raise ValueError("at least one source root is required")
    if len(set(source_roots)) != len(source_roots):
        raise ValueError("source roots must be unique")
    for source in source_roots:
        if not source.is_dir():
            raise FileNotFoundError(f"source directory not found: {source}")
        if source == output_root or output_root.is_relative_to(source):
            raise ValueError(f"output must be outside source root: {source}")

    if output_root.exists() and any(output_root.iterdir()):
        raise ValueError(f"output directory must be absent or empty: {output_root}")

    by_relative: dict[str, list[tuple[int, Path, str]]] = {}
    per_source: list[dict] = []
    for index, source in enumerate(source_roots):
        records = _files(source)
        asset_uassets = sum(relative.lower().endswith(".uasset") for relative, _ in records)
        asset_uexps = sum(relative.lower().endswith(".uexp") for relative, _ in records)
        total_bytes = sum(path.stat().st_size for _, path in records)
        per_source.append({
            "root": str(source),
            "files": len(records),
            "uasset": asset_uassets,
            "uexp": asset_uexps,
            "bytes": total_bytes,
        })
        for relative, path in records:
            by_relative.setdefault(relative, []).append((index, path, _sha256(path)))

    collisions: list[dict] = []
    for relative, records in sorted(by_relative.items()):
        if len(records) < 2:
            continue
        hashes = {record[2] for record in records}
        if len(hashes) != 1:
            roots = [str(source_roots[record[0]]) for record in records]
            raise ValueError(f"non-identical collision at {relative}: {roots}")
        collisions.append({
            "path": relative,
            "sources": [str(source_roots[record[0]]) for record in records],
            "sha256": records[0][2],
        })

    output_root.mkdir(parents=True, exist_ok=True)
    copied = 0
    unique_bytes = 0
    copied_paths: set[str] = set()
    for source in source_roots:
        for relative, path in _files(source):
            if relative in copied_paths:
                continue
            destination = output_root / Path(relative)
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, destination)
            copied_paths.add(relative)
            copied += 1
            unique_bytes += path.stat().st_size

    report = {
        "sources": per_source,
        "output": str(output_root),
        "copied_files": copied,
        "unique_bytes": unique_bytes,
        "unique_paths": len(copied_paths),
        "identical_collisions": collisions,
    }
    if report_path is not None:
        report_target = _resolved(report_path)
        report_target.parent.mkdir(parents=True, exist_ok=True)
        report_target.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    print(
        f"MERGED sources={len(source_roots)} files={copied} "
        f"identical_collisions={len(collisions)} bytes={unique_bytes} "
        f"output={output_root}"
    )
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--report", type=Path)
    parser.add_argument("sources", type=Path, nargs="+")
    args = parser.parse_args()
    merge(args.sources, args.output, args.report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
