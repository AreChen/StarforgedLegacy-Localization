"""Verify the complete Starforged Legacy 0.3.3 Chinese overlay release.

This verifies generated work products only.  It never installs files or claims
runtime verification.  IoStore UEXP payloads must roundtrip byte-for-byte;
retoc may normalize UAsset package headers, which are parsed independently.
"""

from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path

from fontTools.ttLib import TTFont
from pylocres import LocresFile

from apply_locres_mappings import source_hash
from audit_stringtable_refs import audit
from raw_fstring import encode_serialized_value, read_serialized_value
from stringtable import parse_string_table
from verify_legacy_candidate import verify


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "work/starforged-0.3.3/legacy-all"
SOURCE_PAKS = ROOT / "work/starforged-0.3.3/source-paks"
STAGE = ROOT / "work/v23-candidate"
ROUNDTRIP = ROOT / "work/v23-roundtrip"
PAK_INPUT = ROOT / "work/v23-pak-input"
PAK_ROUNDTRIP = ROOT / "work/v23-pak-roundtrip"
FONT_BASELINE = ROOT / "work/v19-pak-input"
PACKAGE = ROOT / "work/package-v23"
STRINGTABLE_MAPPING = ROOT / "work/starforged-0.3.3/stringtable-mapping-v23-validated.json"
STRINGTABLE_REPORT = ROOT / "work/starforged-0.3.3/stringtable-mapping-v23-report.json"
RAW_MAPPING = ROOT / "work/starforged-0.3.3/raw-mapping-v23.json"
RAW_STAGE = ROOT / "work/v23-raw"
RAW_REPORT = ROOT / "work/starforged-0.3.3/raw-mapping-v23-report.json"
LOCRES_MAPPING = ROOT / "work/starforged-0.3.3/locres-mapping-v23.json"
LOCRES_REPORT = ROOT / "work/starforged-0.3.3/locres-mapping-v23-report.json"
REPORT = ROOT / "work/v23-final-verification.json"

SOURCE_CONTAINER_HASHES = {
    "global.utoc": "BA7791CEFA2C81275CDC0E66673DD5BC3AD69787FA7BDB03789CDFB6ADEA4F12",
    "global.ucas": "5C30C0CBD27FE0F46A8B0C6D0A75D21DB0CBC63E61B9134641A13C17B3CEA9C4",
    "Untitled_Space_Game-Windows.utoc": "2B225C833AC55C6AC668A24153A854BCAE9FEAEFA7D937E4DA55B5832FF446D3",
    "Untitled_Space_Game-Windows.ucas": "63AA6ABF629ACE389F2A9256C413B55267B7E716101E8445D36C0D042A8690F1",
    "Untitled_Space_Game-Windows.pak": "9BB44E9CE8C4F0B7F8367CA61136FC34DB51B85E730C4BE2E8C23C8AA98FD378",
}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def _load(path: Path) -> list[dict]:
    payload = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(payload, list):
        raise ValueError(f"expected JSON array: {path}")
    return payload


def _load_object(path: Path) -> dict:
    payload = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(payload, dict):
        raise ValueError(f"expected JSON object: {path}")
    return payload


def _file_hashes(root: Path) -> dict[str, str]:
    return {
        path.relative_to(root).as_posix(): _sha256(path)
        for path in root.rglob("*")
        if path.is_file()
    }


def _verify_source_baseline() -> None:
    actual = {name: _sha256(SOURCE_PAKS / name) for name in SOURCE_CONTAINER_HASHES}
    if actual != SOURCE_CONTAINER_HASHES:
        raise ValueError(f"0.3.3 source-container hashes changed: {actual}")


def _verify_migration_reports() -> tuple[int, int]:
    stringtables = _load_object(STRINGTABLE_REPORT)
    if stringtables.get("unmappedEntries") != 0 or stringtables.get("mappedEntries") != 2107:
        raise ValueError("current StringTable migration is incomplete")

    raw = _load_object(RAW_REPORT)
    if raw.get("missingAssets") or raw.get("ambiguousOccurrences"):
        raise ValueError("raw FString migration still has missing assets or ambiguous occurrences")
    if raw.get("mappedOccurrences") != 1933:
        raise ValueError("raw FString migration count changed")

    locres = _load_object(LOCRES_REPORT)
    if locres.get("nativeMissing") or locres.get("droppedIdentityCollisions"):
        raise ValueError("locres migration still has missing native identities or unresolved collisions")
    if locres.get("mappedEntries") != 2133:
        raise ValueError("locres migration count changed")
    return len(raw.get("missingSources", [])), len(locres.get("unknown", []))


