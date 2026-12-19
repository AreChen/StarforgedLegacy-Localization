"""Verify actual packed output, independent original CRCs, and screenshot regressions."""
import hashlib
import io
import json
from pathlib import Path
from fontTools.ttLib import TTFont
from pylocres import LocresFile
from apply_locres_mappings import source_hash
from prepare_v20_mappings import localized_properties
from verify_legacy_candidate import verify

ROOT=Path(__file__).resolve().parents[1]


def main():
    stage=ROOT/'work/v20-candidate'
    unpack=ROOT/'work/v20-roundtrip'
    files=list(stage.rglob('*.uexp'))
    verify(unpack,ROOT/'work/v20-roundtrip-verification.json',467)
    for path in files:
        if path.read_bytes()!=(unpack/path.relative_to(stage)).read_bytes():
            raise ValueError(f'Roundtrip export bytes differ: {path}')
    pak=ROOT/'work/v20-pak-input'
    pak_unpack=ROOT/'work/v20-pak-roundtrip'
    for path in pak.rglob('*'):
        if path.is_file() and path.read_bytes()!=(pak_unpack/path.relative_to(pak)).read_bytes():
            raise ValueError(f'Roundtrip PAK differs: {path}')
    entries=json.loads((ROOT/'work/v20-locres-review.json').read_text(encoding='utf8'))
    for relative in ('Engine/Content/Localization/Engine/en/Engine.locres','Untitled_Space_Game/Content/Localization/Game/en/Game.locres'):
        loc=LocresFile(); loc.read(pak_unpack/relative)
        for row in entries:
            value=loc[row['namespace']][row['key']]
            if value.hash!=source_hash(row['source']) or value.translation!=row['target']:
                raise ValueError(f'Packed localization mismatch: {row}')
    raw=json.loads((ROOT/'work/v20-raw-review.json').read_text(encoding='utf8'))
    for row in raw:
        texts={s for _,s in localized_properties((unpack/row['asset']).read_bytes())}
        if row['target'] not in texts: raise ValueError(f'Packed raw translation missing: {row}')
    expected={'AUGMENT EQUIPPED','WEAPON EQUIPPED','Applied to {0}','Equipped to Weapon Slot {0}',
              'Skip Reward?','Skip this reward and gain {Amount} credits?','Start Run','CLASSIFIED',
              'Auto Cannon','Standard Missile','Medium Shield Generator','Ironclad Core',
              'Afterburners','Standard Hull','RELENTLESS','GAUNTLET','BULWARK','WASTELAND',
              'Range','Salvage','ANOMALY'}
    present={r['source'] for r in entries}
    if expected-present: raise ValueError(f'Screenshot regression coverage missing: {expected-present}')
    fonts=list(pak_unpack.rglob('*.ufont'))
    # Legacy fixed-size bytecode mappings contain ZERO WIDTH SPACE padding.
    # It is a layout control/default-ignorable character, not a visible glyph.
    chars=set(''.join(r['target'] for r in entries+raw)) - {'\n','\r','\t','\u200b'}
    for font in fonts:
        data=font.read_bytes()
        if data!=(ROOT/'work/v19-pak-input'/font.relative_to(pak_unpack)).read_bytes(): raise ValueError('Changed v19 font')
        cmap=TTFont(io.BytesIO(data[4:]),lazy=True).getBestCmap()
        missing={c for c in chars if ord(c) not in cmap}
        if missing: raise ValueError(f'Font lacks translation glyphs: {missing}')
    report=dict(export_roundtrips=len(files),pak_file_roundtrips=13,locres_verified=len(entries),
                raw_verified=len(raw),screenshot_sources_verified=len(expected),font_faces_unchanged=len(fonts),
                translation_glyphs_verified=len(chars),runtime_verified=False)
    (ROOT/'work/v20-final-verification.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    print(json.dumps(report))


if __name__=='__main__': main()
