import struct
import unittest

from scripts.inventory_ftext_identities import named_properties
from scripts.raw_fstring import encode_serialized_value


def fstring(value):
    return encode_serialized_value(value, 'utf-8')


class NamedPropertyTests(unittest.TestCase):
    def test_named_presentation_identity_and_exact_source_offset(self):
        data = struct.pack('<Ib', 0, 0) + fstring('DroneStatPresentation') + fstring('DroneCountMax_Name')
        offset = len(data) + 4
        data += fstring('Capacity Limit')
        self.assertEqual(list(named_properties(data)), [('DroneStatPresentation', 'DroneCountMax_Name', 'Capacity Limit', offset)])

    def test_utf16_source_is_supported(self):
        data = struct.pack('<Ib', 0, 0) + fstring('Display') + fstring('Title') + fstring('容量上限')
        self.assertEqual(list(named_properties(data))[0][2], '容量上限')

    def test_bare_strings_and_stringtable_history_are_not_localized_properties(self):
        fields = fstring('Display') + fstring('Title') + fstring('Capacity Limit')
        self.assertEqual(list(named_properties(fields)), [])
        self.assertEqual(list(named_properties(struct.pack('<Ib', 0, 11) + fields)), [])

    def test_guid_keys_are_left_to_the_existing_guid_scanner(self):
        data = struct.pack('<Ib', 0, 0) + fstring('Display') + fstring('A' * 32) + fstring('Capacity Limit')
        self.assertEqual(list(named_properties(data)), [])


if __name__ == '__main__':
    unittest.main()
