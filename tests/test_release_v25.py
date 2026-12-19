import unittest

from scripts.release_v25 import V25, check_collisions, extra_properties, overrides, shop_conflicts
from scripts.raw_fstring import encode_serialized_value


class ReleaseTests(unittest.TestCase):
    def test_no_service_id_or_lookup_key_as_invariant(self):
        string = encode_serialized_value('Endless', 'utf-8')
        field = b'\x02\0\0\0\xff\x01\0\0\0' + string
        self.assertEqual([(k, v.text) for k, v in extra_properties(field + string)], [(None, 'Endless')])
        self.assertFalse(list(extra_properties(b'\x0b' + bytes(8) + string)))
        self.assertFalse(list(extra_properties(field[:-1])))

    def test_empty_namespace_with_key(self):
        field = bytes(5) + b'\x01\0\0\0\0' + encode_serialized_value('TXT_TimeLabel', 'utf-8')
        data = field + encode_serialized_value('Time:', 'utf-16-le')
        self.assertEqual([(k, v.text) for k, v in extra_properties(data)], [('TXT_TimeLabel', 'Time:')])

    def test_collision_requires_exact_current_property_evidence(self):
        records = [dict(namespace='', key='k', source=s, occurrences=[dict(kind='property', offset=i)])
                   for i, s in enumerate(['a', 'b'])]
        self.assertEqual(len(check_collisions(records, records)), 1)
        with self.assertRaises(ValueError):
            check_collisions(records, [])
        records[0]['occurrences'][0]['kind'] = 'textconst'
        with self.assertRaises(ValueError):
            check_collisions(records, records)

    def test_reviewed_catalogs(self):
        self.assertEqual(overrides()['Highscore Leaderboard'], '高分排行榜')
        self.assertEqual(V25.artifact.name, 'StarBornZH-0.5.0-Translation-v25')

    def test_reject_new_shop_collision(self):
        with self.assertRaises(ValueError):
            shop_conflicts([], [dict(key='unrecognized')])
