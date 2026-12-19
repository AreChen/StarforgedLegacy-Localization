"""0.5.0@3459 migration. Only translation text is inherited, never cooked assets."""

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path

if __package__:
    from . import release_v24 as shared
    from .inventory_mapping_sources import _occurrences, relocate
    from .raw_fstring import read_serialized_value
    from .sync_locres_version import sync
    from .sync_version_mappings import _validate_target
else:
    import release_v24 as shared
    from inventory_mapping_sources import _occurrences, relocate
    from raw_fstring import read_serialized_value
    from sync_locres_version import sync
    from sync_version_mappings import _validate_target

ROOT, load, save = shared.ROOT, shared.load, shared.save

V25 = shared.Release('0.5.0', 'v25')
UI_TABLE = 'Untitled_Space_Game/Content/SpaceGame/StringTables/ST_UI.uexp'
# BP_Global_Data still queries both legacy keys at original offsets 8242 and 8287.
V25.additions[UI_TABLE] = {'DroneBay.Category': '所有无人机舱', 'DroneBay.Fighter.Category': '战机舱'}
BASE = V25.base
SOURCE = BASE / 'legacy-all'
PREVIOUS = shared.V24.base
TRANSLATIONS = ROOT / 'translations/0.5.0'
RETIRED = {
    ('NarrativeEvents', 'NarrativeRandomEnhancementName', 'Random {0} {1} Enhancement'),
    ('SpaceHUD', 'GenericSectorHazardDescriptionFallback', 'A sector hazard is active.'),
    ('SpaceHUDWidget', 'SectorHazardRewardLabel', 'Reward:'),
}
PROGRESSION = {
    'Kill 1,000 Slowed enemies.': '击杀 1,000 名处于减速状态的敌人。',
    'Kill 2,500 Slowed enemies.': '击杀 2,500 名处于减速状态的敌人。',
    'Apply Armor Breach to 4,000 enemies.': '对 4,000 名敌人施加破甲。',
    'Kill 2,000 Armor Breached enemies.': '击杀 2,000 名处于破甲状态的敌人。',
}


def extract():
    from stringtable import inventory
    from inventory_ftext_identities import inventory as identities

    shared.verify_baseline(V25)
    ini = BASE / 'pak-original/Untitled_Space_Game/Config/DefaultGame.ini'
    if 'ProjectVersion=0.5.0@3459' not in ini.read_text(encoding='utf-8-sig').splitlines():
        raise ValueError('Unexpected version')
    inventory(SOURCE, BASE / 'stringtables.jsonl')
    current, stats = identities(SOURCE)
    save(BASE / 'ftext-identities.json', current)
    save(BASE / 'ftext-identities-report.json', stats)
    # Re-discover properties by current identity. Relocate only legacy raw labels.
    properties = {(o['asset'], o['offset']) for r in load(PREVIOUS / 'ftext-identities.json')
                  for o in r['occurrences'] if o['kind'] == 'property'}
    previous = [r for r in load(PREVIOUS / 'raw-mapping-v24.json')
                if (r['asset'], r['offset']) not in properties]
    save(BASE / 'raw-prev.json', previous)
    migrated, report = relocate(SOURCE, [BASE / 'raw-prev.json'], PREVIOUS / 'legacy-all')
    save(BASE / 'migrated.json', migrated)
    save(BASE / 'migrated-report.json', report)


def overrides():
    result = {}
    for path in sorted(TRANSLATIONS.glob('*.json')):
        for source, target in load(path).items():
            if source in result and result[source] != target:
                raise ValueError(f'Conflicting overrides for {source!r} in {path}')
            _validate_target(source, target, path.name + ': ' + source)
            result[source] = target
    return result


def check_collisions(records, expected):
    groups = defaultdict(list)
    for row in records:
        groups[row['namespace'], row['key']].append(row)
    conflicts = {k: group for k, group in groups.items() if len(group) > 1}
    if ([row for group in conflicts.values() for row in group] != expected
            or any(o['kind'] != 'property' for r in expected for o in r['occurrences'])):
        raise ValueError('Unreviewed FText collision or property location')
    return conflicts


def identity(row):
    return row['namespace'], row['key'], row['source']


