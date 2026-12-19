"""Stage/verify the narrow upgrade-title key repair on verified v20 outputs.

Run stage, build_overlay, prepare-roundtrip, retoc to-legacy, then verify.
No live game writes. All generated directories must be fresh.
"""
import argparse
import hashlib
import json
import shutil
from pathlib import Path

from audit_stringtable_refs import audit, read_names, scan_refs
from raw_fstring import apply_mappings
from stringtable import parse_string_table
from verify_legacy_candidate import verify

ROOT = Path(__file__).resolve().parents[1]
WIDGET = Path('Untitled_Space_Game/Content/SpaceGame/Blueprints/UI_V2/Upgrade_Select/WBP_UI_Upgrade_Select.uexp')
BASE = ROOT / 'work/v20-candidate'
STAGE = ROOT / 'work/v21-candidate'
OUTPUT = ROOT / 'artifacts/StarBornZH-0.3.2-Translation-v21.utoc'
PACKAGE = ROOT / 'work/package-v21'
TABLES = ROOT / 'work/starforged-0.3.2/legacy-stringtables'


def check_refs(root):
    report = audit(root, TABLES)
    # This one missing reference is present in the original 0.3.2 game too.
    known_asset = 'Untitled_Space_Game/Content/SpaceGame/DataTables/Gameplay/DT_BuffUIData.uexp'
    known_key = 'MapModifier.EngineFailure.Description'
    original = ROOT / 'work/starforged-0.3.2/legacy-datatables' / known_asset
    data = original.read_bytes()
    original_refs = scan_refs(data, read_names(original.with_suffix('.uasset'), len(data)))
    expected = [r for r in original_refs if r['key'] == known_key]
    assert len(expected) == 1
    original_table = TABLES / 'Untitled_Space_Game/Content/SpaceGame/StringTables/ST_EffectInfo.uexp'
    assert known_key not in {e.key for e in parse_string_table(original_table.read_bytes()).entries}
    assert len(report['unresolved']) == 1, report['unresolved']
    issue = report['unresolved'][0]
    assert issue['asset'] == known_asset and issue['key'] == known_key
    assert issue['table'] == expected[0]['table'] and issue['status'] == 'missing-key'
    title = [r for r in report['entries'] if r['asset'] == WIDGET.as_posix() and r['key'] == 'UPGRADE']
    assert len(title) == 1 and title[0]['value'] == '舰船升级', title
    return report


def stage():
    patched = ROOT / 'work/v21-key-patched'
    if STAGE.exists() or patched.exists():
        raise FileExistsError('v21 staging already exists')
    source = ROOT / 'work/v20-original-blueprints' / WIDGET
    original = source.read_bytes()
    assert any(r['key'] == 'UPGRADE' for r in scan_refs(original, read_names(source.with_suffix('.uasset'), len(original))))
    apply_mappings(BASE, ROOT / 'translations/raw-upgrade-key-v21.json', patched)
    shutil.copytree(BASE, STAGE)
    shutil.copytree(patched, STAGE, dirs_exist_ok=True)
    report = check_refs(STAGE)
    (ROOT / 'work/v21-stringtable-refs.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf8')
    verify(STAGE, ROOT / 'work/v21-legacy-verification.json', 467)
    print('Title resolved to 舰船升级; original-only missing reference documented.')


def prepare_roundtrip():
    source = ROOT / 'work/v21-roundtrip-source'
    if source.exists() or PACKAGE.exists():
        raise FileExistsError('v21 packaging already exists')
    source.mkdir()
    PACKAGE.mkdir()
    for suffix in ('.utoc', '.ucas', '.pak'):
        name = 'Untitled_Space_Game-Windows_P' + suffix
        # Retoc emits an EMPTY shell PAK. Reuse the fully verified v20 font+locres PAK.
        path = ROOT / 'work/package-v20' / name if suffix == '.pak' else OUTPUT.with_suffix(suffix)
        shutil.copy2(path, PACKAGE / name)
        shutil.copy2(path, source / name)
    for suffix in ('.utoc', '.ucas'):
        name = 'global' + suffix
        shutil.copy2(ROOT / 'work/starforged-0.3.2/source-paks' / name, source / name)


def verify_release():
    unpack = ROOT / 'work/v21-roundtrip'
    verify(unpack, ROOT / 'work/v21-roundtrip-verification.json', 467)
    files = list(STAGE.rglob('*.uexp'))
    assert len(files) == 467
    assert {p.relative_to(STAGE) for p in files} == {p.relative_to(unpack) for p in unpack.rglob('*.uexp')}
    for path in files:
        assert path.read_bytes() == (unpack / path.relative_to(STAGE)).read_bytes(), path
    changed = [p.relative_to(STAGE).as_posix() for p in STAGE.rglob('*') if p.is_file()
               and p.read_bytes() != (BASE / p.relative_to(STAGE)).read_bytes()]
    assert set(changed) == {WIDGET.as_posix(), WIDGET.with_suffix('.uasset').as_posix()}, changed
    refs = check_refs(unpack)
    pak_name = 'Untitled_Space_Game-Windows_P.pak'
    assert (PACKAGE / pak_name).read_bytes() == (ROOT / 'work/package-v20' / pak_name).read_bytes()
    proof = json.loads((ROOT / 'work/v20-final-verification.json').read_text(encoding='utf8'))
    assert proof['font_faces_unchanged'] == 9 and proof['pak_file_roundtrips'] == 13
    summary = dict(export_roundtrips=len(files), references=refs['references'],
                   resolved_references=refs['references'] - len(refs['unresolved']),
                   inherited_original_missing_keys=refs['unresolved'], changed_files=changed,
                   font_faces_unchanged=9, pak_identical_to_v20=True, runtime_verified=False,
                   files={p.name: hashlib.sha256(p.read_bytes()).hexdigest().upper() for p in PACKAGE.iterdir()})
    (ROOT / 'work/v21-final-verification.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf8')
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['stage', 'prepare-roundtrip', 'verify'])
    args = parser.parse_args()
    {'stage': stage, 'prepare-roundtrip': prepare_roundtrip, 'verify': verify_release}[args.action]()