def _verify_iostore_roundtrip() -> tuple[int, int]:
    verify(STAGE, ROOT / "work/v23-candidate-verification.json", 252)
    verify(ROUNDTRIP, ROOT / "work/v23-roundtrip-verification.json", 252)

    staged_exports = {
        path.relative_to(STAGE).as_posix(): _sha256(path)
        for path in STAGE.rglob("*.uexp")
    }
    unpacked_exports = {
        path.relative_to(ROUNDTRIP).as_posix(): _sha256(path)
        for path in ROUNDTRIP.rglob("*.uexp")
    }
    if staged_exports != unpacked_exports:
        raise ValueError("IoStore UEXP roundtrip differs from the staged candidate")
    if (STAGE / "scriptobjects.bin").read_bytes() != (ROUNDTRIP / "scriptobjects.bin").read_bytes():
        raise ValueError("roundtripped ScriptObjects differs")

    stage_headers = {path.relative_to(STAGE).as_posix(): _sha256(path) for path in STAGE.rglob("*.uasset")}
    unpack_headers = {
        path.relative_to(ROUNDTRIP).as_posix(): _sha256(path)
        for path in ROUNDTRIP.rglob("*.uasset")
    }
    normalized = sum(stage_headers[path] != unpack_headers[path] for path in stage_headers)
    return len(staged_exports), normalized


def _verify_stringtables() -> tuple[int, int]:
    rows = _load(STRINGTABLE_MAPPING)
    by_asset: dict[str, dict[str, str]] = {}
    for row in rows:
        by_asset.setdefault(row["asset"], {})[row["key"]] = row["target"]
    for asset, expected in by_asset.items():
        values = {
            entry.key: entry.value
            for entry in parse_string_table((ROUNDTRIP / asset).read_bytes()).entries
        }
        mismatches = {key: (target, values.get(key)) for key, target in expected.items() if values.get(key) != target}
        if mismatches:
            raise ValueError(f"packed StringTable mismatch in {asset}: {list(mismatches.items())[:3]}")
    return len(rows), len(by_asset)


def _relocated_offset(original: bytes, rows: list[dict], offset: int) -> int:
    shift = 0
    for row in sorted(rows, key=lambda item: item["offset"]):
        if row["offset"] >= offset:
            break
        value = read_serialized_value(original, row["offset"])
        replacement = encode_serialized_value(row["target"], value.encoding)
        shift += len(replacement) - (value.end - (value.start - 4))
    return offset + shift


def _verify_raw_and_leaderboard() -> tuple[int, int]:
    rows = _load(RAW_MAPPING)
    grouped: dict[str, list[dict]] = {}
    for row in rows:
        grouped.setdefault(row["asset"], []).append(row)
    for asset in grouped:
        if (RAW_STAGE / asset).read_bytes() != (ROUNDTRIP / asset).read_bytes():
            raise ValueError(f"packed raw FString asset differs from applied mapping output: {asset}")

    leaderboard_asset = (
        "Untitled_Space_Game/Content/SpaceGame/Blueprints/UI_V2/Leaderboard/"
        "WBP_Top_Leaderboard.uexp"
    )
    leaderboard = sorted(grouped[leaderboard_asset], key=lambda row: row["offset"])
    expected_display = [
        (90, "Resets in {0}"),
        (729, "Loading"),
        (821, "Leaderboards are disabled in the public beta build."),
        (956, "Highscore Leaderboard"),
        (2411, "Standard"),
        (2449, "Endless"),
        (2523, "Combat Circuit"),
    ]
    if [(row["offset"], row["source"]) for row in leaderboard] != expected_display:
        raise ValueError("leaderboard display mapping changed unexpectedly")

    original = (SOURCE / leaderboard_asset).read_bytes()
    localized = (ROUNDTRIP / leaderboard_asset).read_bytes()
    for backend_offset, expected in ((2424, "Standard"), (2461, "Endless")):
        if read_serialized_value(original, backend_offset).text != expected:
            raise ValueError(f"original leaderboard backend ID changed at {backend_offset}")
        localized_offset = _relocated_offset(original, leaderboard, backend_offset)
        if read_serialized_value(localized, localized_offset).text != expected:
            raise ValueError(f"localized leaderboard backend ID was translated: {expected}")
    return len(rows), len(grouped)


