# Diagnose by symptom, then text provenance

All script paths below are repository-relative. These lessons concern 0.3.2–0.5.0 /
UE5.7; re-extract and revalidate formats for every new game build.

## Startup crash after a game update

Treat an old cooked overlay as incompatible until disproved. Disable only the exact
`Untitled_Space_Game-Windows_P.pak/.ucas/.utoc` triplet while the game is closed,
retain it under `work/backups/`, and have the user test vanilla. Do not patch the new
main containers or guess that a GPU stack frame proves a translation problem.

For 0.3.3, v22 from 0.3.2 failed with an object-serialization error in
`WBP_Augment_Display_Horizontal` (`Bad export index`). Vanilla 0.3.3 then launched
successfully. The correct fix was a full current extraction and identity migration;
restoring the v22 cooked assets would restore the crash.

## `<MISSING STRING TABLE ENTRY>`

This is a failed lookup, not missing font glyphs. Read the cooked FText history and
resolve its TableId FName from that asset's name map; do not assume name index 1
across assets. Compare the key against the original widget and target StringTable.

- Run `scripts/audit_stringtable_refs.py CANDIDATE --table-root ORIGINAL_TABLE_ROOT
  --report work/reference-audit.json`. It returns nonzero for any unresolved key.
- The scanner recognizes history 11 and unnumbered `/Game/...` FNames for paths
  accepted by `stringtable.table_path`. Dynamic/native references still
  require separate investigation. A clean scan does not prove full runtime coverage.
- Use `stringtable.py` for values; restore a corrupted key through a separately
  reviewed exact mapping. Never add a Chinese alias merely to hide key corruption.
- Remove the offending source mapping and add a regression test.

Confirmed cases: WBP_RunStats currency keys `Artifacts`, `Materials`, `Credits`,
`Science`; v21 WBP_UI_Upgrade_Select `UPGRADE` incorrectly became `升级`, while
ST_UI already mapped the English key to `舰船升级`.

Historical v21: 894 recognized references, 893 resolve. The remaining
`DT_BuffUIData` → `ST_EffectInfo` / `MapModifier.EngineFailure.Description` is also
missing in original 0.3.2. `release_v21.py` verifies that exact original condition.
The complete 0.3.3 original and v23 candidate each audit with zero unresolved keys;
do not copy the old exception into new-version checks.

## Squares, question-mark diamonds or invisible Chinese

Check which font face and path the affected widget actually uses. v19 uses five
Rajdhani and four forgotten_futurist paths; inspect their exact names from the
verified PAK manifest. Preserve whole original cooked DroidSansFallback payloads,
including the four-byte wrapper, at all nine paths. Hash all nine against baseline.

Do not strip/rebuild the cooked wrapper or save a FontTools-normalized font.
v17 regenerated fonts caused invisible text/OOM; v18's U+25CA theory was wrong.
`merge_font_glyphs.py` and `patch_font_glyph_in_place.py` are historical experiments,
not release steps. FontTools cmap coverage inspection is read-only; account for
layout controls such as legacy U+200B padding separately from visible glyphs.

## 0.5.0 migration and missing text

1. Compare the complete current package list with the prior build. Inspect new
   `ST_*` assets and caller paths outside the usual directory. Parse the exports
   before widening `table_path` for both inventory and audit. The Codex enemy table
   lives under `DataTables/Codex/ST_Codex_Enemies` and contributes 93 records.
   An internal table name alone can identify the wrong package.
2. Check missing keys in the untouched caller and table first. Original
   `BP_Global_Data` still queries `DroneBay.Category` and `DroneBay.Fighter.Category`.
   v25 verified their meaning against 0.4.1 and appended them to the staged ST_UI.
   Verify the count (217 → 219), unchanged suffix, paired export sizes and packed
   lookups. Reject duplicate keys. Remove this exception if the vendor restores them.
3. Re-inventory property identities. Relocate only the remaining raw labels by
   ordinal. In `release_v25.extra_properties`, distinguish a serialized empty namespace
   plus a semantic key from invariant text without a key. Restrict invariant edits to
   reviewed sources in `0.5.0-invariant.json` and require every source to be found.
   Check ambiguous keys against exact occurrences in `0.5.0-collisions.json`.
4. Keep a reviewed list of leftovers by reason (technical identifier, format,
   placeholder, debug text, or visible omission). Revisit it with screenshot evidence.

## English equipment, loadouts, buttons or dynamic notifications

0.5.0 v26: read the [native UI report](../../../../docs/2026-12-20_localization-v26-native-ui.md).
Trace alternate branches sharing a localization call (e.g. Hull/Progress or Projectile/Weapon).
If a skill category displays an enum, inspect the tooltip's table argument before
changing SkillType values. Check the original import list against the packed widget.
Never apply the v26 offsets or native identities to another build without review.

