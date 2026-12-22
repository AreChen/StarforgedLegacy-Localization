# Build and release checklist

Commands run from the repo, with RTK on external executables. Use verified local
retoc/repak paths; don't install duplicate tools. Resolve `--retoc` explicitly or
set `STARFORGED_RETOC`. All paths/counts labelled v23 are a snapshot, not a generic
one-command build from a fresh clone. Extracted copyrighted inputs are not in Git.

## Public maintenance workflow

Use [maintain.py](../../../../docs/maintain.md) and the [release checklist](../../../../docs/release.md).
The active Chinese source is `translations/current`. Other languages use
`translations/locales/<tag>` and the original Western UI faces. The standalone build
checks the local originals, takes DroidSansFallback from the current PAK for zh-CN, and checks the packed
skill widget against a reviewed import/name digest. In 0.5.1 the original tooltip
uses ST_Skills at index zero. Verify the call and leave its argument intact.
Each invocation creates an isolated workspace. Only the historical commands below
depend on prior extracted releases.

## Historical 0.5.0@3459 / v25 → v26 migration

Use the exact Steam build, verified tools, normal Python (assertions enabled) and
fresh output paths. Check the game path in `release_v24.GAME`. The v24 prepare
command is specific to 0.4.1. For 0.5.0, first freeze the five originals and their
baseline.json under `work/starforged-0.5.0`. Prepare `source-paks`, full `legacy-all`
and unpacked `pak-original`. Retain v24 source extraction, FText inventory and
mappings, plus `work/v19-pak-input`. These local dependencies are excluded from Git.

The v25 extract command inventories the already unpacked files. Review missing
rows and the collision evidence after inventory. Keep the v25 mappings, migration
reports and packed roundtrip for v26. No v25 installation is needed.

```powershell
$env:PYTHONIOENCODING = 'utf-8'
rtk proxy python scripts/release_v25.py extract
rtk proxy python scripts/release_v25.py inventory
rtk proxy python scripts/release_v25.py stage
rtk proxy python scripts/release_v25.py build --retoc $retocPath --repak $repakPath
rtk proxy python scripts/release_v25.py verify
rtk proxy python scripts/release_v26.py inventory
rtk proxy python scripts/release_v26.py stage
rtk proxy python scripts/release_v26.py build --retoc $retocPath --repak $repakPath
rtk proxy python scripts/release_v26.py verify
rtk proxy python -m pytest -q
```

Stop on any failed step. v26 checks the EXE hash, compares the skill widget with
v25 and verifies 765 cooked pairs, 2,167 static lookups and 4,760 identities in
each target. Count the 802 native additions once. Recheck the nine fonts and
leaderboard service IDs. With user authorization, confirmed vanilla launch and a
closed game, run `rtk proxy python scripts/release_v26.py install --vanilla-confirmed`.

For an authorized release, compare the archive SHA-256 with the final manifest
and every ZIP member with the verified triplet. Verification regenerates the ZIP,
so record the digest after the last run. Tag the reviewed public commit. Attach
only the verified ZIP and checksum to the release, with exact build, install,
rollback and outstanding in-game checks. Verify public visibility, tag commit and
download digest. Keep private history, generated files and personal paths out of Git.

## Historical 0.4.1 / v24 release

`scripts/release_v24.py` orchestrates this baseline only. Its `prepare` command
backs up/disables the old exact triplet and freezes five originals. Obtain vanilla
launch confirmation before installing. `inventory` needs complete current and prior
extractions, current original PAK contents, reviewed version overrides and v19 fonts.
It refuses unknown collision policies; inspect missing/ambiguous migration rows.

```powershell
$env:PYTHONIOENCODING = 'utf-8'
rtk proxy python scripts/release_v24.py inventory
rtk proxy python scripts/release_v24.py stage
rtk proxy python scripts/release_v24.py build --retoc $retocPath --repak $repakPath
rtk proxy python scripts/release_v24.py verify
rtk proxy python -m pytest -q
# Only after user-confirmed vanilla 0.4.1 launch and with the game closed:
rtk proxy python scripts/release_v24.py install --vanilla-confirmed
```

Resolve the two tool variables to existing executable paths first. Staging/building
refuse to overwrite existing directories/artifacts; verification can be rerun.
v24 has 556 assets / 9,508 exports, 2,458 table values, 3,575 raw edits, 3,013 locres
identities per target, 1,093 resolved references and unchanged nine fonts. All raw
targets are reread from the packed exports at independently relocated offsets.
The verifier also checks every unedited current leaderboard service occurrence.
The ZIP is `artifacts/StarBornZH-0.4.1-Translation-v24-Package.zip`.
Installation needs explicit vanilla confirmation; static success is not a runtime result.

