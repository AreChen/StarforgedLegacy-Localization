"""Update legacy UAsset export maps after changing a UEXP payload.

The first pass of this project assumed that every legacy asset had one export
whose serial size was ``len(uexp) - 4``.  That is true for the StringTable and
DataTable assets, but not for cooked Widget Blueprints: a WBP can contain many
exports, and the UEXP payload is the concatenation of all of their serial
regions.  The export map must therefore be patched per export, including the
serial offsets of exports after a size-changing replacement.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path


PACKAGE_FILE_TAG = 0x9E2A83C1
PACKAGE_FILE_TAG_SWAPPED = 0xC1832A9E
CURRENT_LEGACY_FILE_VERSION = -9
PKG_FILTER_EDITOR_ONLY = 0x80000000
UEXP_PREFIX_SIZE = 4
UE5_EXPORT_ENTRY_SIZE = 96


@dataclass(frozen=True)
class ExportLayout:
    """The fields needed to update one UE5 cooked export map entry."""

    index: int
    entry_offset: int
    serial_size: int
    serial_offset: int

    @property
    def serial_size_offset(self) -> int:
        # Four package indices, FName, ObjectFlags.
        return self.entry_offset + 28

    @property
    def serial_offset_offset(self) -> int:
        return self.entry_offset + 36


def _read_i32(data: bytes, offset: int) -> int:
    if offset < 0 or offset + 4 > len(data):
        raise ValueError(f"missing int32 at offset {offset}")
    return struct.unpack_from("<i", data, offset)[0]


def _read_u32(data: bytes, offset: int) -> int:
    if offset < 0 or offset + 4 > len(data):
        raise ValueError(f"missing uint32 at offset {offset}")
    return struct.unpack_from("<I", data, offset)[0]


def _read_i64(data: bytes, offset: int) -> int:
    if offset < 0 or offset + 8 > len(data):
        raise ValueError(f"missing int64 at offset {offset}")
    return struct.unpack_from("<q", data, offset)[0]


def _read_fstring_end(data: bytes, offset: int) -> int:
    """Return the end of an Unreal FString in a package summary."""

    length = _read_i32(data, offset)
    if length > 0:
        end = offset + 4 + length
        if end > len(data) or data[end - 1] != 0:
            raise ValueError(f"invalid package FString at offset {offset}")
        return end
    if length < 0:
        end = offset + 4 + (-length * 2)
        if end > len(data) or data[end - 2:end] != b"\x00\x00":
            raise ValueError(f"invalid wide package FString at offset {offset}")
        return end
    return offset + 4


def read_export_layouts(source_uasset: Path, source_uexp_size: int) -> list[ExportLayout]:
    """Parse and validate the UE5.7 cooked export map for a legacy asset.

    The extracted Starforged assets are unversioned UE5 packages using the
    current 96-byte export-map entry.  The checks below deliberately reject
    unknown layouts instead of guessing a field by matching a repeated integer
    elsewhere in the name/import tables.
    """

    data = source_uasset.read_bytes()
    if len(data) < 0x38:
        raise ValueError(f"UAsset is too short: {source_uasset}")
    tag = _read_u32(data, 0)
    if tag not in (PACKAGE_FILE_TAG, PACKAGE_FILE_TAG_SWAPPED):
        raise ValueError(f"invalid UAsset tag in {source_uasset}: 0x{tag:08x}")
    if _read_i32(data, 4) != CURRENT_LEGACY_FILE_VERSION:
        raise ValueError(f"unsupported UAsset legacy version in {source_uasset}")

    # UE5.7 unversioned cooked summary:
    # tag, legacy/file versions, 20-byte saved hash, header size, custom
    # versions, package name, package flags, name/soft-path tables, then the
    # export map.  The fields are intentionally read as a cursor because the
    # package name is not necessarily 4-byte aligned.
    cursor = 0x18
    cursor += 20  # SavedHash
    header_size = _read_i32(data, cursor)
    cursor += 4
    custom_version_count = _read_i32(data, cursor)
    cursor += 4
    if custom_version_count < 0 or custom_version_count > 10000:
        raise ValueError(f"invalid custom version count in {source_uasset}")
    # UE5 custom versions use a GUID plus a 32-bit version in this package
    # format.  Current game assets have zero entries, but parse them rather
    # than silently treating their bytes as the package name.
    cursor += custom_version_count * 20
    cursor = _read_fstring_end(data, cursor)  # PackageName
    package_flags = _read_u32(data, cursor)
    cursor += 4
    _name_count = _read_i32(data, cursor)
    _name_offset = _read_i32(data, cursor + 4)
    cursor += 8
    _soft_object_paths_count = _read_i32(data, cursor)
    _soft_object_paths_offset = _read_i32(data, cursor + 4)
    cursor += 8
    if not (package_flags & PKG_FILTER_EDITOR_ONLY):
        cursor = _read_fstring_end(data, cursor)  # LocalizationId
    _gatherable_count = _read_i32(data, cursor)
    _gatherable_offset = _read_i32(data, cursor + 4)
    cursor += 8
    export_count = _read_i32(data, cursor)
    export_offset = _read_i32(data, cursor + 4)
    if export_count <= 0:
        raise ValueError(f"UAsset has no exports: {source_uasset}")
    if export_offset < 0 or export_offset + export_count * UE5_EXPORT_ENTRY_SIZE > len(data):
        raise ValueError(f"invalid export map in {source_uasset}: count={export_count} offset={export_offset}")
    if header_size != len(data):
        raise ValueError(
            f"unexpected UAsset header size in {source_uasset}: "
            f"header={header_size} file={len(data)}"
        )

    layouts: list[ExportLayout] = []
    for index in range(export_count):
        entry_offset = export_offset + index * UE5_EXPORT_ENTRY_SIZE
        serial_size = _read_i64(data, entry_offset + 28)
        serial_offset = _read_i64(data, entry_offset + 36)
        if serial_size < 0 or serial_offset < 0:
            raise ValueError(f"negative export range in {source_uasset}: export={index}")
        layouts.append(ExportLayout(index, entry_offset, serial_size, serial_offset))

    # The legacy UEXP wrapper has a four-byte prefix.  In these conversions all
    # export serial ranges form one contiguous stream immediately after the
    # UAsset file.  Validate that invariant before allowing a patch.
    expected_offset = len(data)
    total_serial_size = 0
    for layout in layouts:
        if layout.serial_offset != expected_offset:
            raise ValueError(
                f"non-contiguous export serial range in {source_uasset}: "
                f"export={layout.index} expected={expected_offset} "
                f"actual={layout.serial_offset}"
            )
        expected_offset += layout.serial_size
        total_serial_size += layout.serial_size
    expected_uexp_size = UEXP_PREFIX_SIZE + total_serial_size
    if expected_uexp_size != source_uexp_size:
        raise ValueError(
            f"export map/UEXP size mismatch in {source_uasset}: "
            f"map={expected_uexp_size} uexp={source_uexp_size}"
        )
    return layouts


def export_index_for_range(
    layouts: list[ExportLayout],
    uasset_size: int,
    start: int,
    end: int,
) -> int:
    """Return the export containing a UEXP-relative byte range."""

    matches = [
        layout.index
        for layout in layouts
        if layout.serial_offset >= uasset_size
        and UEXP_PREFIX_SIZE + layout.serial_offset - uasset_size <= start
        and end <= UEXP_PREFIX_SIZE + layout.serial_offset - uasset_size + layout.serial_size
    ]
    if len(matches) != 1:
        raise ValueError(f"cannot assign UEXP range {start}:{end} to one export: {matches}")
    return matches[0]


def patch_uasset_serial_size(
    source_uasset: Path,
    destination_uasset: Path,
    source_uexp_size: int,
    target_uexp_size: int,
    export_deltas: dict[int, int] | None = None,
) -> None:
    """Patch the exact export-map SerialSize/SerialOffset fields.

    ``export_deltas`` maps an export index to the byte-size delta introduced
    inside that export's serial region.  When omitted, the asset must have one
    export and the delta is derived from the total UEXP size.  The old API is
    kept for StringTable callers, while multi-export Widgets use the explicit
    per-export form.
    """

    source_serial_size = source_uexp_size - UEXP_PREFIX_SIZE
    target_serial_size = target_uexp_size - UEXP_PREFIX_SIZE
    if source_serial_size < 0 or target_serial_size < 0:
        raise ValueError("invalid UEXP size")
    layouts = read_export_layouts(source_uasset, source_uexp_size)
    if export_deltas is None:
        if len(layouts) != 1 and source_serial_size != target_serial_size:
            raise ValueError(
                f"multi-export UAsset requires per-export deltas: {source_uasset} "
                f"exports={len(layouts)}"
            )
        export_deltas = {0: target_serial_size - source_serial_size}
    else:
        export_deltas = dict(export_deltas)
    unknown = set(export_deltas) - {layout.index for layout in layouts}
    if unknown:
        raise ValueError(f"unknown export indexes for {source_uasset}: {sorted(unknown)}")
    if sum(export_deltas.values()) != target_serial_size - source_serial_size:
        raise ValueError(
            f"export deltas do not match UEXP size delta in {source_uasset}: "
            f"deltas={sum(export_deltas.values())} "
            f"size_delta={target_serial_size - source_serial_size}"
        )

    data = bytearray(source_uasset.read_bytes())
    cumulative_delta = 0
    for layout in layouts:
        delta = export_deltas.get(layout.index, 0)
        new_size = layout.serial_size + delta
        if new_size < 0:
            raise ValueError(f"negative patched SerialSize in {source_uasset}: export={layout.index}")
        new_offset = layout.serial_offset + cumulative_delta
        struct.pack_into("<q", data, layout.serial_size_offset, new_size)
        struct.pack_into("<q", data, layout.serial_offset_offset, new_offset)
        cumulative_delta += delta
    destination_uasset.write_bytes(data)
