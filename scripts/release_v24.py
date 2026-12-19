"""Rebuild StarBornZH v24 exclusively from the frozen 0.4.1 originals."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import zipfile
from collections import defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'work/starforged-0.4.1'
GAME = Path('E:/SteamLibrary/steamapps/common/Project Starborn')
PAKS = GAME / 'Untitled_Space_Game/Content/Paks'
NAMES = ['global.utoc', 'global.ucas', 'Untitled_Space_Game-Windows.utoc',
         'Untitled_Space_Game-Windows.ucas', 'Untitled_Space_Game-Windows.pak']
OVERLAY = ['Untitled_Space_Game-Windows_P' + ext for ext in ('.pak', '.ucas', '.utoc')]


class Release:
    """Version-bound output paths for the shared staging and verification steps."""

    def __init__(self, version, tag, *, root=ROOT, paks=PAKS):
        self.root = root
        self.paks = paks
        self.fonts = root / "work/v19-pak-input"
        self.version = version
        self.tag = tag
        self.additions = {}
        self.postprocess_raw = None
        self.allow_fallback = False
        self.base = root / f'work/starforged-{version}'
        self.stage = root / f'work/{tag}-candidate'
        self.raw_stage = root / f'work/{tag}-raw'
        self.roundtrip = root / f'work/{tag}-roundtrip'
        self.pak_input = root / f'work/{tag}-pak-input'
        self.pak_roundtrip = root / f'work/{tag}-pak-roundtrip'
        self.package = root / f'work/package-{tag}'
        self.artifact = root / f'artifacts/StarBornZH-{version}-Translation-{tag}'
        self.font_pak = root / f'artifacts/Untitled_Space_Game-Windows_P_FontMount-{tag}.pak'
        self.final = root / f'work/{tag}-final-verification.json'


V24 = Release('0.4.1', 'v24')


def sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest().upper()


def load(path: Path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def save(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def closed() -> None:
    result = subprocess.run(['rtk', 'proxy', 'tasklist', '/fo', 'csv', '/nh'],
                            capture_output=True, text=True, check=True)
    if 'untitled_space_game' in result.stdout.lower():
        raise ValueError('Close the game before changing the overlay.')


def prepare() -> None:
    closed()
    manifest = BASE / 'baseline.json'
    if manifest.exists():
        verify_baseline()
        print('Frozen 0.4.1 baseline verified; not overwriting it.')
        return
    BASE.mkdir(parents=True, exist_ok=True)
    original = {name: sha(PAKS / name) for name in NAMES}
    present = [name for name in OVERLAY if (PAKS / name).is_file()]
    backup = ROOT / 'work/backups' / ('disabled-v23-for-0.4.1-' + datetime.now().strftime('%Y%m%d-%H%M%S'))
    old = {name: sha(PAKS / name) for name in present}
    if present:
        backup.mkdir(parents=True, exist_ok=False)
        for name in present:
            shutil.copy2(PAKS / name, backup / name)
            assert sha(backup / name) == old[name], f'Backup hash mismatch: {name}'
        closed()
        for name in present:
            assert (PAKS / name).resolve().parent == PAKS.resolve()
            assert sha(PAKS / name) == old[name]
            (PAKS / name).unlink()
    source = BASE / 'source-paks'
    source.mkdir(exist_ok=False)
    for name in NAMES:
        shutil.copy2(PAKS / name, source / name)
        assert sha(source / name) == original[name]
        assert sha(PAKS / name) == original[name]
    save(manifest, dict(gameVersion='0.4.1', translationVersion='v24',
                        originals=original, previousOverlay=old,
                        backup=str(backup) if present else None, runtimeVerified=False))
    print(json.dumps(load(manifest), indent=2))


def verify_baseline(release=V24) -> None:
    expected = load(release.base / 'baseline.json')['originals']
    if set(expected) != set(NAMES):
        raise ValueError('Incomplete original container manifest')
    for name, digest in expected.items():
        if sha(release.base / 'source-paks' / name) != digest or sha(release.paks / name) != digest:
            raise ValueError(f'{release.version} original baseline changed: {name}')


def resolve_property_collision(ftext, locres, report, displays):
    """A single locres key cannot hold two different source CRCs.

    Both 0.4.1 Phase Beam variants are GUID-backed properties. Translate their
    source fallback values separately and omit their shared key from locres.
    Any other collision needs fresh review and must fail closed.
    """
    resolved = []
    for dropped in report['droppedIdentityCollisions']:
        identity = (dropped['namespace'], dropped['key'])
        if identity == ('ShopWidget', 'RepairMaxFullButtonText'):
            variants = [row for row in ftext if (row['namespace'], row['key']) == identity]
            expected_asset = 'Untitled_Space_Game/Content/SpaceGame/Blueprints/UI_V2/Shop/WBP_UI_Shop.uexp'
            if (len(variants) != 1 or variants[0]['source'] != 'FULL'
                    or variants[0]['occurrences'] != [dict(asset=expected_asset, offset=6734, kind='property')]
                    or dropped['source'] != 'FULL REPAIR'
                    or not dropped.get('origin', '').startswith('0x')
                    or displays.get('FULL') != '已满'):
                raise ValueError('Shop repair collision evidence changed.')
            locres = [row for row in locres if (row['namespace'], row['key']) != identity]
            resolved.append(dict(namespace=identity[0], key=identity[1],
                                 policy='omit shared locres key; translate exact current property fallback; no native callsite assumption',
                                 variants=variants, excludedNative=dropped))
            continue
        if identity != ('', '37D0F66F4E5FC9E315F6CA90E1669C14'):
            raise ValueError(f'Unreviewed locres identity collision: {identity}')
        variants = [row for row in ftext if (row['namespace'], row['key']) == identity]
        if {row['source'] for row in variants} != {
            'Charges a beam that cuts through enemies.', 'Charges a piercing beam.'
        }:
            raise ValueError('Phase Beam collision sources changed.')
        if any(o['kind'] != 'property' for row in variants for o in row['occurrences']):
            raise ValueError('Phase Beam collision is no longer property-only.')
        expected_occurrences = {
            'Charges a beam that cuts through enemies.': [dict(
                asset='Untitled_Space_Game/Content/SpaceGame/DataAssets/Weapons/DA_Weapon_Drone_PhaseBeam.uexp',
                offset=354, kind='property')],
            'Charges a piercing beam.': [dict(
                asset='Untitled_Space_Game/Content/SpaceGame/DataAssets/Weapons/DA_Weapon_PhaseBeam.uexp',
                offset=286, kind='property')],
        }
        if len(variants) != 2 or any(row['occurrences'] != expected_occurrences[row['source']] for row in variants):
            raise ValueError('Phase Beam collision locations changed.')
        for row in variants:
            if row['source'] not in displays:
                raise ValueError('Missing exact collision translation.')
        locres = [row for row in locres if (row['namespace'], row['key']) != identity]
        resolved.append(dict(namespace=identity[0], key=identity[1],
                             policy='omit shared locres key; translate each exact property fallback',
                             variants=variants))
    report.update(droppedIdentityCollisions=[], resolvedIdentityCollisions=resolved, mappedEntries=len(locres))
    return locres, report


def inventory() -> None:
    from stringtable import inventory as inventory_tables
    from inventory_ftext_identities import inventory as inventory_ftext
    from inventory_mapping_sources import relocate
    from sync_locres_version import sync
    from sync_version_mappings import _validate_target

    source = BASE / 'legacy-all'
    previous = ROOT / 'work/starforged-0.3.3'
    inventory_tables(source, BASE / 'stringtables.jsonl')
    tables = [json.loads(line) for line in (BASE / 'stringtables.jsonl').read_text(encoding='utf-8').splitlines()]
    old_tables = load(previous / 'stringtable-mapping-v23.json')
    old_by_key = {(row['asset'], row['key']): row for row in old_tables}
    agreed = defaultdict(set)
    for row in old_tables:
        agreed[row['source']].add(row['target'])
    explicit = ROOT / 'translations/stringtable-0.4.1-overrides.json'
    overrides = load(explicit) if explicit.exists() else {}
    mapped, missing = [], []
    for row in tables:
        identity = (row['asset'], row['key'])
        old = old_by_key.get(identity)
        target = overrides.get(row['asset'], {}).get(row['key'])
        if target is None and old and old['source'] == row['source']:
            target = old['target']
        if target is None and len(agreed[row['source']]) == 1:
            target = next(iter(agreed[row['source']]))
        if target is None:
            missing.append(dict(row, previousSource=old['source'] if old else None,
                                previousTarget=old['target'] if old else None))
        else:
            _validate_target(row['source'], target, identity)
            mapped.append({field: row[field] for field in ('asset', 'key', 'source')} | {'target': target})
    save(BASE / 'stringtable-mapping-v24.json', mapped)
    save(BASE / 'stringtable-needs-review.json', missing)
    ftext, stats = inventory_ftext(source)
    save(BASE / 'ftext-identities.json', ftext)
    save(BASE / 'ftext-identities-report.json', stats)
    raw, raw_report = relocate(source, [previous / 'raw-mapping-v23.json'], previous / 'legacy-all')
    save(BASE / 'raw-mapping-v24.json', raw)
    save(BASE / 'raw-mapping-v24-report.json', raw_report)
    displays = load(ROOT / 'translations/display-0.4.1-overrides.json')
    explicit_locres = [
        {field: row[field] for field in ('namespace', 'key', 'source')} | {'target': displays[row['source']]}
        for row in ftext if row['source'] in displays
    ]
    loc_override = BASE / 'locres-overrides-v24.json'
    save(loc_override, explicit_locres)
    locres, loc_report = sync(BASE / 'ftext-identities.json', previous / 'locres-mapping-v23.json',
                            [loc_override] if loc_override.exists() else [],
                            [previous / 'locres-mapping-v23.json', previous / 'raw-mapping-v23.json',
                             BASE / 'stringtable-mapping-v24.json'],
                            GAME / 'Untitled_Space_Game/Binaries/Win64/Untitled_Space_Game-Win64-Shipping.exe')
    locres, loc_report = resolve_property_collision(ftext, locres, loc_report, displays)
    save(BASE / 'locres-mapping-v24.json', locres)
    save(BASE / 'locres-mapping-v24-report.json', loc_report)
    # Recognized FText properties are display values. Do not add raw edits to
    # TextConst bytecode, StringTable keys, FNames or untyped service strings.
    targets = {(row['namespace'], row['key'], row['source']): row['target'] for row in locres}
    for collision in loc_report['resolvedIdentityCollisions']:
        for row in collision['variants']:
            targets[(row['namespace'], row['key'], row['source'])] = displays[row['source']]
    by_offset = {(row['asset'], row['offset']): row for row in raw}
    added = 0
    for record in ftext:
        target = targets.get((record['namespace'], record['key'], record['source']))
        if target is None:
            continue
        for occurrence in record['occurrences']:
            if occurrence['kind'] != 'property':
                continue
            identity = (occurrence['asset'], occurrence['offset'])
            old = by_offset.get(identity)
            if old is not None and old['source'] != record['source']:
                raise ValueError(f'Overlapping raw/property identity: {identity}')
            if old is None:
                added += 1
            by_offset[identity] = dict(asset=identity[0], offset=identity[1],
                                      source=record['source'], target=target)
    # The old DataTable had two display labels; the current build has one.
    # Freeze the reviewed current occurrence, rather than selecting by old ordinal.
    cooldown_asset = 'Untitled_Space_Game/Content/SpaceGame/DataTables/UI/DT_AttributeDisplayRules.uexp'
    resolved = []
    unresolved = []
    for item in raw_report['ambiguousOccurrences']:
        if item['asset'] == cooldown_asset and item['source'] == 'Cooldown' and item['currentOffsets'] == [58015]:
            by_offset[(cooldown_asset, 58015)] = dict(asset=cooldown_asset, offset=58015,
                                                     source='Cooldown', target='冷却')
            resolved.append(item)
        else:
            unresolved.append(item)
    raw = sorted(by_offset.values(), key=lambda row: (row['asset'], row['offset']))
    raw_report.update(mappedOccurrences=len(raw), mappedAssets=len({row['asset'] for row in raw}),
                      addedLocalizedProperties=added, resolvedAmbiguities=resolved,
                      ambiguousOccurrences=unresolved)
    for asset in raw_report['missingAssets']:
        if (source / asset).exists():
            raise ValueError(f'Claimed removed asset still exists: {asset}')
    save(BASE / 'raw-mapping-v24.json', raw)
    save(BASE / 'raw-mapping-v24-report.json', raw_report)
    print(json.dumps(dict(stringtables=len(tables), stringtableMapped=len(mapped),
                          stringtableReview=len(missing), ftext=stats,
                          rawMapped=len(raw), rawMissingAssets=raw_report['missingAssets'],
                          rawMissingSources=len(raw_report['missingSources']),
                          rawAmbiguous=raw_report['ambiguousOccurrences'],
                          locresMapped=len(locres), locresUnknown=len(loc_report['unknown']),
                          nativeMissing=loc_report['nativeMissing'],
                          collisions=loc_report['droppedIdentityCollisions']), ensure_ascii=False, indent=2))


def stage(release=V24) -> None:
    from stringtable import apply_mappings as apply_tables
    from raw_fstring import apply_mappings as apply_raw
    from merge_legacy_inputs import merge
    from verify_legacy_candidate import verify
    from audit_stringtable_refs import audit
    from apply_locres_mappings import apply as apply_locres
    from clone_locmeta_target import clone

    if load(release.base / 'stringtable-needs-review.json'):
        raise ValueError('StringTables still need reviewed translations.')
    raw_report = load(release.base / f'raw-mapping-{release.tag}-report.json')
    if raw_report['ambiguousOccurrences']:
        raise ValueError('Raw occurrence migration remains ambiguous.')
    for path in (release.stage, release.raw_stage, release.pak_input, release.root / f'work/{release.tag}-stringtables'):
        if path.exists():
            raise ValueError(f'Refusing to overwrite staging: {path}')
    verify_baseline(release)
    source = release.base / 'legacy-all'
    apply_tables(source, release.base / f'stringtable-mapping-{release.tag}.json',
                 release.root / f'work/{release.tag}-stringtables', release.additions)
    apply_raw(source, release.base / f'raw-mapping-{release.tag}.json', release.raw_stage)
    if release.postprocess_raw:
        release.postprocess_raw(release.raw_stage)
    merge([release.root / f'work/{release.tag}-stringtables', release.raw_stage], release.stage, release.root / f'work/{release.tag}-merge-report.json')
    verify(release.stage, release.root / f'work/{release.tag}-candidate-verification.json', None)
    references = audit(release.stage, release.stage)
    save(release.root / f'work/{release.tag}-stringtable-refs-candidate.json', references)
    if references['unresolved']:
        raise ValueError(f'Unresolved StringTable references: {references["unresolved"][:3]}')
    # Only the known-good full font payloads are reused from the old release.
    baseline_fonts = release.fonts
    fonts = list(baseline_fonts.rglob('*.ufont'))
    assert len(fonts) == 9
    for path in fonts:
        relative = path.relative_to(baseline_fonts)
        if not (release.base / 'pak-original' / relative).is_file():
            raise ValueError(f'Font path no longer exists in {release.version}: {relative}')
        target = release.pak_input / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
    original_locres = release.base / 'pak-original/Engine/Content/Localization/Engine/en/Engine.locres'
    for relative in ('Engine/Content/Localization/Engine/en/Engine.locres',
                     'Untitled_Space_Game/Content/Localization/Game/en/Game.locres'):
        apply_locres(original_locres, release.base / f'locres-mapping-{release.tag}.json',
                     release.pak_input / relative, allow_fallback=release.allow_fallback)
    engine_meta = Path('Engine/Content/Localization/Engine/Engine.locmeta')
    shutil.copy2(release.base / 'pak-original' / engine_meta, release.pak_input / engine_meta)
    clone(release.base / 'pak-original' / engine_meta,
          release.pak_input / 'Untitled_Space_Game/Content/Localization/Game/Game.locmeta',
          'en/Engine.locres', 'en/Game.locres')


def run(tool: Path, *args: str) -> None:
    subprocess.run(['rtk', 'proxy', str(tool), *map(str, args)], check=True)


def build(retoc: Path, repak: Path, release=V24) -> None:
    for path in (release.roundtrip, release.pak_roundtrip, release.package, release.root / f'work/{release.tag}-roundtrip-source'):
        if path.exists():
            raise ValueError(f'Refusing to overwrite build directory: {path}')
    if Path(str(release.artifact) + '.utoc').exists() or release.font_pak.exists():
        raise ValueError('Refusing to overwrite built artifacts.')
    verify_baseline(release)
    release.artifact.parent.mkdir(exist_ok=True)
    run(retoc, 'to-zen', '--version', 'UE5_7', '--no-parallel', release.stage, Path(str(release.artifact) + '.utoc'))
    run(retoc, 'verify', Path(str(release.artifact) + '.utoc'))
    run(repak, 'pack', '--version', 'V11', '--mount-point', '../../../',
        '--path-hash-seed', '4226971166', release.pak_input, release.font_pak)
    release.package.mkdir()
    for name, source in zip(OVERLAY, [release.font_pak, Path(str(release.artifact) + '.ucas'), Path(str(release.artifact) + '.utoc')]):
        shutil.copy2(source, release.package / name)
    round_source = release.root / f'work/{release.tag}-roundtrip-source'
    round_source.mkdir()
    for name in ('global.utoc', 'global.ucas'):
        shutil.copy2(release.base / 'source-paks' / name, round_source / name)
    for name in OVERLAY:
        shutil.copy2(release.package / name, round_source / name)
    run(retoc, 'to-legacy', '--version', 'UE5_7', '--no-shaders', round_source, release.roundtrip)
    run(repak, 'unpack', release.font_pak, '--output', release.pak_roundtrip)


def verify_release(release=V24) -> None:
    from verify_legacy_candidate import verify
    from audit_stringtable_refs import audit
    from inventory_mapping_sources import _occurrences
    from raw_fstring import read_serialized_value
    from sync_version_mappings import _validate_target
    import verify_translation_v23 as common

    verify_baseline(release)
    candidate = verify(release.stage, release.root / f'work/{release.tag}-candidate-verification.json', None)
    verify(release.roundtrip, release.root / f'work/{release.tag}-roundtrip-verification.json', candidate['uasset_count'])
    staged = {p.relative_to(release.stage).as_posix(): sha(p) for p in release.stage.rglob('*.uexp')}
    actual = {p.relative_to(release.roundtrip).as_posix(): sha(p) for p in release.roundtrip.rglob('*.uexp')}
    if staged != actual or sha(release.stage / 'scriptobjects.bin') != sha(release.roundtrip / 'scriptobjects.bin'):
        raise ValueError('IoStore export/ScriptObjects roundtrip mismatch.')
    normalized = sum(sha(p) != sha(release.roundtrip / p.relative_to(release.stage)) for p in release.stage.rglob('*.uasset'))
    tables = load(release.base / f'stringtable-mapping-{release.tag}.json')
    raws = load(release.base / f'raw-mapping-{release.tag}.json')
    locres = load(release.base / f'locres-mapping-{release.tag}.json')
    inventory_tables = [json.loads(line) for line in (release.base / 'stringtables.jsonl').read_text(encoding='utf-8').splitlines()]
    assert {(r['asset'], r['key'], r['source']) for r in tables} == {(r['asset'], r['key'], r['source']) for r in inventory_tables}
    assert not load(release.base / 'stringtable-needs-review.json')
    for row in [*tables, *raws, *locres]:
        _validate_target(row['source'], row['target'], row.get('asset', row.get('key')))
    raw_report = load(release.base / f'raw-mapping-{release.tag}-report.json')
    loc_report = load(release.base / f'locres-mapping-{release.tag}-report.json')
    if raw_report['ambiguousOccurrences'] or loc_report['nativeMissing'] or loc_report['droppedIdentityCollisions']:
        raise ValueError('Unresolved migration ambiguity or locres identity failure.')
    for asset in raw_report['missingAssets']:
        assert not (release.base / 'legacy-all' / asset).exists()
    for asset in {row['asset'] for row in raws}:
        assert sha(release.raw_stage / asset) == sha(release.roundtrip / asset), asset
        original_asset = (release.base / 'legacy-all' / asset).read_bytes()
        packed_asset = (release.roundtrip / asset).read_bytes()
        asset_edits = [row for row in raws if row['asset'] == asset]
        for row in asset_edits:
            assert read_serialized_value(original_asset, row['offset']).text == row['source']
            packed_offset = common._relocated_offset(original_asset, asset_edits, row['offset'])
            assert read_serialized_value(packed_asset, packed_offset).text == row['target'], (asset, row['offset'])
    # Relocate preserved service values using the exact current source, including
    # every unedited occurrence. Display copies may have identical English text.
    leaderboard_asset = 'Untitled_Space_Game/Content/SpaceGame/Blueprints/UI_V2/Leaderboard/WBP_Top_Leaderboard.uexp'
    edits = [row for row in raws if row['asset'] == leaderboard_asset]
    original = (release.base / 'legacy-all' / leaderboard_asset).read_bytes()
    localized = (release.roundtrip / leaderboard_asset).read_bytes()
    preserved = []
    for service_id in ('Standard', 'Endless', 'CombatCircuit'):
        occurrences = _occurrences(original, service_id)
        untouched = [offset for offset in occurrences if not any(row['offset'] == offset for row in edits)]
        if service_id in ('Standard', 'Endless') and not untouched:
            raise ValueError(f'No remaining original leaderboard backend occurrence: {service_id}')
        for offset in untouched:
            destination = common._relocated_offset(original, edits, offset)
            assert read_serialized_value(localized, destination).text == service_id
            preserved.append(dict(value=service_id, sourceOffset=offset, installedOffset=destination))
    common.STRINGTABLE_MAPPING = release.base / f'stringtable-mapping-{release.tag}.json'
    common.LOCRES_MAPPING = release.base / f'locres-mapping-{release.tag}.json'
    common.RAW_MAPPING = release.base / f'raw-mapping-{release.tag}.json'
    common.ROUNDTRIP = release.roundtrip
    common.PAK_INPUT = release.pak_input
    common.FONT_BASELINE = release.fonts
    common.PAK_ROUNDTRIP = release.pak_roundtrip
    table_count, table_assets = common._verify_stringtables()
    from stringtable import parse_string_table
    for asset, additions in release.additions.items():
        packed = parse_string_table((release.roundtrip / asset).read_bytes())
        expected = {r['key']: r['target'] for r in tables if r['asset'] == asset} | additions
        assert len(packed.entries) == len(expected)
        assert {e.key: e.value for e in packed.entries} == expected
    pak_count, font_count, loc_count = common._verify_pak_and_locres()
    from pylocres import LocresFile
    for resource in release.pak_roundtrip.rglob('*.locres'):
        packed_locres = LocresFile()
        packed_locres.read(resource)
        for collision in loc_report['resolvedIdentityCollisions']:
            namespace = packed_locres[collision['namespace']]
            if namespace is not None and namespace[collision['key']] is not None:
                raise ValueError(f'Conflicting shared locres key is still packed: {collision["key"]}')
    glyphs = common._verify_glyphs([s for group in release.additions.values() for s in group.values()])
    references = audit(release.roundtrip, release.roundtrip)
    save(release.root / f'work/{release.tag}-stringtable-refs-roundtrip.json', references)
    assert not references['unresolved']
    expected_artifacts = [release.font_pak, Path(str(release.artifact) + '.ucas'), Path(str(release.artifact) + '.utoc')]
    assert {p.name for p in release.package.iterdir()} == set(OVERLAY)
    files = {}
    for name, artifact in zip(OVERLAY, expected_artifacts):
        assert sha(release.package / name) == sha(artifact)
        files[name] = sha(artifact)
    report = dict(gameVersion=release.version, translationVersion=release.tag, sourceContainersVerified=5,
                  assetsVerified=candidate['uasset_count'], exportCount=candidate['export_count'],
                  exportsRoundtrippedByteExact=len(actual), normalizedUassetHeaders=normalized,
                  stringTableAssets=table_assets, stringTableEntriesVerified=table_count,
                  repairedTableEntries=release.additions,
                  rawEntriesApplied=len(raws), rawAssets=raw_report['mappedAssets'],
                  removedRawAssets=len(raw_report['missingAssets']),
                  removedRawSourceIdentities=len(raw_report['missingSources']),
                  locresEntriesVerifiedPerFile=loc_count, untranslatedFTextCandidates=len(loc_report['unknown']),
                  leaderboardBackendOccurrencesPreserved=preserved,
                  stringTableReferences=references['references'], unresolvedStringTableReferences=0,
                  pakFilesRoundtripped=pak_count, fontFacesUnchanged=font_count,
                  translationGlyphsVerified=glyphs, runtimeVerified=False, files=files)
    archive = Path(str(release.artifact) + '-Package.zip')
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as output:
        for name in OVERLAY:
            output.write(release.package / name, name)
    with zipfile.ZipFile(archive) as check:
        assert set(check.namelist()) == set(OVERLAY) and check.testzip() is None
        for name in OVERLAY:
            assert hashlib.sha256(check.read(name)).hexdigest().upper() == files[name]
    report.update(packageZip=str(archive), packageZipSha256=sha(archive))
    save(release.final, report)
    print(json.dumps(report, ensure_ascii=False, indent=2))


def install(vanilla_confirmed: bool = False, release=V24) -> None:
    if not vanilla_confirmed:
        raise ValueError(f'User-confirmed vanilla {release.version} launch is required before installation.')
    closed()
    verify_baseline(release)
    report = load(release.final)
    if report['gameVersion'] != release.version or report['translationVersion'] != release.tag:
        raise ValueError('Wrong release verification report.')
    if report['assetsVerified'] <= 0 or report['unresolvedStringTableReferences'] or report['fontFacesUnchanged'] != 9:
        raise ValueError('Incomplete verification report.')
    for name in OVERLAY:
        assert sha(release.package / name) == report['files'][name]
    before = {name: sha(PAKS / name) for name in OVERLAY if (PAKS / name).is_file()}
    backup = ROOT / 'work/backups' / (f'before-{release.tag}-install-' + datetime.now().strftime('%Y%m%d-%H%M%S'))
    if before:
        backup.mkdir(parents=True, exist_ok=False)
        for name, digest in before.items():
            shutil.copy2(PAKS / name, backup / name)
            assert sha(backup / name) == digest
    closed()
    try:
        for name in OVERLAY:
            shutil.copy2(release.package / name, PAKS / name)
        for name in OVERLAY:
            assert sha(PAKS / name) == report['files'][name], name
        verify_baseline(release)
    except Exception:
        for name in OVERLAY:
            if name in before:
                shutil.copy2(backup / name, PAKS / name)
                assert sha(PAKS / name) == before[name]
            elif (PAKS / name).is_file():
                assert (PAKS / name).resolve().parent == PAKS.resolve()
                (PAKS / name).unlink()
        raise
    result = dict(gameVersion=release.version, translationVersion=release.tag,
                  vanillaLaunchUserConfirmed=True,
                  installedAt=datetime.now().astimezone().isoformat(),
                  previousOverlayBackup=load(release.base / 'baseline.json')['backup'],
                  installationBackup=str(backup) if before else None,
                  originalGameFilesVerified=5, runtimeVerified=False, files=report['files'])
    save(ROOT / f'work/{release.tag}-installation.json', result)
    print(json.dumps(result, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['prepare', 'inventory', 'stage', 'build', 'verify', 'install'])
    parser.add_argument('--retoc', type=Path)
    parser.add_argument('--repak', type=Path)
    parser.add_argument('--vanilla-confirmed', action='store_true',
                        help='install only: use after the user confirms vanilla 0.4.1 launches')
    args = parser.parse_args()
    if args.command == 'prepare':
        prepare()
    elif args.command == 'inventory':
        inventory()
    elif args.command == 'stage':
        stage()
    elif args.command == 'build':
        if not args.retoc or not args.repak or not args.retoc.is_file() or not args.repak.is_file():
            parser.error('build requires existing --retoc and --repak executable paths')
        build(args.retoc.resolve(), args.repak.resolve())
    elif args.command == 'verify':
        verify_release()
    elif args.command == 'install':
        install(args.vanilla_confirmed)


if __name__ == '__main__':
    main()
