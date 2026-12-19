import json
import tempfile
import unittest
from pathlib import Path

from scripts.richtext import validate_richtext
from scripts.merge_stringtable_mappings import _validate_target as validate_merge
from scripts.sync_version_mappings import _reconcile_target, _validate_target, sync_stringtable

ROOT = Path(__file__).resolve().parents[1]


class RichTextTests(unittest.TestCase):
    def rows(self):
        return json.loads((ROOT / 'translations/stringtable-richtext-v22.json').read_text(encoding='utf8'))

    def test_self_closing_icons_and_closed_styles(self):
        validate_richtext('<img id="Slow"/> <Slow>减速</>，概率 <UPG>65%</>')

    def test_orphan_close_rejected(self):
        with self.assertRaisesRegex(ValueError, 'orphan'):
            validate_richtext('<Slow></></>文字<Armor>')

    def test_unclosed_style_rejected(self):
        with self.assertRaisesRegex(ValueError, 'unclosed'):
            validate_richtext('<Armor>破甲')

    def test_nested_dynamic_style_rejected(self):
        with self.assertRaisesRegex(ValueError, 'nested'):
            validate_richtext('<Armor>文字 <UPG>65%</></>')

    def test_changed_tags_require_review_even_with_reconciliation(self):
        with self.assertRaisesRegex(ValueError, 'explicit reviewed override'):
            _reconcile_target('Slow {1}', '<Slow>Slow</> {1}', '减速 {1}')

    def test_unchanged_tags_keep_reviewed_positions(self):
        self.assertEqual(_reconcile_target('<Slow>Slow</> {1}', '<Slow>Slow</> {2}',
                                          '<Slow>减速</> {1}'), '<Slow>减速</> {2}')

    def test_both_validation_paths_reject_actual_v21_bug(self):
        for row in self.rows():
            for validate in (validate_merge, _validate_target):
                with self.assertRaisesRegex(ValueError, 'orphan'):
                    validate(row['source'], row['baseline_source'], row['key'])

    def test_repaired_templates_with_dynamic_values(self):
        for row in self.rows():
            validate_merge(row['source'], row['target'], row['key'])
            for chance in ('0%', '27.5%', '65%', '100%'):
                for amount in ('50%', '34m', '121.87%'):
                    rendered = row['target'].replace('{1}', f'<UPG>{chance}</>').replace('{2}', f'<UPG>{amount}</>')
                    validate_richtext(rendered)
                    self.assertIn(chance, rendered)
                    self.assertIn(amount, rendered)

    def test_version_override_matches_patch_and_is_consumed(self):
        rows = self.rows()
        overrides = ROOT / 'translations/richtext-overrides-v22.json'
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            original = root / 'old.json'
            inventory = root / 'inventory.json'
            output = root / 'result.json'
            original.write_text('[]', encoding='utf8')
            inventory.write_text(json.dumps([{k: r[k] for k in ('asset', 'key', 'source')} for r in rows]), encoding='utf8')
            self.assertEqual(sync_stringtable(original, inventory, [overrides], output, False), 2)
            actual = json.loads(output.read_text(encoding='utf8'))
            self.assertEqual([r['target'] for r in actual], [r['target'] for r in rows])
