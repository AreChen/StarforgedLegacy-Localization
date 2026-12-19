"""0.5.0@3459 UI hotfix: add reviewed native display identities to both locres."""
import argparse
from collections import defaultdict
from pathlib import Path
import re
import struct

import pefile

import release_v24 as shared
from release_v24 import ROOT, load, save
from release_v25 import BASE, V25
from skill_category_v26 import patch_skill, check_call, TABLE, WIDGET, ARG
from sync_version_mappings import _validate_target

V26 = shared.Release('0.5.0', 'v26')
V26.additions = V25.additions.copy()
V26.postprocess_raw = patch_skill
CATALOG = ROOT / 'translations/0.5.0-native'
EXE = shared.GAME / 'Untitled_Space_Game/Binaries/Win64/Untitled_Space_Game-Win64-Shipping.exe'
EXE_SHA = 'FF7E552A23B45D1F778DAFA06CBF7049B9DAB54DDE78B8F90E3F1B8EE46727C2'
LOCTEXT = 0x141368B80


def native_inventory():
    """Read only the current game's static FText call arguments, not engine text."""
    if shared.sha(EXE) != EXE_SHA:
        raise ValueError('Unreviewed executable build')
    data = EXE.read_bytes()
    with pefile.PE(str(EXE), fast_load=True) as pe:
        base = pe.OPTIONAL_HEADER.ImageBase
        section = next(s for s in pe.sections if s.Name.startswith(b'.text'))
        code = data[section.PointerToRawData:section.PointerToRawData + section.SizeOfRawData]
        va = base + section.VirtualAddress

        def literal(j):
            try:
                rva = va + j + 7 + struct.unpack_from('<i', code, j + 3)[0] - base
                start = pe.get_offset_from_rva(rva)
                end = data.find(b'\0\0', start, start + 2000)
                if end < 0:
                    return None
                text = data[start:end + (end-start) % 2].decode('utf-16-le')
                return text if all(c.isprintable() or c in '\t\r\n' for c in text) else None
            except (pefile.PEFormatError, ValueError):
                return None

        found = {}
        for i in range(0x145600000 - va, 0x146130000 - va):
            if code[i] != 0xe8 or va + i + 5 + struct.unpack_from('<i', code, i + 1)[0] != LOCTEXT:
                continue
            args = []
            for operand in (b'\x48\x8d\x15', b'\x4c\x8d\x05', b'\x4c\x8d\x0d'):
                j = code.rfind(operand, i-128, i)
                args.append(literal(j) if j >= 0 else None)
            if None in args:
                continue
            ns, key, source = args
            # This call shares a tail: Charge uses the key itself as its source.
            if (ns, key) == ('SelectedFields', 'Charge'):
                continue
            found[ns, key, source] = dict(namespace=ns, key=key, source=source, origin=hex(va+i))
    if len(found) != 888:
        raise ValueError(f'Native inventory changed: {len(found)}')
    for row in load(CATALOG / 'branches.json'):
        ns, key, s = row['namespace'], row['key'], row['source']
        if any((x + '\0').encode('utf-16-le') not in data for x in (ns, key, s)):
            raise ValueError(f'Branch identity missing: {key}')
        found[ns, key, s] = row
    return list(found.values())


def inventory():
    native = native_inventory()
    explicit = {}
    for path in sorted(CATALOG.glob('part*.json')):
        explicit.update(load(path))
    explicit.update(load(CATALOG / 'formats.json'))
    options = defaultdict(set)
    for kind in ('raw', 'stringtable', 'locres'):
        rows = load(BASE / f'{kind}-mapping-v25.json')
        for r in rows:
            options[r['source']].add(r['target'])
        if kind != 'locres':
            save(BASE / f'{kind}-mapping-v26.json', rows)
    save(BASE / 'raw-mapping-v26-report.json', load(BASE / 'raw-mapping-v25-report.json'))
    loc = {(r['namespace'], r['key']): r for r in rows}
    report = load(BASE / 'locres-mapping-v25-report.json')
    excluded = {(r['namespace'], r['key']) for r in report['resolvedIdentityCollisions']}
    # Old shop labels have different CRCs. Keep their reviewed property fallbacks.
    excluded.add(('ShopWidget', 'RepairMaxFullButtonText'))
    skipped = []
    added = []
    for row in native:
        ns, key, s = row['namespace'], row['key'], row['source']
        identity = ns, key
        if ns in {'MovementAbility', 'JsonObjectConverter', 'SpaceAbilitySet', 'AttributeRichText',
                  'DevCombatLog'} or identity in excluded:
            continue
        if identity in loc:
            if loc[identity]['source'] != s:
                if identity == ('PlayerReport', 'MenuEntry') and s == 'Send Feedback':
                    # The all-caps asset copy has a verified Chinese property fallback.
                    loc[identity] = dict(row, target='发送反馈')
                    continue
                raise ValueError(f'Conflicting source: {row} vs {loc[identity]}')
            continue
        t = row.get('target') or explicit.get(s)
        if not t and len(options[s]) == 1:
            t = next(iter(options[s]))
        if not t or t == s:
            skipped.append(row)
            continue
        _validate_target(s, t, identity)
        loc[identity] = dict(row, target=t)
        added.append(loc[identity])
    report.update(mappedEntries=len(loc), nativeScanned=len(native), nativeSkipped=skipped,
                  nativeAdditions=len(added))
    save(BASE / 'locres-mapping-v26.json', list(loc.values()))
    save(BASE / 'locres-mapping-v26-report.json', report)
    save(BASE / 'native-additions-v26.json', added)
    print('Native scanned / new / other:', len(native), len(added), len(skipped))
    print('Remaining sources:', sorted({r['source'] for r in skipped}))


