# StarforgedLegacy-Localization Agent Guide

## Project Overview

Community localization of Starforged Legacy 0.5.1@3555, UE 5.7.
The packaged project is `Untitled_Space_Game`.

## Scope

This guide applies repository-wide;
child guides specialize their directories, and current user instructions take priority.
Work from the repository, not the Steam installation. External commands use `rtk`
(`rtk proxy` for raw output); PowerShell cmdlets are not external executables.

For localization, fonts, missing text, packaging or installation, first read
[starforged-localization](.agents/skills/starforged-localization/SKILL.md). It routes to
the troubleshooting and release checklists; do not treat historical scripts as
an ordered recipe to run indiscriminately.

## Quick Commands

Run in the repository root. Start with [maintainer setup](docs/maintain.md)
and the [release checklist](docs/release.md). CI runs the first two checks
without game inputs. The two local commands require a Steam installation.

```powershell
$env:PYTHONIOENCODING = 'utf-8'
rtk proxy python scripts/maintain.py check --all
rtk proxy python -m pytest -q
rtk proxy python scripts/maintain.py diff --game $game
rtk proxy python scripts/maintain.py build --game $game
rtk proxy git diff --check
```

The raw reference audit deliberately returns nonzero for **any** unresolved
reference. The 0.5.1 v27 roundtrip resolves 2,208 static references. Dynamic calls
need separate checks. The release verifier regenerates the ZIP. Compare published
packages read-only against the matching manifest before rebuilding.

## Key Paths

- `.agents/skills/starforged-localization/`: repository-local skill and references.
- `scripts/`: cooked format parsers, exact mapping, audits, staging and packaging.
- `tests/`: synthetic format and mapping regression cases; run them with `pytest`.
- `translations/`: reviewed StringTable values, raw display mappings, locres identities
  and terminology. Keep the original English source alongside each target.
- `docs/`: durable evidence and dated reports; historical failures are not recipes.
- `work/`: ignored original extractions, staging, verification manifests and backups.
- `artifacts/`: ignored generated containers and distributable ZIPs.

## Architecture and Translation Conventions

- Extract IoStore using the full source directory, including the global UTOC/UCAS
  ScriptObjects metadata, with `--version UE5_7` on conversion commands.
- Distinguish StringTable **values**, FText StringTable **lookup keys**, localized
  namespace/key/source records, Blueprint bytecode and native text before editing.
- Preserve StringTable keys, TableId, namespace/key, FNames, asset paths, service IDs,
  format placeholders and rich-text structure. English identifiers are not omissions.
- `scripts/stringtable.py` patches values structurally. `scripts/raw_fstring.py` requires an exact
  source and offset; it must not be used to translate lookup keys. Explicit key
  restoration is an evidence-backed exception, not a translation workflow.
- UAsset/UEXP files form a pair. Length changes require per-export serial size and
  subsequent offset accounting through `scripts/asset_size.py`. Blueprint instruction
  memory/serialized sizes and jumps need separate accounting; use existing helpers.
- Non-ASCII FString uses negative-length UTF-16. Do not store UTF-8 Chinese with
  a positive narrow-string length.
- The source_hash helper in `scripts/apply_locres_mappings.py` implements Unreal
  `FCrc::StrCrc32` for TCHAR.
  Do not substitute `pylocres.entry_hash` (CityHash) for source CRC. Namespace/key
  hashing is a different concern. v20 validated 55,304 original English CRCs.
- For conflicting terms, use reviewed `translations/term-overrides.json`,
  `translations/overrides.json`, `translations/style-overrides.json` and
  `translations/raw-overrides.json`; preserve canonical mappings.

## Current Baseline and Known Regressions

- Current release is **0.5.1@3555 v27**. Simplified Chinese uses `translations/current/*.jsonl`.
  For other languages use [the locale guide](docs/maintain.en.md), `--locale` and
  `translations/locales/<tag>/`. Only zh-CN uses the nine DroidSansFallback copies.
  Other locales keep the nine original Western faces with full glyph checks.
  Preserve the Steam folder, Unreal identifiers and published v26 ZIP filename.
  The public build uses the current game, catalog and verified font from its PAK.
  The historical v25/v26 migration scripts require old local inputs. Do not use
  those commands for a fresh clone or regenerate over the curated catalog.
- For 0.5.1 the upstream tooltip supplies ST_Skills at index zero. Check the
  original argument and preserve it. Do not reapply the v26 patch. Menu and
  shop labels now use ST_UI. Recheck occurrence identity after changes in path
  casing (e.g. BattleShip to Battleship), even on a case-insensitive filesystem.
- [v25 migration](docs/2026-12-20_localization-Starforged-Legacy-0.5.0-report.md)
  found 17 tables with 4,161 original entries. Inventory and audit must agree on
  package paths including DataTables/Codex/ST_Codex_Enemies. Recheck the original
  caller and absent ST_UI keys before adding either DroneBay compatibility entry.
  Review empty namespaces, invariant labels and shared keys separately.
- [v26 UI follow-up](docs/2026-12-20_localization-v26-native-ui.md) added 802
  identities across 94 namespaces. For mixed text, trace the format and argument
  independently. Check sibling native branches against the exact read-only build.
  Verify original CRCs and targets in both locres files (4,760 identities each).
  When an enum appears, check the widget's table argument. For the skill tooltip
  compare packed imports, the one changed argument and all four SkillType values.
  Never port EXE addresses, widget offsets or exclusions blindly.

