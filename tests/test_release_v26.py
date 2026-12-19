import json
import unittest
from pathlib import Path

from scripts.skill_category_v26 import CALL, ARG, TABLE, check_call
from scripts.sync_version_mappings import _validate_target

CATALOG = Path(__file__).resolve().parents[1] / 'translations/0.5.0-native'


class HotfixTests(unittest.TestCase):
    def test_skill_argument_guard(self):
        data = bytes(ARG - len(CALL)) + CALL + bytes(8) + b'\x16'
        check_call(data, ['None'], 'None')
        with self.assertRaises(ValueError):
            check_call(data, ['None'], TABLE)
        with self.assertRaises(ValueError):
            check_call(data[:-1] + b'\0', [TABLE], TABLE)

    def test_native_formats(self):
        for path in CATALOG.glob('*.json'):
            data = json.loads(path.read_text(encoding='utf-8'))
            rows = data.items() if isinstance(data, dict) else [(r['source'], r['target']) for r in data]
            for s, t in rows:
                _validate_target(s, t, s)
                self.assertEqual(s.count('|plural('), t.count('|plural('))

    def test_shared_branch_labels(self):
        rows = json.loads((CATALOG / 'branches.json').read_text(encoding='utf-8'))
        translated = {(r['namespace'], r['key']): r['target'] for r in rows}
        self.assertEqual(len(translated), len(rows))
        self.assertEqual(translated['SharedEnhancement', 'Projectile'], '投射物')
        self.assertEqual(translated['ObjectiveTracker', 'Hull'], '船体')
        self.assertEqual(translated['SkillTree', 'Requires'], '前置技能')
        self.assertEqual(translated['SpireMapUIScene', 'WarpButtonFormat'], '跃迁至{Destination}')