| Symptom | Evidence to check | Regression check |
| --- | --- | --- |
| Skill category shows an enum | Compare the tooltip argument to the skill tree data. The tooltip passed None to GetSkillCategoryDisplayName. | Bind ST_Skills only on the staged copy after checking the call signature. Compare packed names, 102 imports and all UEXP bytes except the argument. Check all four SkillType values. |
| Translated sentence has an English word | Locate both the format and inserted value, e.g. SharedEnhancement / Projectile. | Check sibling weapon categories, singular/plural, shortcut tokens, braces, rich-text tags and line breaks. |
| English star map or objective label | Check the active native identity and alternate paths for the same widget. | Verify SpireMapHexSummary / StandardSubtitle separately from the leaderboard service value Standard. Test Hull and Progress. |
| Missing F9 prompt or travel hint | Check PlayerReport and both TravelFeedback input paths. | Check the shortcut format and both in-flight and direct prompts. |

Use `release_v26.native_inventory` only with the exact reviewed executable hash.
The linear scan can miss alternative arguments on branches with a common tail.
Review each variant before recording it in `0.5.0-native/branches.json`. Literal
presence only checks consistency. Validate the original CRC and target in both
packed locres files. Use `verify_ui` for the widget comparison and sample identities.
Keep the EXE read-only.

Trace each source independently: StringTable values; DataTable/DataAsset GUID FText;
widget localized properties; Blueprint `EX_TextConst`; native namespace/key/source.
`audit_v20_sources.py` and `prepare_v20_mappings.py` show the v20 evidence pipeline.
Their version-specific offsets/paths must be revalidated, not reused for another EXE.

Preserve the **original** source for locres hash checks even when a legacy property
has already been translated. UE source CRC is `FCrc::StrCrc32<TCHAR>` (each UTF-16
code unit zero-extended to four bytes for CRC), not pylocres CityHash. Existing hash
tests include original known values, empty input and surrogate pairs; v20 checked
55,304 original English Engine entries independently.

Game and Engine locres carry the same identity set in two targets (2,133 entries each
in v23); that is not 4,266 unique translations. Validate both final packed resources,
preserving format tokens and rich-text tags. A translation appearing in JSON does
not prove runtime identity/hash matching.

### Semantic keys and conflicting source CRCs in 0.4.1

GUID-only inventories miss `DroneStatPresentation`, `ShipDroneBayStatPresentation`,
`DroneStats`, `ShipNotificationSystem` and other named identities. v24 adds a bounded
history-0 scanner requiring flags/history plus complete namespace, key and source
FStrings. It accepts UTF-16 source values, leaves GUIDs to the existing scanner and
excludes StringTable history. Named scanning excludes the generic `/Assets/` subtree:
Niagara payloads there produced false namespace-like matches. This is a scoped
scanner, not a general FText parser or proof of complete runtime coverage.

One namespace/key holds one source CRC. Two original Phase Beam DataAssets reuse
`37D0F66F4E5FC9E315F6CA90E1669C14` with different descriptions. The current shop
property `ShopWidget:RepairMaxFullButtonText` is `FULL` at offset 6734; the older
native mapping is `FULL REPAIR`. Presence of namespace, key and old source literals
somewhere in the EXE does not establish an unchanged native callsite. v24 omits these shared
keys from its locres additions and translates each exact current property fallback.
It does not patch native code or claim the excluded native `FULL REPAIR` is translated.
Any changed sources, locations or non-property occurrence require fresh review;
unknown collision keys fail closed. The resolved evidence stays in the migration report.

Removed assets/sources are migration evidence, not permission to insert old cooked
files. 0.4.1 removes four mapped assets and replaces 24 old source occurrences;
verify absence and current replacement coverage independently. The reviewed
`Cooldown` label has one current occurrence, not the old two; do not guess its ordinal.

## Leaderboard empty after localization

Compare WBP_Top_Leaderboard against the original. Preserve network/query identifiers
`Standard`, `Endless`, `CombatCircuit`. The same source may occur as both a visible
label and a backend ID. v23 relocates the seven reviewed display occurrences by their
old-source ordinal and explicitly verifies the separate backend `Standard`/`Endless`
values remain English. Do not change requests, account settings or service behavior
to repair local display text.

## Release evidence

Compare original, candidate, packed roundtrip and installed hashes. Record exact
text, asset, table/key/namespace and source hashes as appropriate. Keep account IDs,
crash dumps, EXE/PDBs, extracted game content and raw personal screenshots outside Git.
Curated evidence belongs in dated `docs/` reports, with unsupported conclusions
explicitly marked as hypotheses or superseded.
