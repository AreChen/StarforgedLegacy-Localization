"""Derive exact, reviewable mappings; only GUID FText and localized bytecode.

Existing v19 translations are preserved by scanning the current candidate first.
Never treats arbitrary ASCII strings, FName values or lookup IDs as display text.
"""
import json
import re
from pathlib import Path
from raw_fstring import read_serialized_value
from textconst import parse_localized_textconst
from merge_stringtable_mappings import _validate_target

ROOT = Path(__file__).resolve().parents[1]


def dictionary():
    result = {}
    files = sorted((ROOT/'translations').glob('*.json')) + [ROOT/'work/starforged-0.3.2/mapping-v2.json']
    for path in files:
        rows = json.loads(path.read_text(encoding='utf-8-sig'))
        if isinstance(rows, list):
            for row in rows:
                if isinstance(row, dict) and 'source' in row and 'target' in row and any(ord(c)>127 for c in row['target']):
                    result[row['source']] = row['target']
    for path in sorted((ROOT/'translations').glob('v20-*.tsv')):
        for line in path.read_text(encoding='utf8').splitlines():
            if not line or line.startswith('#'): continue
            source, target = line.split('\t')
            result[source.replace('\\n','\n')] = target.replace('\\n','\n')
    return result


def localized_properties(data):
    for match in re.finditer(rb'[0-9A-Fa-f]{32}\0', data):
        start = match.end()+4
        try:
            v = read_serialized_value(data, start)
        except (ValueError, UnicodeError):
            continue
        yield start, v.text


def property_identity(data, source_start):
    """Recover a history-0 FText namespace and GUID key, not an arbitrary string."""
    key_start = source_start - 37
    key = read_serialized_value(data, key_start)
    if not re.fullmatch('[0-9A-Fa-f]{32}', key.text): raise ValueError('Not a GUID key')
    namespace_end = key_start - 4
    candidates = []
    for namespace_start in range(max(9, namespace_end-256), namespace_end+1):
        try: ns = read_serialized_value(data, namespace_start)
        except (ValueError, UnicodeError): continue
        if ns.end == namespace_end and data[namespace_start-5] == 0 and all(c.isprintable() for c in ns.text):
            candidates.append(ns.text)
    if len(candidates) != 1: raise ValueError(f'Ambiguous FText namespace at {source_start}: {candidates}')
    return candidates[0], key.text


def main():
    targets = dictionary()
    raw, loc, unknown = [], [], []
    for category in ('dataassets', 'blueprints', 'datatables'):
        original = ROOT/f'work/v20-original-{category}' if category != 'datatables' else ROOT/'work/starforged-0.3.2/legacy-datatables'
        for path in sorted(original.rglob('*.uexp')):
            relative = path.relative_to(original).as_posix()
            if '/SpaceGame/' not in relative or '/CommonUI/' in relative: continue
            current = ROOT/'work/v19-candidate'/relative
            data = (current if current.exists() else path).read_bytes()
            # Also localize original identities: saved runs can retain original English
            # FText source strings even after the underlying asset is translated.
            original_data = path.read_bytes()
            for original_offset, original_source in localized_properties(original_data):
                if original_source in targets and original_source != targets[original_source]:
                    ns, key = property_identity(original_data, original_offset)
                    loc.append(dict(namespace=ns,key=key,source=original_source,target=targets[original_source],origin=relative))
            for offset, source in localized_properties(data):
                if source in targets and source != targets[source]:
                    raw.append(dict(asset=relative,offset=offset,source=source,target=targets[source],basis='v19' if current.exists() else category))
                elif source.isascii() and re.search('[a-zA-Z]{3}', re.sub(r'\{[^}]*\}|<[^>]*>', '', source)):
                    unknown.append(dict(asset=relative,offset=offset,source=source,kind='property'))
            for m in re.finditer(rb'\x29\x01\x1f', data):
                try: entry = parse_localized_textconst(data,m.start()+3)
                except ValueError: continue
                source = entry['source']
                if source in targets and source != targets[source]:
                    loc.append(dict(namespace=entry['namespace'],key=entry['key'],source=source,target=targets[source],origin=relative))
                elif source.isascii() and re.search('[a-zA-Z]{3}',re.sub(r'\{[^}]*\}|<[^>]*>', '', source)):
                    unknown.append(dict(asset=relative,offset=m.start()+3,source=source,kind='bytecode'))
    natives = json.loads((ROOT/'work/v20-native-inventory.json').read_text(encoding='utf8'))
    for r in natives:
        if int(r['call_va'],16) >= 0x145000000 or r['namespace'] in ('AttributeRichText','MovementAbility','JsonObjectConverter','SpaceAbilitySet'): continue
        if r['source'] in targets:
            loc.append(dict(namespace=r['namespace'],key=r['key'],source=r['source'],target=targets[r['source']],origin=r['call_va']))
        elif re.search('[a-zA-Z]{3}',re.sub(r'\{[^}]*\}', '', r['source'])):
            unknown.append(dict(asset=r['namespace'],source=r['source'],kind='native'))
    unique = {}
    for row in loc:
        k = row['namespace'], row['key']
        if k in unique and any(unique[k][f] != row[f] for f in ('source','target')): raise ValueError(f'identity collision {k}')
        unique[k] = row
    loc = list(unique.values())
    for row in raw + loc:
        _validate_target(row['source'],row['target'],(row.get('asset',row.get('namespace','')),str(row.get('offset',row.get('key','')))))
    for name, data in [('raw',raw),('locres',loc),('unknown',unknown)]:
        (ROOT/f'work/v20-{name}-review.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
    print(f'RAW {len(raw)} entries/{len({r["asset"] for r in raw})} assets; LOCRES {len(loc)}; UNKNOWN {len(unknown)}')
    for kind in ('native','bytecode','property'):
        values = sorted({r['source'] for r in unknown if r['kind']==kind})
        print(f'UNKNOWN {kind}: {len(values)} unique')
        if kind != 'property':
            for source in values: print(repr(source))
    dataassets=json.loads((ROOT/'work/v20-dataasset-inventory.json').read_text(encoding='utf8'))
    missing = sorted({r['source'] for r in dataassets if r['source'] not in targets})
    print('MISSING DATAASSETS', missing)


if __name__ == '__main__': main()
