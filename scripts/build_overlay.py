"""Build and statically verify a UE5.7 IoStore overlay with retoc."""

from __future__ import annotations

import argparse
import os
import subprocess
from pathlib import Path


def resolve_retoc(explicit: Path | None) -> Path:
    candidates = []
    if explicit is not None:
        candidates.append(explicit)
    env_path = os.environ.get("STARFORGED_RETOC")
    if env_path:
        candidates.append(Path(env_path))
    for candidate in candidates:
        if candidate.is_file():
            return candidate.resolve()
    raise FileNotFoundError("retoc.exe not found; pass --retoc or set STARFORGED_RETOC")


def run_retoc(retoc: Path, args: list[str]) -> None:
    # Keep the repository's RTK command policy in the reproducible workflow.
    command = ["rtk", "proxy", str(retoc), *args]
    subprocess.run(command, check=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="legacy extraction containing .uasset/.uexp and scriptobjects.bin")
    parser.add_argument("output", type=Path, help="output .utoc; retoc also creates matching .ucas/.pak files")
    parser.add_argument("--retoc", type=Path)
    parser.add_argument("--version", default="UE5_7", choices=["UE5_5", "UE5_6", "UE5_7"])
    args = parser.parse_args()

    input_root = args.input.resolve()
    output_utoc = args.output.resolve()
    if not input_root.is_dir():
        raise SystemExit(f"legacy input not found: {input_root}")
    if output_utoc.suffix.lower() != ".utoc":
        raise SystemExit("output must have a .utoc extension")
    if output_utoc.is_relative_to(input_root):
        raise SystemExit("output must be outside the legacy input directory")
    output_utoc.parent.mkdir(parents=True, exist_ok=True)
    retoc = resolve_retoc(args.retoc)

    run_retoc(retoc, [
        "to-zen",
        "--version", args.version,
        "--no-parallel",
        str(input_root),
        str(output_utoc),
    ])
    run_retoc(retoc, ["verify", str(output_utoc)])
    run_retoc(retoc, ["info", str(output_utoc)])
    print(f"OUTPUT\t{output_utoc}")
    for suffix in (".utoc", ".ucas", ".pak"):
        companion = output_utoc.with_suffix(suffix)
        if companion.is_file():
            print(f"ARTIFACT\t{companion}\t{companion.stat().st_size}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
