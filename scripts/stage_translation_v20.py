"""Reproducibly stage v20 on the user-confirmed v19 font/leaderboard baseline."""
import hashlib
import json
import shutil
from pathlib import Path
from pylocres import LocresFile
from apply_locres_mappings import apply, source_hash
from raw_fstring import apply_mappings
from verify_legacy_candidate import verify

ROOT = Path(__file__).resolve().parents[1]


def stage():
    base = ROOT/'work/v19-candidate'
    candidate = ROOT/'work/v20-candidate'
    pak = ROOT/'work/v20-pak-input'
    patch_input = ROOT/'work/v20-raw-input'
    patched = ROOT/'work/v20-raw-patched'
    for path in (candidate,pak,patch_input,patched):
        if path.exists(): raise ValueError(f'Refusing to overwrite staging: {path}')
    raw=json.loads((ROOT/'work/v20-raw-review.json').read_text(encoding='utf8'))
    loc=json.loads((ROOT/'work/v20-locres-review.json').read_text(encoding='utf8'))
    origins={'v19':base,'dataassets':ROOT/'work/v20-original-dataassets',
             'blueprints':ROOT/'work/v20-original-blueprints',
             'datatables':ROOT/'work/starforged-0.3.2/legacy-datatables'}
    for row in raw:
        relative=Path(row['asset'])
        for suffix in ('.uasset','.uexp','.ubulk','.uptnl'):
            source=origins[row['basis']]/relative.with_suffix(suffix)
            if source.exists():
                dest=patch_input/relative.with_suffix(suffix)
                dest.parent.mkdir(parents=True,exist_ok=True)
                if dest.exists() and dest.read_bytes()!=source.read_bytes(): raise ValueError('Conflicting patch basis')
                shutil.copy2(source,dest)
    shutil.copy2(base/'scriptobjects.bin',patch_input/'scriptobjects.bin')
    mapping=ROOT/'translations/raw-display-v20.json'
    mapping.write_text(json.dumps(raw,ensure_ascii=False,indent=2),encoding='utf8')
    apply_mappings(patch_input,mapping,patched)
    shutil.copytree(base,candidate)
    shutil.copytree(patched,candidate,dirs_exist_ok=True)
    shutil.copytree(ROOT/'work/v19-pak-input',pak)

    original_locres=ROOT/'work/font-probe/Untitled_Space_Game-Windows/Engine/Content/Localization/Engine/en/Engine.locres'
    reference=LocresFile(); reference.read(original_locres)
    # Broad independent reference check, not a writer/reader self-consistency test.
    hash_checks=sum(e.hash==source_hash(e.translation) for n in reference.namespaces.values() for e in n.entrys.values())
    if hash_checks<1000: raise ValueError(f'Too few source-CRC matches in shipped native English resource: {hash_checks}')
    for relative in ('Engine/Content/Localization/Engine/en/Engine.locres',
                     'Untitled_Space_Game/Content/Localization/Game/en/Game.locres'):
        entries=[dict(row,file=relative) for row in loc]
        mapping=ROOT/f'translations/locres-v20-{Path(relative).stem.lower()}.json'
        mapping.write_text(json.dumps(entries,ensure_ascii=False,indent=2),encoding='utf8')
        apply(original_locres,mapping,pak/relative)
        # Avoid stale locres duplicates in the to-zen source tree.
        if (candidate/relative).exists(): shutil.copy2(pak/relative,candidate/relative)
    fonts=list(pak.rglob('*.ufont'))
    if len(fonts)!=9: raise ValueError('Unexpected number of font faces')
    for font in fonts:
        if font.read_bytes()!=(ROOT/'work/v19-pak-input'/font.relative_to(pak)).read_bytes():
            raise ValueError('v19 font payload changed')
    leaderboard=Path('Untitled_Space_Game/Content/SpaceGame/Blueprints/UI_V2/Leaderboard/WBP_Top_Leaderboard.uexp')
    # No leaderboard asset edits are needed for this text pass.
    if (candidate/leaderboard).read_bytes()!=(base/leaderboard).read_bytes(): raise ValueError('Leaderboard regression')
    report=verify(candidate,ROOT/'work/v20-legacy-verification.json',None)
    summary=dict(raw_entries=len(raw),raw_assets=len({r['asset'] for r in raw}),
                 locres_entries=len(loc),original_source_crc_matches=hash_checks,
                 fonts_unchanged=len(fonts),leaderboard_unchanged=True,
                 candidate_assets=report['uasset_count'],candidate_exports=report['export_count'])
    (ROOT/'work/v20-staging-summary.json').write_text(json.dumps(summary,indent=2),encoding='utf8')
    print(json.dumps(summary))


if __name__=='__main__': stage()
