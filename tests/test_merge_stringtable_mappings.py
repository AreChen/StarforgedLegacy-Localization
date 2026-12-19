import json
import tempfile
import unittest
from pathlib import Path

from scripts.merge_stringtable_mappings import merge_mappings


class MergeStringTableMappingsTests(unittest.TestCase):
    def _write_fixture(self, root: Path, mappings: list[dict]) -> tuple[Path, Path]:
        inventory = root / "inventory.jsonl"
        inventory.write_text(
            "\n".join([
                json.dumps({"asset": "A.uexp", "key": "One", "source": "Use {1}"}),
                json.dumps({"asset": "A.uexp", "key": "Two", "source": "Second"}),
            ]) + "\n",
            encoding="utf-8",
        )
        mapping = root / "mapping.json"
        mapping.write_text(json.dumps(mappings), encoding="utf-8")
        return inventory, mapping

    def test_merges_in_inventory_order_and_preserves_tokens(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            inventory, mapping = self._write_fixture(root, [
                {"asset": "A.uexp", "key": "Two", "source": "Second", "target": "第二"},
                {"asset": "A.uexp", "key": "One", "source": "Use {1}", "target": "使用 {1}"},
            ])
            output = root / "merged.json"
            self.assertEqual(merge_mappings(inventory, [mapping], output), 2)
            payload = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual([item["key"] for item in payload], ["One", "Two"])

    def test_rejects_token_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            inventory, mapping = self._write_fixture(root, [
                {"asset": "A.uexp", "key": "One", "source": "Use {1}", "target": "使用"},
                {"asset": "A.uexp", "key": "Two", "source": "Second", "target": "第二"},
            ])
            with self.assertRaisesRegex(ValueError, "format token mismatch"):
                merge_mappings(inventory, [mapping], root / "merged.json")

    def test_rejects_unmapped_entries_by_default(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            inventory, mapping = self._write_fixture(root, [
                {"asset": "A.uexp", "key": "One", "source": "Use {1}", "target": "使用 {1}"},
            ])
            with self.assertRaisesRegex(ValueError, "unmapped"):
                merge_mappings(inventory, [mapping], root / "merged.json")


if __name__ == "__main__":
    unittest.main()
