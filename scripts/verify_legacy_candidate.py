"""Validate a merged legacy UE5 asset directory before IoStore packing."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

try:
    from .asset_size import read_export_layouts
except ImportError:  # Direct execution: python scripts/verify_legacy_candidate.py ...
    from asset_size import read_export_layouts


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify(root: Path, report_path: Path | None, expected_assets: int | None) -> dict:
    root = root.resolve()
    if not root.is_dir():
        raise FileNotFoundError(f"legacy candidate not found: {root}")

    uassets = sorted(root.rglob("*.uasset"))
    uexps = sorted(root.rglob("*.uexp"))
    if not (root / "scriptobjects.bin").is_file():
        raise ValueError("merged legacy candidate is missing scriptobjects.bin")
    if len(uassets) != len(uexps):
        raise ValueError(f"uasset/uexp count mismatch: {len(uassets)} != {len(uexps)}")
    if expected_assets is not None and len(uassets) != expected_assets:
        raise ValueError(f"unexpected asset count: {len(uassets)} != {expected_assets}")

    assets: list[dict] = []
    for uasset in uassets:
        relative = uasset.relative_to(root).as_posix()
        uexp = uasset.with_suffix(".uexp")
        if not uexp.is_file():
            raise ValueError(f"missing UEXP companion for {relative}")
        layouts = read_export_layouts(uasset, uexp.stat().st_size)
        assets.append({
            "asset": relative,
            "exports": len(layouts),
            "uasset_bytes": uasset.stat().st_size,
            "uexp_bytes": uexp.stat().st_size,
            "uasset_sha256": _sha256(uasset),
            "uexp_sha256": _sha256(uexp),
        })

    uasset_set = {path.with_suffix(".uasset") for path in uexps}
    missing_uassets = [path.relative_to(root).as_posix() for path in sorted(uasset_set - set(uassets))]
    if missing_uassets:
        raise ValueError(f"missing UAsset companions: {missing_uassets}")

    report = {
        "root": str(root),
        "uasset_count": len(uassets),
        "uexp_count": len(uexps),
        "scriptobjects_bytes": (root / "scriptobjects.bin").stat().st_size,
        "asset_bytes": sum(item["uasset_bytes"] + item["uexp_bytes"] for item in assets),
        "export_count": sum(item["exports"] for item in assets),
        "assets": assets,
    }
    if report_path is not None:
        target = report_path.resolve()
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        f"VERIFIED assets={len(uassets)} exports={report['export_count']} "
        f"files={len(uassets) + len(uexps) + 1} root={root}"
    )
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--expected-assets", type=int)
    args = parser.parse_args()
    verify(args.root, args.report, args.expected_assets)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
