"""Check, compare or rebuild the public translation catalog from a local Steam copy."""
import argparse
from collections import defaultdict
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import shutil
import struct

import release_v24 as pipeline
from release_v24 import ROOT, load, save, sha
from release_v25 import V25, UI_TABLE
from skill_category_v26 import TABLE, WIDGET
from sync_version_mappings import _validate_target
from stringtable import inventory

CATALOG = ROOT / 'translations/current'
LOCALES = ROOT / 'translations/locales'
DEFAULT = 'zh-CN'
VERSION = '0.5.1'
TAG = 'v27'
KINDS = ('stringtable', 'raw', 'locres')
COMPAT = {'DroneBay.Category': 'All Drone Bays', 'DroneBay.Fighter.Category': 'Fighter Bays'}


def locale_dir(locale):
    if not re.fullmatch(r'[a-z]{2,3}(?:-[A-Z][a-z]{3})?(?:-[A-Z]{2}|-[0-9]{3})?', locale):
        raise ValueError('Use a language tag such as fr, es-ES or zh-Hant')
    if locale.upper() in {'AUX', 'NUL', 'CON', 'PRN'}:
        raise ValueError('Reserved directory name')
    return CATALOG if locale == DEFAULT else LOCALES / locale


def init_locale(locale):
    path = locale_dir(locale)
    if locale == DEFAULT:
        raise ValueError('The default translation already exists')
    _, catalog = check()
    path.mkdir(parents=True, exist_ok=False)
    for kind, rows in catalog.items():
        with (path / f'{kind}.jsonl').open('x', encoding='utf-8', newline='\n') as stream:
            for row in rows:
                # The original Western UI fonts lack these two arrow glyphs.
                target = row['source'].replace('→', '->').replace('↓', '-')
                stream.write(json.dumps(dict(row, target=target), ensure_ascii=False) + '\n')
    save(path / 'compat.json', COMPAT)
    check(locale)
    print('Edit target fields in', path)


def additions(locale):
    if locale == DEFAULT:
        return V25.additions.copy()
    labels = load(locale_dir(locale) / 'compat.json')
    if not isinstance(labels, dict) or labels.keys() != COMPAT.keys():
        raise ValueError('Expected both compatibility keys in compat.json')
    for key, source in COMPAT.items():
        if not isinstance(labels[key], str) or not labels[key].strip():
            raise ValueError(f'Missing compatibility label: {key}')
        _validate_target(source, labels[key], key)
    return {UI_TABLE: labels}


