"""Repair only the StringTable metadata needed by the 0.3.2 runtime.

The cooked file named ``StringTables/ST_UI`` currently carries the internal
table ID ``ST_TextFormats``. FText StringTable references in the settings and
run-statistics widgets therefore resolve to a missing-entry placeholder or to
the literal ``LOCATABLE(...)`` expression. This script changes only that
table ID in a copied legacy root; it deliberately does not touch blueprint
bytecode or hard-coded DataTable offsets.
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

try:
    from .repair_runtime_overlay import _patch_table
except ImportError:  # Direct execution: python scripts/repair_runtime_metadata.py ...
    from repair_runtime_overlay import _patch_table


ST_UI = "Untitled_Space_Game/Content/SpaceGame/StringTables/ST_UI.uexp"


def repair(input_root: Path, output_root: Path) -> None:
    input_root = input_root.resolve()
    output_root = output_root.resolve()
    if not input_root.is_dir():
        raise FileNotFoundError(input_root)
    if output_root == input_root or output_root.is_relative_to(input_root):
        raise ValueError("output must be outside the input root")
    if output_root.exists():
        raise FileExistsError(output_root)

    shutil.copytree(input_root, output_root)
    _patch_table(input_root, output_root, ST_UI, "ST_TextFormats", "ST_UI", ())
    print(f"SUMMARY\ttable=1\toutput={output_root}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    repair(args.input, args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
