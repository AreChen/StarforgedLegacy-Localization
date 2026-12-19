import json
import tempfile
import unittest
import zlib
from pathlib import Path

from pylocres import LocresFile

from scripts.apply_locres_mappings import apply, source_hash


class SourceHashTests(unittest.TestCase):
    def test_original_engine_locres_known_hashes(self):
        # Read-only reference: shipped English Engine.locres, game 0.3.2.
        for source, expected in [('Biped modules', 0x6862c63d),
                                 ('Cinematic', 0xcc5555f0),
                                 ('Corrupt data found, please verify your installation.', 0x439042f1)]:
            self.assertEqual(source_hash(source), expected)

    def test_utf16_units_not_unicode_scalar(self):
        self.assertEqual(source_hash('\U0001f600'), zlib.crc32(bytes.fromhex('3dd8000000de0000')))

    def test_empty(self):
        self.assertEqual(source_hash(''), 0)

    def test_apply_accepts_version_synced_mapping_without_file_metadata(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / 'source.locres'
            mapping = root / 'mapping.json'
            output = root / 'output.locres'
            source.write_bytes(LocresFile().to_binary())
            mapping.write_text(json.dumps([{
                'namespace': 'Test',
                'key': 'Greeting',
                'source': 'Hello',
                'target': '你好',
            }], ensure_ascii=False), encoding='utf-8')

            self.assertEqual(apply(source, mapping, output), 1)
            localized = LocresFile()
            localized.read(output)
            entry = localized['Test']['Greeting']
            self.assertEqual(entry.hash, source_hash('Hello'))
            self.assertEqual(entry.translation, '你好')