## Preparation and patching (v23 reference)

1. Read the dated baseline report and Git status. Inventory original containers,
   staged artifacts and live `_P` hashes. After an update, disable the old overlay,
   obtain a vanilla launch result, hash the new originals and make fresh work dirs.
2. Extract with `retoc to-legacy --version UE5_7 --no-shaders SOURCE_PAK_DIRECTORY OUTPUT`.
   SOURCE includes the full original main containers and global ScriptObjects pair.
   Hardlinked sources must remain read-only.
3. Inventory current StringTable asset/key/source and localized FText
   namespace/key/source identities. Reuse only exact old identities; changed/new
   entries require a reviewed current override.
4. For raw text, relocate reviewed rows with `inventory_mapping_sources.py`, the
   previous extraction and occurrence ordinals. Resolve every ambiguity explicitly,
   then apply current offsets through `raw_fstring.py`. Keep per-export metadata
   accounting; don't confuse ordinary FString edits with bytecode rewrites.
5. Preserve all nine baseline fonts, leaderboard IDs, placeholders and identities.
   v23 records 1,933 raw edits in 240 assets and 2,133 locres identities per target.

## Verification and packaging

```powershell
$env:PYTHONIOENCODING = 'utf-8'
rtk proxy python -m pytest -q
rtk proxy python scripts/verify_legacy_candidate.py work/v23-candidate --expected-assets 252
rtk proxy python scripts/verify_translation_v23.py
# Build only to a fresh output prefix. Resolve the tool variable beforehand.
rtk proxy python scripts/build_overlay.py work/v23-candidate artifacts/StarBornZH-0.3.3-Translation-v23.utoc --retoc $retocPath
```

- Require retoc `verified`; inspect package paths and counts. v23: 252 assets,
  3,861 exports. Static verification is not runtime verification.
- New font/locres PAKs use repak `pack --version V11 --mount-point ../../../
  --path-hash-seed 4226971166 INPUT OUTPUT.pak`. Unpack and compare every file.
  v23 PAK contains nine fonts plus two locres and two locmeta (13 files).
- The PAK next to retoc's generated UTOC is an empty shell, not the release PAK.
- Stage the three exact filenames `Untitled_Space_Game-Windows_P.pak/.ucas/.utoc`.
  Roundtrip their IoStore with a separate directory also containing `global` pair.
  Compare every UEXP byte, then audit actual packed StringTable references.
- v23 verification is `scripts/verify_translation_v23.py`. It checks the exact 0.3.3
  source hashes, UEXP roundtrip, all mapped StringTables/locres, font bytes, glyphs,
  zero unresolved references and preservation of leaderboard backend IDs.

## Authorized installation and rollback

Only install when the current request authorizes it. Never stop a running game.
Versioned installers are deliberately baseline-specific: v23 requires the exact five
0.3.3 original hashes and verified package manifest. Do not weaken a failed check.

1. Check game process and resolved Paks path. Check staged files against verification
   manifest and the five original containers against the version baseline.
2. If an overlay triplet is installed, create a dated backup under `work/backups/`,
   copy every present member and verify hashes. Snapshot original container hashes.
3. Recheck game closed, replace only the exact triplet, compare installed hashes.
   If any copy fails, restore all three from backup and verify restoration hashes.
4. Recheck original containers unchanged. Save local installation manifest with
   old/new hashes and backup path. Never set runtime_verified from this operation.
5. ZIP only the three correct release names. Keep ZIP/containers ignored, not in Git.

Rollback also requires closed game and exact validated backup paths. Preserve newer
overlay files before restoring the complete prior triplet. Do not delete originals,
saved games, or backups. Report what version was restored and verify its hashes.

## Hand-off and commit

State built / statically verified / installed / runtime-confirmed separately.
Ask for the affected screen after restart; regression screens include main menu,
leaderboard, mission HUD, optional cargo markers, equipment notification, skip modal,
upgrade header, component list and ship/loadout screen.

Commit only reviewed source/mappings/tests/docs/project skill when requested. Check
`git diff --check`, staged diff, file sizes, secrets and `git check-ignore` probes.
`.agents/skills` must remain tracked; `work`, binaries, fonts and release products
must not. Do not push without a request. Update AGENTS succinctly and keep detailed
lessons here or in dated reports, not duplicated across several top-level guides.
