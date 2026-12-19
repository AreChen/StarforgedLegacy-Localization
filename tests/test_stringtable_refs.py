import json
import struct
import unittest
from pathlib import Path

from scripts.audit_stringtable_refs import scan_refs
from scripts.raw_fstring import encode_serialized_value

TABLE = '/Game/SpaceGame/StringTables/ST_UI.ST_UI'


class StringTableReferenceTests(unittest.TestCase):
    def record(self, key, index=1, number=0):
        return b'\x00' * 4 + b'\x0b' + struct.pack('<ii', index, number) + encode_serialized_value(key, 'utf-8')

    def test_original_key(self):
        refs = scan_refs(self.record('UPGRADE'), ['None', TABLE])
        self.assertEqual(refs, [dict(offset=17, table=TABLE, key='UPGRADE')])

    def test_codex_reference_outside_stringtables(self):
        codex = '/Game/SpaceGame/DataTables/Codex/ST_Codex_Enemies.ST_Codex_Enemies'
        self.assertEqual(scan_refs(self.record('Enemy'), ['None', codex])[0]['key'], 'Enemy')
        self.assertEqual(scan_refs(self.record('Enemy'), ['None', codex.replace('Enemies', 'Other')]), [])

    def test_translated_key_detected_not_treated_as_display(self):
        self.assertEqual(scan_refs(self.record('升级'), ['None', TABLE])[0]['key'], '升级')

    def test_name_map_index_not_hardcoded(self):
        self.assertEqual(scan_refs(self.record('UPGRADE', 2), ['None', 'Text', TABLE])[0]['key'], 'UPGRADE')

    def test_non_table_and_invalid_names_ignored(self):
        self.assertEqual(scan_refs(self.record('UPGRADE'), ['None', 'Text']), [])
        self.assertEqual(scan_refs(self.record('UPGRADE', 99), ['None', TABLE]), [])
        self.assertEqual(scan_refs(self.record('UPGRADE', number=1), ['None', TABLE]), [])

    def test_truncated_string_ignored(self):
        self.assertEqual(scan_refs(self.record('UPGRADE')[:-1], ['None', TABLE]), [])

    def test_old_mapping_cannot_retranslate_upgrade_key(self):
        root = Path(__file__).resolve().parents[1]
        for name in ('raw-0.3.2-ui.json', 'raw-0.3.2-ui-all.json'):
            rows = json.loads((root / 'translations' / name).read_text(encoding='utf8'))
            self.assertFalse(any(r['source'] == 'UPGRADE' and 'WBP_UI_Upgrade_Select' in r['asset'] for r in rows))


if __name__ == '__main__':
    unittest.main()
