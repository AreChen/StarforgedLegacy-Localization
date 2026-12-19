import struct
import unittest

from scripts.inventory_serialized_strings import _serialized_occurrences
from scripts.raw_fstring import encode_serialized_value, read_serialized_value


class RawFStringTests(unittest.TestCase):
    def test_reads_and_encodes_utf8_fstring_with_length_change(self) -> None:
        source = "Defend the Station"
        raw = source.encode("utf-8")
        data = b"prefix" + struct.pack("<i", len(raw) + 1) + raw + b"\0" + b"tail"
        start = len(b"prefix") + 4
        value = read_serialized_value(data, start)
        self.assertEqual(value.text, source)
        replacement = encode_serialized_value("保卫空间站", value.encoding)
        rebuilt = data[:start - 4] + replacement + data[value.end:]
        decoded = read_serialized_value(rebuilt, start)
        self.assertEqual(decoded.encoding, "utf-16-le")
        self.assertEqual(decoded.text, "保卫空间站")
        self.assertEqual(rebuilt[-4:], b"tail")

    def test_reads_utf16_fstring(self) -> None:
        source = "Hello"
        raw = source.encode("utf-16-le")
        data = struct.pack("<i", -(len(source) + 1)) + raw + b"\0\0"
        value = read_serialized_value(data, 4)
        self.assertEqual(value.encoding, "utf-16-le")
        self.assertEqual(value.text, source)

    def test_finds_duplicate_serialized_values(self) -> None:
        source = "Repeat"
        encoded = encode_serialized_value(source, "utf-8")
        data = b"head" + encoded + b"middle" + encoded + b"tail"
        first = read_serialized_value(data, 8)
        self.assertEqual(
            _serialized_occurrences(data, first),
            [8, 8 + len(encoded) + len(b"middle")],
        )


if __name__ == "__main__":
    unittest.main()