- A game update invalidates cooked overlay assets even when the engine version is
  unchanged. The 0.3.2 v22 overlay crashes 0.3.3 while deserializing
  `WBP_Augment_Display_Horizontal`; disable the old `_P` triplet, confirm vanilla,
  freeze the new five-container baseline, then re-extract. Never adapt by layering
  current translations over old cooked assets.
- Migrate mappings by exact current identities. StringTable uses asset/key/source;
  localized FText uses namespace/key/source; raw FString uses asset/source and its
  occurrence ordinal from the previous source. New or changed text requires a
  reviewed current-version override.
- Current-version FText includes semantic keys as well as GUIDs. Use the bounded
  history-0 scanner, review its scope/false positives, and preserve every identity.
  One locres key cannot represent two source CRCs; v24's two reviewed exceptions
  omit the shared key and translate exact property fallbacks. Do not generalize
  these exceptions or assume EXE literal presence proves an unchanged native callsite.
- v19 solved the user-confirmed square/missing-glyph issue: copy the **whole original
  cooked DroidSansFallback payload unchanged** to nine actual font paths (five
  Rajdhani, four forgotten_futurist). v24 preserves those files byte-for-byte.
- Do not reuse v17/v18 FontTools rewrite, glyph merging or in-place glyph experiments.
  They produced invisible text/OOM or followed an incorrect U+25CA diagnosis.
  FontTools may inspect glyph coverage read-only, not rebuild the runtime font.
- Preserve leaderboard service IDs `Standard`, `Endless`, `CombatCircuit`.
  v23 relocates exactly seven display strings by source-occurrence ordinal while
  proving the separate `Standard` and `Endless` backend values remain English.
- v20 added equipment/loadout/notification coverage and corrected source CRCs.
  User screenshots confirm Chinese component names, not exhaustive runtime coverage.
- v21 restores `WBP_UI_Upgrade_Select` key `UPGRADE`; its ST_UI value is `舰船升级`.
  Changing the key to `升级` caused the MISSING STRING TABLE ENTRY placeholder. Both old raw UI
  mappings have been cleaned, with a regression test preventing reintroduction.
- Treat counts and offsets as evidence for one build only. Re-establish them on update.

## Definition of Done

1. Preserve original inputs, inspect the current Git diff, identify exact text provenance.
2. On a game update, remove the incompatible overlay, get a user-confirmed vanilla
   launch, freeze/hash the new originals, and patch a fresh candidate under `work/`.
   Refuse stale source/offset mismatches.
3. Run tests, export-layout verification, reference audits and placeholder checks.
4. Build with `scripts/build_overlay.py INPUT OUTPUT.utoc --retoc VERIFIED_EXE_PATH`.
   Require `retoc verify`; extract the final container back and compare every export.
5. The PAK emitted by `retoc to-zen` is an **empty shell**. Ship the verified font+
   locres PAK with the UTOC/UCAS, under the exact three `Untitled_Space_Game-Windows_P`
   filenames. Preserve the three-parent relative mount point and verify packed PAK contents.
6. Install only when authorized and the game is closed. Verify current baseline,
   backup the complete triplet, verify backup hashes, then replace only that triplet.
   Compare installed/staged hashes and verify original game containers unchanged.
   Install only the verified ZIP for the current build after a confirmed vanilla
   launch. The historical v26 installer is specific to 0.5.0.
7. Report separately: built, statically verified, installed, runtime-confirmed.
   Never infer runtime success from a successful build or a file copy.
8. Request a user-led regression pass of main menu/leaderboard, mission HUD, reward
   modal, upgrade **header**, components, loadouts and exit confirmation. For 0.5.1
   include locked/max skills, map threat and warp, F9 and travel hints, escort hull,
   enhancement categories, drone bay rules and weapon counts.
9. Before a requested commit, check ignored products, secrets, staged diff and tests.
   Commit source/mappings/docs/tests, never extracted game/font/binary artifacts.
   Do not push unless requested. Publish only the reviewed main branch and requested
   tag. Never mirror private local history. Release ZIPs belong in GitHub Releases.

## Boundaries

- Always keep original Steam containers, EXE/DLL, source fonts and saved games intact.
  Source-pak hardlinks are read-only; writing one mutates the original installation.
- Ask before expanding to another engine/game version, a different font strategy,
  network/service behavior changes, or installation not covered by the user's request.
- Never terminate a game to install, patch main non-`_P` containers, remove rollback
  backups, bypass services/DRM/anti-cheat, or commit account IDs/crash dumps/secrets.
- Diagnostic/experimental scripts are not release steps merely because they exist.

## References

- [README](README.md): installation and maintenance entry points.
- [Scope](docs/scope.md): authorized local modifications.
- [v19/v20 report](docs/2026-09-06_translation-v20.md): fonts, source CRC and coverage.
- [v21 report](docs/2026-09-06_upgrade-title-v21.md): missing title, reference audit and release.
- [v23 report](docs/2026-09-11_localization-Starforged-Legacy-0.3.3-report.md):
  0.3.3 migration, verification and installation evidence.
- [v24 report](docs/2026-10-06_localization-Starforged-Legacy-0.4.1-report.md):
  prior baseline, named FText coverage, collision policy and release state.
- [Timeline](docs/timeline.md): dated evidence, including superseded conclusions.
