"""Stage and verify two Stasis tooltip fixes against the verified v21 baseline.

Local inputs must already exist. Actions: stage; build_overlay separately;
prepare-roundtrip; retoc to-legacy separately; verify. Never writes live files.
"""
import argparse
import hashlib
import json
import shutil
from pathlib import Path

from merge_stringtable_mappings import _validate_target
from release_v21 import check_refs
from richtext import validate_richtext
from stringtable import apply_mappings, parse_string_table
from verify_legacy_candidate import verify

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'work/v21-candidate'
STAGE = ROOT / 'work/v22-candidate'
PACKAGE = ROOT / 'work/package-v22'
ASSET = Path('Untitled_Space_Game/Content/SpaceGame/StringTables/ST_Augments.uexp')
MAPPING = ROOT / 'translations/stringtable-richtext-v22.json'
OUTPUT = ROOT / 'artifacts/StarBornZH-0.3.2-Translation-v22.utoc'


def entries(root):
    return {e.key: e.value for e in parse_string_table((root / ASSET).read_bytes()).entries}


def check_tooltips(root):
    rows = json.loads(MAPPING.read_text(encoding='utf8'))
    original = entries(ROOT / 'work/starforged-0.3.2/legacy-stringtables')
    baseline = entries(BASE)
    current = entries(root)
    expected = dict(baseline)
    for row in rows:
        if original[row['key']] != row['source'] or baseline[row['key']] != row['baseline_source']:
            raise ValueError(f'Original/baseline source mismatch: {row["key"]}')
        _validate_target(row['source'], row['target'], row['key'])
        expected[row['key']] = row['target']
        for first, second in (('65%', '50%'), ('27.5%', '34m'), ('0%', '0m'), ('100%', '120m')):
            formatted = current[row['key']].replace('{1}', f'<UPG>{first}</>').replace('{2}', f'<UPG>{second}</>')
            validate_richtext(formatted)
    if current != expected:
        raise ValueError('Unexpected StringTable key/value changes')
    return rows


def stage():
    patched = ROOT / 'work/v22-tooltip-patched'
    if STAGE.exists() or patched.exists():
        raise FileExistsError('v22 staging already exists')
    rows = json.loads(MAPPING.read_text(encoding='utf8'))
    original = entries(ROOT / 'work/starforged-0.3.2/legacy-stringtables')
    patch = []
    for row in rows:
        if original[row['key']] != row['source']:
            raise ValueError('Original source mismatch')
        _validate_target(row['source'], row['target'], row['key'])
        patch.append(dict(asset=row['asset'], key=row['key'], source=row['baseline_source'], target=row['target']))
    mapping = ROOT / 'work/v22-tooltip-patch.json'
    mapping.write_text(json.dumps(patch, ensure_ascii=False, indent=2), encoding='utf8')
    apply_mappings(BASE, mapping, patched)
    shutil.copytree(BASE, STAGE)
    shutil.copytree(patched, STAGE, dirs_exist_ok=True)
    check_tooltips(STAGE)
    check_refs(STAGE)  # Preserve v21's fixed header and exact original-only exception.
    verify(STAGE, ROOT / 'work/v22-legacy-verification.json', 467)


def prepare_roundtrip():
    source = ROOT / 'work/v22-roundtrip-source'
    if source.exists() or PACKAGE.exists():
        raise FileExistsError('v22 packaging already exists')
    source.mkdir()
    PACKAGE.mkdir()
    for suffix in ('.utoc', '.ucas', '.pak'):
        name = 'Untitled_Space_Game-Windows_P' + suffix
        path = ROOT / 'work/package-v21' / name if suffix == '.pak' else OUTPUT.with_suffix(suffix)
        shutil.copy2(path, PACKAGE / name)
        shutil.copy2(path, source / name)
    for suffix in ('.utoc', '.ucas'):
        name = 'global' + suffix
        shutil.copy2(ROOT / 'work/starforged-0.3.2/source-paks' / name, source / name)


def verify_release():
    unpack = ROOT / 'work/v22-roundtrip'
    verify(unpack, ROOT / 'work/v22-roundtrip-verification.json', 467)
    files = list(STAGE.rglob('*.uexp'))
    if {p.relative_to(STAGE) for p in files} != {p.relative_to(unpack) for p in unpack.rglob('*.uexp')}:
        raise ValueError('Roundtrip asset list differs')
    for path in files:
        if path.read_bytes() != (unpack / path.relative_to(STAGE)).read_bytes():
            raise ValueError(f'Roundtrip export changed: {path}')
    changed = [p.relative_to(STAGE).as_posix() for p in STAGE.rglob('*') if p.is_file()
               and p.read_bytes() != (BASE / p.relative_to(STAGE)).read_bytes()]
    if set(changed) != {ASSET.as_posix(), ASSET.with_suffix('.uasset').as_posix()}:
        raise ValueError(f'Unexpected changed files: {changed}')
    rows = check_tooltips(unpack)
    refs = check_refs(unpack)
    pak_name = 'Untitled_Space_Game-Windows_P.pak'
    if (PACKAGE / pak_name).read_bytes() != (ROOT / 'work/package-v21' / pak_name).read_bytes():
        raise ValueError('Font/localization PAK changed')
    proof = json.loads((ROOT / 'work/v21-final-verification.json').read_text(encoding='utf8'))
    if proof['font_faces_unchanged'] != 9 or not proof['pak_identical_to_v20']:
        raise ValueError('Invalid prior font verification')
    summary = dict(export_roundtrips=len(files), references=refs['references'],
                   resolved_references=refs['references'] - len(refs['unresolved']),
                   changed_files=changed, tooltip_keys=[r['key'] for r in rows],
                   font_faces_unchanged=9, pak_identical_to_v21=True, runtime_verified=False,
                   files={p.name: hashlib.sha256(p.read_bytes()).hexdigest().upper() for p in PACKAGE.iterdir()})
    (ROOT / 'work/v22-final-verification.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf8')
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['stage', 'prepare-roundtrip', 'verify'])
    args = parser.parse_args()
    {'stage': stage, 'prepare-roundtrip': prepare_roundtrip, 'verify': verify_release}[args.action]()
