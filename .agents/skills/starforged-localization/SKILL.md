---
name: starforged-localization
description: Maintain Starforged Legacy community language packs for UE5.7 (through 0.5.1@3555). Use for translation, version migration, stale overlays, untranslated UI, enum fallbacks, fonts, leaderboards, cooked FString/FText/locres edits, packaging and authorized installation.
---

# StarforgedLegacy-Localization

## Start with evidence

1. Read the repository [AGENTS.md](../../../AGENTS.md) and current dated release
   report. Resolve this skill's repository root; shell CWD may be the game directory.
2. Inspect Git status and live/staged version manifests before changing anything.
   A screenshot establishes that screen's behavior, not which build is installed.
3. Record the exact screen, source text, build and symptom. Route below; distinguish
   visible text from StringTable/service identifiers before suggesting a translation.
4. Work only on copied assets in `work/`. Never edit source-pak hardlinks or original
   Steam files. Installation needs task authorization, a closed game and backup.
5. After a game update, disable the prior `_P` triplet and ask for a vanilla launch
   result before adapting. A vanilla success plus an old-overlay crash is evidence of
   cooked-asset incompatibility, not proof that one particular translation is wrong.

## Route the task

Start with the [public maintenance workflow](../../../docs/maintain.md).
Simplified Chinese uses `translations/current/*.jsonl`. For another language
follow the [English guide](../../../docs/maintain.en.md) and use `init --locale TAG`
once. Edit `translations/locales/TAG/`, including both compatibility labels.
Run `scripts/maintain.py check --all`. Build one locale per overlay. Verify glyphs
with the original Western faces for new languages. Keep runtime paths unchanged.
Use `build` with the exact local game or `diff` to inventory a new build.
The historical migration scripts need old local data. Read the
[migration](../../../docs/2026-12-20_localization-Starforged-Legacy-0.5.0-report.md)
and [UI follow-up](../../../docs/2026-12-20_localization-v26-native-ui.md) for evidence.

- Version update, startup crash, missing/English text, placeholder, font failure or
  leaderboard regression:
  read [troubleshooting](references/troubleshooting.md) in full.
- Candidate changes, packaging, install or release verification:
  read [build and release](references/build-release.md) in full.
- Use repository scripts rather than duplicating binary writers in this skill.
  Version-specific scripts require their exact baseline; do not run v16–v21 as a
  universal sequence. Old offsets and source identities are not portable.

## Non-negotiable checks

- StringTable: translate **value**, preserve key/TableId. `UPGRADE` is a lookup key;
  its display value is `舰船升级`. The old translated key caused the missing header.
- Localized FText: preserve namespace/key and original source used by source CRC.
  Use `apply_locres_mappings.source_hash`, never CityHash for that field.
  Inventory both GUID and semantic keys; resolve source-CRC collisions only with
  reviewed exact occurrences. See the troubleshooting reference's 0.4.1 cases.
- Raw display FString: exact source+offset, negative-length UTF-16 for Chinese,
  per-export size/offset repair and readback. Do not blindly translate every FString.
- Across versions, relocate raw mappings by asset/source plus the previous occurrence
  ordinal. Use explicit `allCurrentOccurrences` only after proving every current
  occurrence is display text. A source match alone is unsafe.
- Simplified Chinese fonts: whole original cooked DroidSansFallback at all nine proven paths, unchanged.
  Inspect coverage read-only. Do not resurrect v17/v18 font regeneration experiments.
- Leaderboards: service IDs remain English; only visible labels are translatable.
- Packaging: never ship retoc's empty PAK in place of the font+localization PAK.

## Version migration order

1. Hash the current five original containers and make a read-only source copy.
2. Compare the new extraction with the checked-in identities and recorded occurrence
   counts. Compare old asset bytes when available, especially for ambiguous matches.
3. Inventory tables by package path, including tables outside StringTables. Compare
   callers against original keys. Check GUIDs, named and empty namespaces, invariant
   properties and native FText separately. Re-discover properties on the new build.
4. Reuse only exact identities, then explicitly translate changed/new entries.
5. Relocate reviewed FString occurrences with `inventory_mapping_sources.py` and
   `--previous-root`; review missing and ambiguous rows instead of forcing them.
6. Build only current asset pairs, current ScriptObjects and the verified PAK inputs.
7. Roundtrip, audit references, preserve leaderboard backend IDs, run tests, and use
   the version-specific verifier and installer.

## Follow up a screenshot

1. Match the installed triplet to the verified build. Record the screen, literal
   English fragments, dynamic values, key prompts and state (locked, full, plural).
2. For mixed text such as `Projectile伤害`, trace the inserted category separately
   from the translated format. For `ShipSystem`, check the caller's table argument
   even when every `SkillType.*` value exists. Preserve enum and service names.
3. Check sibling branches on the same screen and shared native calls. Validate each
   namespace/key/source against that build. See the 0.5.0 troubleshooting checklist.
4. Add a targeted packed assertion and a regression case. Recheck the reported
   state in game after restart. Zero unresolved static references covers only the
   recognized static lookups.

## Hand off honestly

Provide affected text/screens, precise change, test and roundtrip results, package
location, installed hashes/rollback location when applicable, and remaining runtime
checks. Keep `runtime_verified: false` until the affected game screen is observed
or the user confirms it. Save durable lessons in this skill/reference/report;
keep extracted assets, raw dumps, generated reports and binaries Git-ignored.
