import tempfile
import unittest
from pathlib import Path

from scripts.combined_ui_patch import _safe_asset


class CombinedUIPatchTests(unittest.TestCase):
    def test_safe_asset_rejects_escape(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaises(ValueError):
                _safe_asset(root, "../outside.uexp")


if __name__ == "__main__":
    unittest.main()
