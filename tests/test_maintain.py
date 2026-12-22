import json
from pathlib import Path
import struct
import sys

import pytest


@pytest.fixture
def maintenance(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / 'scripts'))
    import maintain
    return maintain


def test_only_translation_may_change(maintenance):
    row = dict(asset='ST_UI', key='UPGRADE', source='UPGRADE', target='舰船升级')
    digest = maintenance.identity_hash([row])
    assert digest == maintenance.identity_hash([dict(row, target='升级舰船')])
    for field in ('asset', 'source', 'key'):
        assert digest != maintenance.identity_hash([{**row, field: 'changed'}])


def test_upstream_skill_binding(maintenance):
    call = bytes.fromhex('68d5ffffff42010000003c00000000000000acffffff000100000017000000000000000500000021')
    data = call + struct.pack('<iiB', 0, 0, 0x16)
    maintenance.verify_skill_call(data, [maintenance.TABLE])
    with pytest.raises(ValueError):
        maintenance.verify_skill_call(data, ['None'])
    with pytest.raises(ValueError):
        maintenance.verify_skill_call(data + data, [maintenance.TABLE])


def test_current_ui_coverage(maintenance):
    meta, catalog = maintenance.check()
    assert meta['build'].split('@')[0] == maintenance.VERSION
    loc = {(r['namespace'], r['key']): r for r in catalog['locres']}
    assert len(loc) == len(catalog['locres'])
    for key in [('ShipHangar', 'Ship'), ('HangarWeaponHoverCard', 'GamepadFullStatsCueFmt'),
                ('SpaceHUD', 'DetailedThreat'), ('SpaceGeneralSettings', 'PointsOfInterestTip'),
                ('InputSettings', 'CaptureFeedbackPSHeader'), ('SkillTrees', 'Category.PassiveBonus')]:
        assert loc[key]['target'] != loc[key]['source']
    assert loc['ShipHangar', 'Ship']['source'] == 'Ship overview'
    values = {r['key']: r['target'] for r in catalog['stringtable'] if r['asset'].endswith('/ST_UI.uexp')}
    assert values['MainMenu.Play.Label'] == values['MainMenu.Play.Accessible']
    assert values['Shop.Title.MerchantBeacon'] == loc['ShopWidget', 'MerchantBeaconTitle']['target']
    assert values['UPGRADE'] == '舰船升级'
    assert not set(values).intersection(maintenance.COMPAT)


def test_locale_is_independent_and_starts_in_english(maintenance, tmp_path, monkeypatch):
    monkeypatch.setattr(maintenance, 'LOCALES', tmp_path)
    maintenance.init_locale('fr')
    path = tmp_path / 'fr'
    _, rows = maintenance.check('fr')
    assert all(r['target'] == r['source'].replace('→', '->').replace('↓', '-')
               for group in rows.values() for r in group)
    assert maintenance.additions('fr')[maintenance.UI_TABLE]['DroneBay.Category'] == 'All Drone Bays'
    assert maintenance.additions('zh-CN')[maintenance.UI_TABLE]['DroneBay.Category'] == '所有无人机舱'
    with pytest.raises(FileExistsError):
        maintenance.init_locale('fr')
    maintenance.save(path / 'compat.json', {})
    with pytest.raises(ValueError, match='compatibility'):
        maintenance.check('fr')


@pytest.mark.parametrize('bad', ['../fr', 'fr/CA', 'zh-CN', 'con', 'FR', ''])
def test_init_rejects_unsafe_or_default_locale(maintenance, bad):
    with pytest.raises(ValueError):
        maintenance.init_locale(bad)


def test_english_fallback_is_opt_in(maintenance, tmp_path):
    from apply_locres_mappings import _load_mappings
    path = tmp_path / 'test.json'
    row = dict(namespace='UI', key='Map', source='Map', target='Map')
    maintenance.save(path, [row])
    with pytest.raises(ValueError, match='identity translation'):
        _load_mappings(path)
    assert _load_mappings(path, allow_fallback=True) == [row]


def test_bad_format_rejected(maintenance, tmp_path, monkeypatch):
    row = dict(asset='ST_UI', key='warp', source='Warp to {0}', target='跃迁至')
    monkeypatch.setattr(maintenance, 'CATALOG', tmp_path)
    maintenance.save(tmp_path / 'baseline.json', {
        'identityHashes': {'stringtable': maintenance.identity_hash([row])}})
    (tmp_path / 'stringtable.jsonl').write_text(json.dumps(row), encoding='utf-8')
    with pytest.raises(ValueError, match='brace'):
        maintenance.check()


def test_diff_reports_changed_source_and_ambiguous_service_id(maintenance, tmp_path):
    legacy = tmp_path / 'legacy-all'
    legacy.mkdir()
    row = dict(asset='menu.uexp', source='Standard', target='标准', offset=4,
               ordinal=0, occurrences=2)
    label = struct.pack('<i', 9) + b'Standard\0'
    (legacy / row['asset']).write_bytes(label)
    (legacy / 'ST_Unrecognized.uexp').write_bytes(b'')
    old = dict(asset='ST_UI.uexp', key='A', source='Old', target='旧')
    (tmp_path / 'stringtables.jsonl').write_text(json.dumps(dict(old, source='New')), encoding='utf-8')
    maintenance.save(tmp_path / 'baseline.json', {'build': 'test'})
    catalog = dict(stringtable=[old], raw=[row], locres=[])
    maintenance.compare(tmp_path, catalog)
    review = maintenance.load(tmp_path / 'table-review.json')
    assert review['newOrChanged'][0]['source'] == 'New'
    assert review['removedOrChanged'] == [old]
    assert review['unrecognizedPaths'] == ['ST_Unrecognized.uexp']
    assert maintenance.load(tmp_path / 'raw-review.json')[0]['currentOffsets'] == [4]
    assert not maintenance.load(tmp_path / 'raw-candidates.json')
    (legacy / row['asset']).write_bytes(b'new' + label * 2)
    maintenance.compare(tmp_path, catalog)
    assert maintenance.load(tmp_path / 'raw-candidates.json') == [dict(row, offset=7)]
    assert not maintenance.load(tmp_path / 'raw-review.json')