def verify_ui():
    from audit_stringtable_refs import read_names
    from stringtable import parse_string_table

    def widget_info(root):
        path = root / WIDGET
        data = path.read_bytes()
        h = path.with_suffix('.uasset')
        names = read_names(h, len(data))
        header = h.read_bytes()
        count, offset = struct.unpack_from('<ii', header, 178)
        imports = [tuple(names[struct.unpack_from('<i', header, i + field)[0]]
                         for field in (0, 8, 20)) for i in range(offset, offset + count * 32, 32)]
        return data, names, imports

    old, names, imports = widget_info(V25.roundtrip)
    new, packed, new_imports = widget_info(V26.roundtrip)
    check_call(old, names, 'None')
    check_call(new, packed, TABLE)
    if (names[:95] + [TABLE] + names[95:] != packed or imports != new_imports
            or old[:ARG] != new[:ARG] or old[ARG+4:] != new[ARG+4:]):
        raise ValueError('Unexpected skill widget change')
    path = V26.roundtrip / 'Untitled_Space_Game/Content/SpaceGame/StringTables/ST_Skills.uexp'
    categories = {e.key: e.value for e in parse_string_table(path.read_bytes()).entries
                  if e.key.startswith('SkillType.')}
    assert categories == {'SkillType.ShipSystem': '舰船系统', 'SkillType.PassiveBonus': '被动加成',
                          'SkillType.Unlock': '解锁', 'SkillType.BonusAugment': '额外增强件'}
    targets = {(r['namespace'], r['key']): r['target'] for r in load(BASE / 'locres-mapping-v26.json')}
    for ns, key, expected in [
        ('SkillTree', 'Requires', '前置技能'), ('SkillTree', 'MaximumRank', '已满级'),
        ('PlayerReport', 'FeedbackShortcut', '反馈 [{0}]'),
        ('SpireMapRunStatus', 'StatusFormat', '扇区 {0}/{1} - 威胁 {2}'),
        ('SpireMapHexSummary', 'StandardSubtitle', '标准'),
        ('SpireMapUIScene', 'WarpButtonFormat', '跃迁至{Destination}'),
        ('ObjectiveTracker', 'Hull', '船体'), ('SharedEnhancement', 'Projectile', '投射物'),
        ('WeaponComparison', 'DetailsAction', '详情'), ('ShipStats', 'DroneBays', '无人机舱'),
    ]:
        assert targets[ns, key] == expected
    for ns, key in [('TravelFeedback', 'Title'), ('TravelFeedback', 'InFlight'),
                    ('TravelFeedback', 'Direct'), ('ShipOverview', 'WeaponTotal'),
                    ('DroneBayFitting', 'ShipRule')]:
        assert re.search('[一-龥]', targets[ns, key])
    print('Checked skill table binding,', len(imports), 'widget imports and screenshot identities')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['inventory', 'stage', 'build', 'verify', 'install'])
    parser.add_argument('--retoc', type=Path)
    parser.add_argument('--repak', type=Path)
    parser.add_argument('--vanilla-confirmed', action='store_true')
    args = parser.parse_args()
    if not __debug__ or shared.sha(EXE) != EXE_SHA:
        parser.error('Require normal Python and 0.5.0@3459 executable')
    if args.command == 'inventory':
        inventory()
    elif args.command == 'stage':
        shared.stage(V26)
    elif args.command == 'build':
        if not all(p and p.is_file() for p in (args.retoc, args.repak)):
            parser.error('build requires --retoc and --repak')
        shared.build(args.retoc, args.repak, V26)
    elif args.command == 'verify':
        verify_ui()
        shared.verify_release(V26)
    elif args.command == 'install':
        verify_ui()
        shared.install(args.vanilla_confirmed, V26)


if __name__ == '__main__':
    main()
