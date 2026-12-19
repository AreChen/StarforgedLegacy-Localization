"""Audit embedded UE5.7 FText StringTable references, not arbitrary FStrings.

Only recognizes history 11 with an unnumbered FName resolving to a /Game/
StringTables asset in the package name map. This is a bounded scanner, not a
complete Blueprint/FText parser; native and dynamically constructed refs need
separate runtime checks. Never automatically translate or repair lookup keys.
"""
from __future__ import annotations

import argparse
import json
import struct
from pathlib import Path

try:
    from .asset_size import _read_fstring_end, read_export_layouts
    from .raw_fstring import read_serialized_value
    from .stringtable import parse_string_table, table_path as is_table
except ImportError:
    from asset_size import _read_fstring_end, read_export_layouts
    from raw_fstring import read_serialized_value
    from stringtable import parse_string_table, table_path as is_table


def read_names(uasset: Path, uexp_size: int) -> list[str]:
    read_export_layouts(uasset, uexp_size)  # Reject unknown package versions/layouts.
    data = uasset.read_bytes()
    custom_count = struct.unpack_from('<i', data, 48)[0]
    cursor = _read_fstring_end(data, 52 + custom_count * 20) + 4
    count, offset = struct.unpack_from('<ii', data, cursor)
    if not 0 <= count <= 100000 or not 0 <= offset < len(data):
        raise ValueError(f'Invalid name map: {uasset}')
    names = []
    for _ in range(count):
        value = read_serialized_value(data, offset + 4)
        names.append(value.text)
        offset = value.end + 4  # Two serialized uint16 name hashes.
        if offset > len(data):
            raise ValueError(f'Truncated name map: {uasset}')
    return names


def scan_refs(data: bytes, names: list[str]) -> list[dict]:
    refs = []
    for history in range(len(data) - 13):
        if data[history] != 11:
            continue
        index, number = struct.unpack_from('<ii', data, history + 1)
        if number != 0 or not 0 <= index < len(names):
            continue
        table = names[index]
        if not table.startswith('/Game/') or not is_table(Path(table.split('.')[0] + '.uexp')):
            continue
        try:
            value = read_serialized_value(data, history + 13)
        except (ValueError, UnicodeDecodeError):
            continue
        if not value.text or not all(c.isprintable() for c in value.text):
            continue
        refs.append(dict(offset=value.start, table=table, key=value.text))
    return refs


def audit(root: Path, table_root: Path | None = None) -> dict:
    refs = []
    tables = {}
    for asset in sorted(root.rglob('*.uexp')):
        if is_table(asset):
            continue
        data = asset.read_bytes()
        header = asset.with_suffix('.uasset')
        if not header.exists():
            map_header = asset.with_suffix('.umap')
            if not map_header.exists():
                raise FileNotFoundError(f'Missing package header for export: {asset}')
            header = map_header
        names = read_names(header, len(data))
        for ref in scan_refs(data, names):
            table_path = 'Untitled_Space_Game/Content/' + ref['table'][6:].split('.')[0] + '.uexp'
            if table_path not in tables:
                path = root / table_path
                if not path.exists() and table_root:
                    path = table_root / table_path
                tables[table_path] = ({e.key: e.value for e in parse_string_table(path.read_bytes()).entries}
                                      if path.exists() else None)
            entries = tables[table_path]
            status = 'table-not-staged' if entries is None else ('resolved' if ref['key'] in entries else 'missing-key')
            refs.append(dict(asset=asset.relative_to(root).as_posix(), **ref, status=status,
                             value=entries.get(ref['key']) if entries else None))
    unresolved = [r for r in refs if r['status'] != 'resolved']
    return dict(scanned_assets=len(list(root.rglob('*.uexp'))), references=len(refs),
                unresolved=unresolved, entries=refs)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--table-root', type=Path)
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    report = audit(args.root, args.table_root)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k: v for k, v in report.items() if k != 'entries'}, ensure_ascii=False, indent=2))
    return 1 if report['unresolved'] else 0


if __name__ == '__main__':
    raise SystemExit(main())
