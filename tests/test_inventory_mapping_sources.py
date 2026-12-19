import json
import struct

import pytest

from scripts.inventory_mapping_sources import relocate


def _fstring(text: str) -> bytes:
    raw = text.encode("utf-8")
    return struct.pack("<i", len(raw) + 1) + raw + b"\0"


def test_relocates_every_exact_current_occurrence(tmp_path):
    root = tmp_path / "root"
    previous_root = tmp_path / "previous"
    asset = root / "Game" / "Thing.uexp"
    previous_asset = previous_root / "Game" / "Thing.uexp"
    asset.parent.mkdir(parents=True)
    previous_asset.parent.mkdir(parents=True)
    asset.write_bytes(b"prefix" + _fstring("Loading") + b"gap" + _fstring("Loading"))
    previous_asset.write_bytes(_fstring("Loading"))
    catalog = tmp_path / "catalog.json"
    catalog.write_text(
        json.dumps(
            [
                {
                    "asset": "game/thing.uexp",
                    "offset": 4,
                    "source": "Loading",
                    "target": "载入中",
                }
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    rows, report = relocate(root, [catalog], previous_root)

    assert [row["offset"] for row in rows] == [10]
    assert all(row["asset"] == "Game/Thing.uexp" for row in rows)
    assert report["mappedOccurrences"] == 1
    assert report["missingAssets"] == []
    assert report["missingSources"] == []


def test_reports_missing_asset_and_source(tmp_path):
    root = tmp_path / "root"
    asset = root / "Game" / "Thing.uexp"
    asset.parent.mkdir(parents=True)
    asset.write_bytes(_fstring("Present"))
    catalog = tmp_path / "catalog.json"
    catalog.write_text(
        json.dumps(
            [
                {"asset": "Game/Thing.uexp", "source": "Absent", "target": "缺失"},
                {"asset": "Game/Gone.uexp", "source": "Gone", "target": "已移除"},
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    rows, report = relocate(root, [catalog])

    assert rows == []
    assert report["missingAssets"] == ["Game/Gone.uexp"]
    assert report["missingSources"] == [
        {"asset": "Game/Thing.uexp", "source": "Absent"}
    ]
    assert report["ambiguousOccurrences"] == []


def test_rejects_conflicting_targets(tmp_path):
    root = tmp_path / "root"
    asset = root / "Game" / "Thing.uexp"
    asset.parent.mkdir(parents=True)
    asset.write_bytes(_fstring("Loading"))
    first = tmp_path / "first.json"
    second = tmp_path / "second.json"
    first.write_text(
        json.dumps([{"asset": "Game/Thing.uexp", "source": "Loading", "target": "载入中"}], ensure_ascii=False),
        encoding="utf-8",
    )
    second.write_text(
        json.dumps([{"asset": "Game/Thing.uexp", "source": "Loading", "target": "正在载入"}], ensure_ascii=False),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="conflicting targets"):
        relocate(root, [first, second])
