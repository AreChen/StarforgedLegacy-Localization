"""Fix the single 0.5.0 skill display table argument, never an enum or lookup key."""
from pathlib import Path
import struct

if __package__:
    from .asset_size import read_export_layouts
    from .audit_stringtable_refs import read_names
else:
    from asset_size import read_export_layouts
    from audit_stringtable_refs import read_names

WIDGET = Path('Untitled_Space_Game/Content/SpaceGame/Blueprints/UI_V2/Skill_Tree/'
              'Skill_Node_Tooltip/WBP_Skill_Node_Tooltip.uexp')
TABLE = '/Game/SpaceGame/StringTables/ST_Skills.ST_Skills'
# EX_LocalFinalFunction, skill data's SkillCategory, EX_NameConst, None, end.
CALL = bytes.fromhex('68d5ffffff42010000003b00000000000000acffffff000100000016000000000000000500000021')
ARG = 3498


def check_call(data, names, expected):
    if data.count(CALL) != 1 or data.find(CALL) + len(CALL) != ARG:
        raise ValueError('Skill tooltip callsite changed')
    index, number, terminator = struct.unpack_from('<iiB', data, ARG)
    if number or terminator != 0x16 or not 0 <= index < len(names) or names[index] != expected:
        raise ValueError('Invalid skill category table argument')


def patch_skill(root: Path):
    widget = root / WIDGET
    header = widget.with_suffix('.uasset')
    data = bytearray(widget.read_bytes())
    h = bytearray(header.read_bytes())
    names = read_names(header, len(data))
    check_call(data, names, 'None')
    if (len(h) != 19679 or len(names) != 188 or names[135] != 'GetSkillCategoryDisplayName'
            or names[59] != 'SkillCategory' or names[95] != '/Script/CoreUObject'
            or struct.unpack_from('<ii', h, 178) != (100, 6026)
            or struct.unpack_from('<ii', h, 170) != (87, 9226)
            or struct.unpack_from('<i', h, 310)[0] != 95):
        raise ValueError('Unexpected skill widget layout')
    layouts = read_export_layouts(header, len(data))
    # Add one referenced name before the import-only name suffix. Keep all
    # existing UEXP indices intact. The table path is already in the master DT.
    entry = struct.pack('<i', len(TABLE) + 1) + TABLE.encode('ascii') + bytes(5)
    pos = 326 + sum(9 + len(s.encode('ascii')) for s in names[:95])
    if h[pos + 4:pos + 4 + len(names[95])] != names[95].encode():
        raise ValueError('Unexpected import name partition')

    def bump(at, delta):
        struct.pack_into('<i', h, at, struct.unpack_from('<i', h, at)[0] + delta)

    for at in (146, 234, 310):  # names, generation name count, referenced names
        bump(at, 1)
    for at in (44, 158, 174, 182, 190, 198, 206, 282, 286, 306):
        bump(at, len(entry))
    for row in range(6026, 9226, 32):
        for field in (0, 8, 20):
            if struct.unpack_from('<i', h, row + field)[0] >= 95:
                bump(row + field, 1)
    for layout in layouts:
        if struct.unpack_from('<i', h, layout.entry_offset + 16)[0] >= 95:
            raise ValueError('Unexpected export name in import-only suffix')
        struct.pack_into('<q', h, layout.serial_offset_offset, layout.serial_offset + len(entry))
    h[pos:pos] = entry
    struct.pack_into('<i', data, ARG, 95)
    header.write_bytes(h)
    widget.write_bytes(data)
    actual = read_names(header, len(data))
    if actual != names[:95] + [TABLE] + names[95:]:
        raise ValueError('Changed unrelated names')
    check_call(data, actual, TABLE)
