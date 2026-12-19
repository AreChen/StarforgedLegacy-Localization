import unittest

from scripts.textconst import _encode_operand, _find_script_size_pair, parse_localized_textconst
from scripts.blueprint_bytecode import parse_blueprint_bytecode


class TextConstTests(unittest.TestCase):
    def test_parses_localized_textconst_operands(self) -> None:
        data = b"\x29\x01\x1fHello\x00\x1fKEY\x00\x1fNS\x00"
        parsed = parse_localized_textconst(data, 3, "Hello")
        self.assertEqual(parsed["key"], "KEY")
        self.assertEqual(parsed["namespace"], "NS")

    def test_promotes_cjk_to_unicode_string_const(self) -> None:
        encoded = _encode_operand("退出游戏")
        self.assertEqual(encoded[0], 0x34)
        self.assertEqual(encoded[1:], "退出游戏".encode("utf-16-le") + b"\x00\x00")

    def test_keeps_ascii_string_const(self) -> None:
        self.assertEqual(_encode_operand("Quit"), b"\x1fQuit\x00")

    def test_finds_struct_export_script_size_pair(self) -> None:
        data = bytearray(64)
        data[8:16] = (20).to_bytes(4, "little") + (32).to_bytes(4, "little")
        data[16] = 0x4C
        self.assertEqual(_find_script_size_pair(bytes(data), 0, 60, [(20, 24)]), (8, 20, 32))

    def test_accepts_computed_jump_script_entry(self) -> None:
        data = bytearray(64)
        data[8:16] = (20).to_bytes(4, "little") + (32).to_bytes(4, "little")
        data[16] = 0x4E
        self.assertEqual(_find_script_size_pair(bytes(data), 0, 60, [(20, 24)]), (8, 20, 32))

    def test_accepts_let_bool_script_entry(self) -> None:
        data = bytearray(64)
        data[8:16] = (20).to_bytes(4, "little") + (32).to_bytes(4, "little")
        data[16] = 0x14
        self.assertEqual(_find_script_size_pair(bytes(data), 0, 60, [(20, 24)]), (8, 20, 32))

    def test_finds_script_size_pair_relative_to_unaligned_export(self) -> None:
        data = bytearray(64)
        data[10:18] = (20).to_bytes(4, "little") + (32).to_bytes(4, "little")
        data[18] = 0x4C
        self.assertEqual(_find_script_size_pair(bytes(data), 1, 60, [(20, 24)]), (10, 20, 32))

    def test_prefers_cooked_script_entry_over_property_integer_pattern(self) -> None:
        data = bytearray(128)
        data[4:12] = (1).to_bytes(4, "little") + (70).to_bytes(4, "little")
        data[12] = 0x00
        data[21:29] = (2).to_bytes(4, "little") + (50).to_bytes(4, "little")
        data[29] = 0x4C
        self.assertEqual(_find_script_size_pair(bytes(data), 0, 120, [(70, 75)]), (21, 2, 50))

    def test_parses_memory_and_serialized_sizes_for_minimal_script(self) -> None:
        # EX_TextConst(LocalisedText, "A", "K", "N") followed by a jump
        # and the normal end marker.  FFieldPath pointers are not needed for
        # this fixture, but the parser still exercises raw-vs-memory string
        # sizing and absolute code-offset discovery.
        script = bytes(
            [
                0x29,
                0x01,
                0x1F,
                ord("A"),
                0x00,
                0x1F,
                ord("K"),
                0x00,
                0x1F,
                ord("N"),
                0x00,
                0x06,
                0x10,
                0x00,
                0x00,
                0x00,
                0x53,
            ]
        )
        parsed = parse_blueprint_bytecode(script)
        self.assertEqual(parsed.storage_size, len(script))
        self.assertEqual(parsed.memory_size, 17)
        self.assertEqual(len(parsed.textconsts), 1)
        self.assertEqual((parsed.textconsts[0].raw_start, parsed.textconsts[0].raw_end), (0, 11))
        self.assertEqual((parsed.textconsts[0].memory_start, parsed.textconsts[0].memory_end), (0, 11))
        self.assertEqual([(field.raw_offset, field.value) for field in parsed.code_fields], [(12, 16)])


if __name__ == "__main__":
    unittest.main()
