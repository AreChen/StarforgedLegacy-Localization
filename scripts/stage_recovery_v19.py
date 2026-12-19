"""Stage the 0.3.2 font/leaderboard repair; never write to the game directory.

Use freshly extracted original Leaderboard assets in work/v19-original-leaderboard.
Only reviewed display-string ranges may differ from that original export.
All nine game font faces use the unmodified, cooked DroidSansFallback payload.
"""

from __future__ import annotations

import hashlib
import io
import json
import shutil
from pathlib import Path

from fontTools.ttLib import TTFont

from raw_fstring import apply_mappings, encode_serialized_value, read_serialized_value
from verify_legacy_candidate import verify


ROOT = Path(__file__).resolve().parents[1]
ASSET = Path('Untitled_Space_Game/Content/SpaceGame/Blueprints/UI_V2/Leaderboard/WBP_Top_Leaderboard.uexp')
FONT_DIR = Path('Untitled_Space_Game/Content/SpaceGame/Blueprints/UI/Fonts')
DONOR_SHA256 = '4272f53593fc9ad959a9b072ee993b063d72779dfa56cb320c5d649f27b2abf0'
QUERY_IDS = ((2424, 'Standard'), (2461, 'Endless'), (2542, 'CombatCircuit'))


def stage() -> None:
    original = ROOT / 'work/v19-original-leaderboard'
    base = ROOT / 'work/starforged-0.3.2/legacy-candidate-with-font-v16'
    candidate = ROOT / 'work/v19-candidate'
    pak = ROOT / 'work/v19-pak-input'
    patched = ROOT / 'work/v19-leaderboard-patched'
    mapping = ROOT / 'translations/raw-leaderboard-display-v19.json'
    for path in (candidate, pak, patched):
        if path.exists():
            raise ValueError(f'Refusing to overwrite staging directory: {path}')

    data = (original / ASSET).read_bytes()
    rows = json.loads(mapping.read_text(encoding='utf-8'))
    spans = []
    for row in rows:
        if row['asset'] != ASSET.as_posix():
            raise ValueError('Unexpected asset in leaderboard display mapping')
        value = read_serialized_value(data, row['offset'])
        if value.text != row['source']:
            raise ValueError('Original leaderboard version/source mismatch')
        spans.append((value.start - 4, value.end,
                      encode_serialized_value(row['target'], value.encoding)))
    for offset, expected in QUERY_IDS:
        value = read_serialized_value(data, offset)
        if value.text != expected:
            raise ValueError(f'Original leaderboard ID mismatch: {expected}')
        if any(a < value.end and b > value.start - 4 for a, b, _ in spans):
            raise ValueError(f'Display mapping would overwrite query ID: {expected}')

    apply_mappings(original, mapping, patched)
    result = (patched / ASSET).read_bytes()
    # Removing only reviewed edits from both exports must leave identical bytes.
    source_cursor = result_cursor = 0
    for start, end, replacement in sorted(spans):
        untouched_size = start - source_cursor
        if data[source_cursor:start] != result[result_cursor:result_cursor + untouched_size]:
            raise ValueError('Non-display leaderboard data changed')
        result_cursor += untouched_size
        if result[result_cursor:result_cursor + len(replacement)] != replacement:
            raise ValueError('Display replacement read-back mismatch')
        result_cursor += len(replacement)
        source_cursor = end
    if data[source_cursor:] != result[result_cursor:]:
        raise ValueError('Leaderboard tail changed')
    for offset, expected in QUERY_IDS:
        shift = sum(len(replacement) - (end - start)
                    for start, end, replacement in spans if end <= offset - 4)
        if read_serialized_value(result, offset + shift).text != expected:
            raise ValueError(f'Query ID read-back mismatch: {expected}')

    shutil.copytree(base, candidate)
    for suffix in ('.uasset', '.uexp'):
        relative = ASSET.with_suffix(suffix)
        shutil.copy2(patched / relative, candidate / relative)
    shutil.copytree(ROOT / 'work/starforged-0.3.2/font-pak-v16-input', pak)
    donor = ROOT / 'work/font-probe/Untitled_Space_Game-Windows/Engine/Content/EngineFonts/Faces/DroidSansFallback.ufont'
    font_data = donor.read_bytes()
    if hashlib.sha256(font_data).hexdigest() != DONOR_SHA256:
        raise ValueError('Unexpected cooked CJK font donor')
    font = TTFont(io.BytesIO(font_data[4:]), lazy=True)
    cmap = font.getBestCmap()
    probe = '剩余防守扇区可选货物打捞收集奖励中量信用点标准经验目标破碎边陲最高分排行榜'
    if any(ord(c) not in cmap for c in probe):
        raise ValueError('CJK donor cannot render regression probe')
    if int.from_bytes(font_data[:4], 'little') != len(font_data) - 8:
        raise ValueError('Cooked font wrapper mismatch')
    # Whole cooked payload copy retains its Unreal-specific trailer unchanged.
    fonts = list((pak / FONT_DIR / 'Rajdhani').glob('*.ufont'))
    if len(fonts) != 5:
        raise ValueError('Expected five Rajdhani font faces')
    fonts += [pak / FONT_DIR / f'forgotten_futurist_{style}.ufont'
              for style in ('rg', 'rg_it', 'bd', 'bd_it')]
    for path in fonts:
        shutil.copy2(donor, path)
        if path.read_bytes() != font_data:
            raise ValueError(f'Font payload mismatch: {path}')
    verify(candidate, ROOT / 'work/v19-legacy-verification.json', 273)
    print('VERIFIED leaderboard: 7 display edits; Standard/Endless/CombatCircuit IDs preserved')
    print('VERIFIED fonts: 9 byte-identical original cooked CJK payloads; regression glyph coverage passed')
    print(f'PAK_INPUT {pak}')
    print(f'IOSTORE_INPUT {candidate}')


if __name__ == '__main__':
    stage()