def read_lines(path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8-sig').splitlines()]


def identity_hash(rows):
    identities = [{k: v for k, v in row.items() if k != 'target'} for row in rows]
    return hashlib.sha256(json.dumps(identities, sort_keys=True).encode()).hexdigest()


def check(locale=DEFAULT):
    directory = locale_dir(locale)
    meta = load(CATALOG / 'baseline.json')
    result = {}
    for kind in KINDS:
        rows = read_lines(directory / (kind + '.jsonl'))
        if identity_hash(rows) != meta['identityHashes'][kind]:
            raise ValueError(f'{kind}: source identities or order changed. Review the baseline.')
        for line, row in enumerate(rows, 1):
            s, t = row['source'], row['target']
            where = f'{locale}/{kind}.jsonl:{line}'
            if not isinstance(t, str) or (s and not t.strip()) or s.count('|plural(') != t.count('|plural('):
                raise ValueError(f'Empty target or changed plural syntax at {where}')
            _validate_target(s, t, where)
        result[kind] = rows
        unchanged = sum(bool(r['source']) and r['source'] == r['target'] for r in rows)
        print(locale, kind, len(rows), 'unchanged nonempty sources:', unchanged)
    additions(locale)
    return meta, result


def extract(game, root, tools, expected=None):
    paks = game / 'Untitled_Space_Game/Content/Paks'
    source = root / 'source-paks'
    source.mkdir(parents=True)
    hashes = {name: sha(paks / name) for name in pipeline.NAMES}
    if expected and hashes != expected['originals']:
        raise ValueError('Different game build. Run diff to review it first.')
    exe = game / 'Untitled_Space_Game/Binaries/Win64/Untitled_Space_Game-Win64-Shipping.exe'
    exe_hash = sha(exe)
    if expected and exe_hash != expected['exe']:
        raise ValueError('Unreviewed executable build')
    for name in pipeline.NAMES:
        shutil.copy2(paks / name, source / name)
        if sha(source / name) != hashes[name]:
            raise ValueError(f'Source changed: {name}')
    retoc, repak = tools
    pipeline.run(repak, 'unpack', source / pipeline.NAMES[-1], '--output', root / 'pak-original')
    ini = root / 'pak-original/Untitled_Space_Game/Config/DefaultGame.ini'
    build = next(line.split('=', 1)[1] for line in ini.read_text(encoding='utf-8-sig').splitlines()
                 if line.startswith('ProjectVersion='))
    if expected and build != expected['build']:
        raise ValueError(f'Unexpected build: {build}')
    save(root / 'baseline.json', dict(build=build, originals=hashes, exe=exe_hash))
    pipeline.run(retoc, 'to-legacy', '--version', 'UE5_7', '--no-shaders', source, root / 'legacy-all')
    inventory(root / 'legacy-all', root / 'stringtables.jsonl')
    print('Extracted', build, root)


def verify_skill_call(data, names):
    # In 0.5.1 the original blueprint already supplies ST_Skills as the first name.
    call = bytes.fromhex('68d5ffffff42010000003c00000000000000acffffff000100000017000000000000000500000021')
    if data.count(call) != 1:
        raise ValueError('Unexpected skill category call')
    index, number, end = struct.unpack_from('<iiB', data, data.index(call) + len(call))
    if index != 0 or number or end != 0x16 or not names or names[0] != TABLE:
        raise ValueError('Unexpected skill category table')


def verify_widget(root):
    from audit_stringtable_refs import read_names

    data = (root / WIDGET).read_bytes()
    header = (root / WIDGET).with_suffix('.uasset')
    names = read_names(header, len(data))
    verify_skill_call(data, names)
    h = header.read_bytes()
    count, offset = struct.unpack_from('<ii', h, 178)
    imports = [tuple(names[struct.unpack_from('<i', h, i + field)[0]] for field in (0, 8, 20))
               for i in range(offset, offset + count * 32, 32)]
    # Compare the normalized packed import list and remaining names with v26.
    normalized = [imports, names[1:]]
    if (count != 102 or hashlib.sha256(json.dumps(normalized).encode()).hexdigest()
            != 'e3c1098e02bd85308f9c3c5b3b58e1391578855397c1ebf88f669cc6dc0a1825'):
        raise ValueError('Unexpected packed skill widget names or imports')


def build(game, root, tools, meta, catalog, locale=DEFAULT):
    release = pipeline.Release(VERSION, TAG, root=root, paks=game / 'Untitled_Space_Game/Content/Paks')
    release.additions = additions(locale)
    release.allow_fallback = locale != DEFAULT
    release.artifact = root / 'artifacts' / f'StarforgedLegacy-Localization-{release.version}-{locale}-{release.tag}'
    base = release.base
    extract(game, base, tools, meta)
    current = [(r['asset'], r['key'], r['source']) for r in read_lines(base / 'stringtables.jsonl')]
    if sorted(current) != sorted((r['asset'], r['key'], r['source']) for r in catalog['stringtable']):
        raise ValueError('StringTable inventory differs from the catalog')
    save(base / 'stringtable-needs-review.json', [])
    for kind, rows in catalog.items():
        save(base / f'{kind}-mapping-{TAG}.json', rows)
        if kind != 'stringtable':
            save(base / f'{kind}-mapping-{TAG}-report.json', meta[kind + 'Review'])
    release.fonts = base / 'fonts'
    font = base / 'pak-original/Engine/Content/EngineFonts/Faces/DroidSansFallback.ufont'
    if sha(font) != meta['font']:
        raise ValueError('Unreviewed font')
    for face in meta['faces']:
        target = release.fonts / face
        target.parent.mkdir(parents=True, exist_ok=True)
        source = font if locale == DEFAULT else base / 'pak-original' / face
        shutil.copy2(source, target)

    pipeline.stage(release)
    pipeline.build(*tools, release)
    verify_widget(release.roundtrip)
    pipeline.verify_release(release)
    report = load(release.final)
    archive = Path(report['packageZip'])
    (archive.parent / 'SHA256SUMS.txt').write_text(
        report['packageZipSha256'].lower() + '  ' + archive.name + '\n', encoding='ascii', newline='\n')
    print('Verified local package:', archive)


def compare(root, catalog):
    """Write review queues only. An ordinal is a candidate, never proof of display use."""
    from inventory_ftext_identities import inventory as ftext_inventory
    from inventory_mapping_sources import _occurrences
    from release_v25 import extra_properties
    from stringtable import table_path

    source = root / 'legacy-all'
    tables = read_lines(root / 'stringtables.jsonl')
    known = {(r['asset'], r['key'], r['source']): r['target'] for r in catalog['stringtable']}
    found = {(r['asset'], r['key'], r['source']) for r in tables}
    pending = [r for r in tables if (r['asset'], r['key'], r['source']) not in known]
    removed = [r for r in catalog['stringtable'] if (r['asset'], r['key'], r['source']) not in found]
    outside = [p.relative_to(source).as_posix() for p in source.rglob('ST_*.uexp') if not table_path(p)]
    save(root / 'table-review.json', dict(newOrChanged=pending, removedOrChanged=removed,
                                         unrecognizedPaths=sorted(outside)))

    identities, stats = ftext_inventory(source)
    previous = {(r['namespace'], r['key'], r['source']) for r in catalog['locres']}
    variants = defaultdict(set)
    for row in identities:
        variants[row['namespace'], row['key']].add(row['source'])
    review = [r for r in identities if (r['namespace'], r['key'], r['source']) not in previous
              or len(variants[r['namespace'], r['key']]) > 1]
    save(root / 'ftext-identities.json', identities)
    save(root / 'ftext-review.json', review)

    by_asset = defaultdict(list)
    for row in catalog['raw']:
        by_asset[row['asset']].append(row)
    moved, uncertain = [], []
    for asset, rows in by_asset.items():
        path = source / asset
        data = path.read_bytes() if path.exists() else b''
        offsets = {s: _occurrences(data, s) for s in {r['source'] for r in rows}}
        for row in rows:
            matches = offsets[row['source']]
            if len(matches) != row['occurrences']:
                uncertain.append(dict(row, currentOffsets=matches))
            else:
                moved.append(dict(row, offset=matches[row['ordinal']]))
    save(root / 'raw-candidates.json', moved)
    save(root / 'raw-review.json', uncertain)
    matched = {(r['asset'], r['offset']) for r in moved}
    extra = []
    for group in ('DataTables', 'DataAssets', 'Blueprints'):
        for path in sorted((source / 'Untitled_Space_Game/Content/SpaceGame' / group).rglob('*.uexp')):
            asset = path.relative_to(source).as_posix()
            for key, value in extra_properties(path.read_bytes()):
                if value.text.strip() and (asset, value.start) not in matched:
                    extra.append(dict(asset=asset, offset=value.start, key=key, source=value.text))
    save(root / 'extra-review.json', extra)
    summary = dict(build=load(root / 'baseline.json')['build'], tables=len(tables),
                   tableNewOrChanged=len(pending), tableRemovedOrChanged=len(removed),
                   unrecognizedPaths=len(outside), ftext=stats, ftextReview=len(review),
                   rawCandidates=len(moved), rawReview=len(uncertain), extraReview=len(extra),
                   nativeReviewRequired=True)
    save(root / 'summary.json', summary)
    print(json.dumps(summary, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['init', 'check', 'build', 'diff'])
    parser.add_argument('--locale', default=DEFAULT, help='translation language, default zh-CN')
    parser.add_argument('--all', action='store_true', help='check every language directory')
    parser.add_argument('--game', type=Path)
    parser.add_argument('--retoc', type=Path, default=shutil.which('retoc'))
    parser.add_argument('--repak', type=Path, default=shutil.which('repak'))
    args = parser.parse_args()
    if not __debug__:
        parser.error('Assertions must be enabled')
    if args.all and (args.command != 'check' or args.locale != DEFAULT):
        parser.error('--all is for check without --locale')
    if args.command == 'init':
        init_locale(args.locale)
        return
    meta, catalog = check(args.locale)
    if args.command == 'check':
        if args.all and LOCALES.is_dir():
            for directory in sorted(LOCALES.iterdir()):
                if directory.is_dir():
                    check(directory.name)
        return
    if not args.game or not args.game.is_dir():
        parser.error('Pass --game with the Steam game directory')
    tools = (args.retoc, args.repak)
    if not all(tool and tool.is_file() for tool in tools) or not shutil.which('rtk'):
        parser.error('Require RTK in PATH and retoc/repak in PATH or via --retoc and --repak')
    root = ROOT / 'work' / datetime.now().strftime(args.command + '-%Y%m%d-%H%M%S-%f')
    root.mkdir(parents=True)
    print('Workspace:', root, flush=True)
    if args.command == 'build':
        build(args.game.resolve(), root, tools, meta, catalog, args.locale)
    else:
        extract(args.game.resolve(), root, tools)
        compare(root, catalog)


if __name__ == '__main__':
    main()
