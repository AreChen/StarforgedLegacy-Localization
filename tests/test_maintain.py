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