def _verify_pak_and_locres() -> tuple[int, int, int]:
    staged = _file_hashes(PAK_INPUT)
    unpacked = _file_hashes(PAK_ROUNDTRIP)
    if staged != unpacked or len(staged) != 13:
        raise ValueError("PAK roundtrip mismatch or unexpected entry count")

    fonts = sorted(path for path in PAK_ROUNDTRIP.rglob("*.ufont"))
    if len(fonts) != 9:
        raise ValueError(f"expected 9 font faces, found {len(fonts)}")
    for font in fonts:
        relative = font.relative_to(PAK_ROUNDTRIP)
        if font.read_bytes() != (FONT_BASELINE / relative).read_bytes():
            raise ValueError(f"font payload changed: {relative}")

    rows = _load(LOCRES_MAPPING)
    locres_paths = (
        "Engine/Content/Localization/Engine/en/Engine.locres",
        "Untitled_Space_Game/Content/Localization/Game/en/Game.locres",
    )
    for relative in locres_paths:
        locres = LocresFile()
        locres.read(PAK_ROUNDTRIP / relative)
        for row in rows:
            namespace = locres[row["namespace"]]
            entry = namespace[row["key"]] if namespace is not None else None
            if (
                entry is None
                or entry.hash != source_hash(row["source"])
                or entry.translation != row["target"]
            ):
                raise ValueError(f"packed locres mismatch: {row['namespace']}:{row['key']}")
    return len(staged), len(fonts), len(rows)


def _verify_glyphs(extra_targets=()) -> int:
    targets = [row["target"] for path in (STRINGTABLE_MAPPING, RAW_MAPPING, LOCRES_MAPPING) for row in _load(path)]
    targets.extend(extra_targets)
    characters = set("".join(targets)) - {"\n", "\r", "\t", "\u200b"}
    for font in PAK_ROUNDTRIP.rglob("*.ufont"):
        cmap = TTFont(io.BytesIO(font.read_bytes()[4:]), lazy=True).getBestCmap()
        missing = {character for character in characters if ord(character) not in cmap}
        if missing:
            raise ValueError(f"font lacks translation glyphs {sorted(missing)!r}: {font}")
    return len(characters)


def main() -> int:
    _verify_source_baseline()
    removed_raw_sources, untranslated_internal_ftext = _verify_migration_reports()
    export_count, normalized_headers = _verify_iostore_roundtrip()
    stringtable_count, stringtable_assets = _verify_stringtables()
    raw_count, raw_assets = _verify_raw_and_leaderboard()
    pak_files, font_faces, locres_count = _verify_pak_and_locres()
    references = audit(ROUNDTRIP, ROUNDTRIP)
    if references["unresolved"]:
        raise ValueError(f"unresolved packed StringTable references: {references['unresolved'][:3]}")
    glyphs = _verify_glyphs()

    package_files = {
        path.name: _sha256(path)
        for path in sorted(PACKAGE.iterdir())
        if path.is_file()
    }
    if set(package_files) != {
        "Untitled_Space_Game-Windows_P.pak",
        "Untitled_Space_Game-Windows_P.ucas",
        "Untitled_Space_Game-Windows_P.utoc",
    }:
        raise ValueError(f"unexpected package files: {sorted(package_files)}")
    package_sources = {
        "Untitled_Space_Game-Windows_P.pak": ROOT / "artifacts/Untitled_Space_Game-Windows_P_FontMount-v23.pak",
        "Untitled_Space_Game-Windows_P.ucas": ROOT / "artifacts/StarBornZH-0.3.3-Translation-v23.ucas",
        "Untitled_Space_Game-Windows_P.utoc": ROOT / "artifacts/StarBornZH-0.3.3-Translation-v23.utoc",
    }
    for name, source in package_sources.items():
        if (PACKAGE / name).read_bytes() != source.read_bytes():
            raise ValueError(f"staged package differs from its verified build artifact: {name}")

    report = {
        "gameVersion": "0.3.3",
        "translationVersion": "v23",
        "sourceContainersVerified": len(SOURCE_CONTAINER_HASHES),
        "assetsVerified": export_count,
        "exportsRoundtrippedByteExact": export_count,
        "normalizedUassetHeaders": normalized_headers,
        "stringTableAssets": stringtable_assets,
        "stringTableEntriesVerified": stringtable_count,
        "rawAssets": raw_assets,
        "rawEntriesApplied": raw_count,
        "removedRawSourceIdentities": removed_raw_sources,
        "leaderboardBackendIdsPreserved": ["Standard", "Endless"],
        "stringTableReferences": references["references"],
        "unresolvedStringTableReferences": 0,
        "locresEntriesVerifiedPerFile": locres_count,
        "untranslatedInternalOrDebugFText": untranslated_internal_ftext,
        "pakFilesRoundtripped": pak_files,
        "fontFacesUnchanged": font_faces,
        "translationGlyphsVerified": glyphs,
        "runtimeVerified": False,
        "files": package_files,
    }
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
