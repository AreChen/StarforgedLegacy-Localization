import struct
import tempfile
import unittest
from pathlib import Path

from scripts.stringtable import _encode_string, append_entries, find_tables, parse_string_table


def serialize_utf8(value: str) -> bytes:
    raw = value.encode("utf-8")
    return struct.pack("<i", len(raw) + 1) + raw + b"\0"


class StringTableTests(unittest.TestCase):
    def test_legacy_alias_preserves_table_tail_and_rejects_duplicate(self):
        data = bytes(6) + serialize_utf8('ST_TextFormats') + struct.pack('<i', 1)
        data += serialize_utf8('Old') + serialize_utf8('Existing') + b'\0\0\0\0tail'
        patched = append_entries(data, {'DroneBay.Category': '所有无人机舱'})
        table = parse_string_table(patched)
        self.assertEqual([(e.key, e.value) for e in table.entries],
                         [('Old', 'Existing'), ('DroneBay.Category', '所有无人机舱')])
        self.assertEqual(patched[table.body_offset:], b'\0\0\0\0tail')
        with self.assertRaises(ValueError):
            append_entries(patched, {'DroneBay.Category': '重复'})

    def test_only_reviewed_codex_is_discovered_outside_normal_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'DataTables/Codex/ST_Codex_Enemies.uexp'
            path.parent.mkdir(parents=True)
            data = b"\x00\x01\x00\x00\x00\x00" + serialize_utf8('CodexEnemies') + struct.pack('<i', 1)
            data += serialize_utf8('Name') + serialize_utf8('Enemy')
            path.write_bytes(data)
            path.with_name('Other.uexp').write_bytes(data)
            self.assertEqual([p for p, _ in find_tables(Path(tmp))], [path])

    def test_reads_cooked_utf8_table_and_cjk(self) -> None:
        data = b"\x00\x01\x00\x00\x00\x00"
        data += serialize_utf8("ST_Test")
        data += struct.pack("<i", 2)
        data += serialize_utf8("Greeting") + serialize_utf8("Hello")
        data += serialize_utf8("Chinese") + serialize_utf8("中文")

        table = parse_string_table(data)

        self.assertEqual(table.table_name, "ST_Test")
        self.assertEqual([(entry.key, entry.value) for entry in table.entries], [
            ("Greeting", "Hello"),
            ("Chinese", "中文"),
        ])
        self.assertEqual(table.body_offset, len(data))

    def test_rejects_invalid_entry_count(self) -> None:
        data = b"\x00\x01\x00\x00\x00\x00" + serialize_utf8("ST_Test") + struct.pack("<i", -1)
        with self.assertRaises(ValueError):
            parse_string_table(data)

    def test_encoding_promotes_cjk_target_to_utf16(self) -> None:
        encoded = _encode_string("中文", "utf-8")
        self.assertEqual(struct.unpack_from("<i", encoded)[0], -3)
        self.assertEqual(encoded[4:], "中文".encode("utf-16-le") + b"\x00\x00")

    def test_encoding_keeps_ascii_target_narrow(self) -> None:
        encoded = _encode_string("Normal", "utf-8")
        self.assertEqual(struct.unpack_from("<i", encoded)[0], 7)
        self.assertEqual(encoded[4:], b"Normal\x00")

    def test_inventory_accepts_only_stringtable_paths(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            path = root / "Game" / "StringTables" / "ST_Test.uexp"
            path.parent.mkdir(parents=True)
            path.write_bytes(
                b"\x00\x01\x00\x00\x00\x00"
                + serialize_utf8("ST_Test")
                + struct.pack("<i", 1)
                + serialize_utf8("Key")
                + serialize_utf8("Value")
            )
            self.assertEqual(parse_string_table(path.read_bytes()).entries[0].value, "Value")


if __name__ == "__main__":
    unittest.main()