def tables(explicit, agreed):
    old = {(r['asset'], r['key'], r['source']): r['target']
           for r in load(PREVIOUS / 'stringtable-mapping-v24.json')}
    mapped, pending = [], []
    for line in (BASE / 'stringtables.jsonl').read_text(encoding='utf-8').splitlines():
        record = json.loads(line)
        item = {k: record[k] for k in ('asset', 'key', 'source')}
        s = item['source']
        target = explicit.get(s, old.get(tuple(item.values()), agreed.get(s)))
        if target is None or (s and not target):
            pending.append(record)
            continue
        _validate_target(s, target, item)
        mapped.append(dict(item, target=target))
    save(BASE / 'stringtable-mapping-v25.json', mapped)
    save(BASE / 'stringtable-needs-review.json', pending)
    print('Tables mapped / pending:', len(mapped), len(pending))


def extra_properties(data):
    """Invariant FText and history-0 FText with a serialized empty namespace."""
    for match in re.finditer(rb'\x02\0\0\0\xff\x01\0\0\0|\x00{5}\x01\0\0\0\0', data):
        start = match.end() + 4
        try:
            field = read_serialized_value(data, start)
            if data[match.start()] == 2:
                yield None, field
            elif (re.fullmatch(r'[A-Za-z_][A-Za-z0-9_.]{0,127}', field.text)
                  and not re.fullmatch('[a-fA-F0-9]{32}', field.text)):
                yield field.text, read_serialized_value(data, field.end + 4)
        except ValueError:
            continue


def extra_labels(edits, explicit):
    invariant = load(ROOT / 'translations/0.5.0-invariant.json')
    seen = set()
    game = SOURCE / 'Untitled_Space_Game/Content/SpaceGame'
    for group in ('DataTables', 'DataAssets', 'Blueprints'):
        for path in (game / group).rglob('*.uexp'):
            asset = path.relative_to(SOURCE).as_posix()
            for key, value in extra_properties(path.read_bytes()):
                s = value.text
                if key is None:
                    target = invariant.get(s)
                    if target:
                        seen.add(s)
                else:
                    target = explicit.get(s)
                if target is None:
                    continue
                pair = asset, value.start
                entry = dict(asset=asset, offset=value.start, source=s, target=target)
                if edits.setdefault(pair, entry) != entry:
                    raise ValueError(f'Conflicting raw label at {pair}')
    if seen != set(invariant):
        raise ValueError(f'Missing invariant labels: {set(invariant) - seen}')


def raw_labels(explicit):
    migrated = load(BASE / 'migrated.json')
    edits = {(r['asset'], r['offset']): dict(r, target=explicit.get(r['source'], r['target']))
             for r in migrated}
    for name in ('Master', 'Unlock'):
        asset = f'Untitled_Space_Game/Content/SpaceGame/DataTables/Progression/DT_{name}_Progression_Data.uexp'
        data = (SOURCE / asset).read_bytes()
        for source, target in PROGRESSION.items():
            offset, = _occurrences(data, source)
            edits[asset, offset] = dict(asset=asset, offset=offset, source=source, target=target)
    extra_labels(edits, explicit)
    return edits


def shop_conflicts(records, dropped):
    asset = 'Untitled_Space_Game/Content/SpaceGame/Blueprints/UI_V2/Shop/WBP_UI_Shop.uexp'
    expected = {
        'RepairMaxPartialButtonText': ('REPAIR {0} HP', '+{0} HP', 7738),
        'RepairPatchButtonText': ('REPAIR +5%', 'HALF', 7796),
    }
    if len(dropped) != len(expected) or {r['key'] for r in dropped} != set(expected):
        raise ValueError('Unexpected native collisions')
    result = {}
    for row in dropped:
        key = row['key']
        old, current, offset = expected[key]
        entry = dict(namespace='ShopWidget', key=key, source=current,
                     occurrences=[dict(asset=asset, offset=offset, kind='property')])
        if identity(row) != ('ShopWidget', key, old) or entry not in records:
            raise ValueError('Shop collision evidence changed')
        result['ShopWidget', key] = [entry]
    return result


def inventory():
    explicit = overrides()
    previous = [PREVIOUS / f'{kind}-mapping-v24.json' for kind in ('locres', 'raw', 'stringtable')]
    options = defaultdict(set)
    for path in previous:
        for r in load(path):
            options[r['source']].add(r['target'])
            if '观测者' in r['target'] and 'Observer' in r['source']:
                explicit.setdefault(r['source'], r['target'].replace('观测者', '观察者'))
    agreed = {s: next(iter(ts)) for s, ts in options.items() if len(ts) == 1}
    tables(explicit, agreed)

    records = load(BASE / 'ftext-identities.json')
    collisions = check_collisions(records, load(ROOT / 'translations/0.5.0-collisions.json'))
    current = [{k: r[k] for k in ('namespace', 'key', 'source')} | {'target': explicit[r['source']]}
               for r in records if r['source'] in explicit]
    save(BASE / 'display-overrides.json', current)
    exe = shared.GAME / 'Untitled_Space_Game/Binaries/Win64/Untitled_Space_Game-Win64-Shipping.exe'
    loc, report = sync(BASE / 'ftext-identities.json', previous[0], [BASE / 'display-overrides.json'],
                       previous, exe)
    if {identity(r) for r in report['nativeMissing']} != RETIRED:
        raise ValueError('Unexpected change in native text inventory')
    native = [r for r in report['droppedIdentityCollisions'] if r['origin'].startswith('0x')]
    collisions.update(shop_conflicts(records, native))
    report['excludedNative'] = native
    if any(identity(r)[:2] not in collisions for r in report['droppedIdentityCollisions']):
        raise ValueError('Unexpected native or asset collision')
    loc = [r for r in loc if identity(r)[:2] not in collisions]
    targets = {identity(r): r['target'] for r in loc}
    resolved = []
    for (ns, key), variants in collisions.items():
        for r in variants:
            s = r['source']
            target = explicit.get(s, agreed.get(s))
            if not target:
                raise ValueError(f'Untranslated shared property: {s}')
            targets[identity(r)] = target
        resolved.append(dict(namespace=ns, key=key, policy='property fallback only', variants=variants))
    report.update(mappedEntries=len(loc), retiredNative=report['nativeMissing'], nativeMissing=[],
                  resolvedIdentityCollisions=resolved, droppedIdentityCollisions=[])
    save(BASE / 'locres-mapping-v25.json', loc)
    save(BASE / 'locres-mapping-v25-report.json', report)

    edits = raw_labels(explicit)
    for r in records:
        target = targets.get(identity(r))
        if target is None:
            continue
        for o in r['occurrences']:
            if o['kind'] != 'property':
                continue
            pair = o['asset'], o['offset']
            edit = dict(asset=pair[0], offset=pair[1], source=r['source'], target=target)
            if edits.setdefault(pair, edit) != edit:
                raise ValueError(f'Overlapping property: {pair}')
    raw = [edits[k] for k in sorted(edits)]
    for r in raw:
        _validate_target(r['source'], r['target'], r['asset'])
    migration = load(BASE / 'migrated-report.json')
    migration.update(mappedAssets=len({r['asset'] for r in raw}), mappedOccurrences=len(raw))
    save(BASE / 'raw-mapping-v25.json', raw)
    save(BASE / 'raw-mapping-v25-report.json', migration)
    print('Raw / locres / excluded FText:', len(raw), len(loc), len(report['unknown']))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['extract', 'inventory', 'stage', 'build', 'verify', 'install'])
    parser.add_argument('--retoc', type=Path)
    parser.add_argument('--repak', type=Path)
    parser.add_argument('--vanilla-confirmed', action='store_true')
    args = parser.parse_args()
    if not __debug__:
        parser.error('Release checks require Python assertions.')
    if args.command == 'extract':
        extract()
    elif args.command == 'inventory':
        inventory()
    elif args.command == 'stage':
        shared.stage(V25)
    elif args.command == 'build':
        if not all(p and p.is_file() for p in (args.retoc, args.repak)):
            parser.error('build requires --retoc and --repak')
        shared.build(args.retoc, args.repak, V25)
    elif args.command == 'verify':
        shared.verify_release(V25)
    elif args.command == 'install':
        shared.install(args.vanilla_confirmed, V25)


if __name__ == '__main__':
    main()
