"""Inventory localized DataAsset strings and native LOCTEXT call-site identities."""
import json
import re
import struct
from pathlib import Path

import pefile
from raw_fstring import read_serialized_value

ROOT = Path(__file__).resolve().parents[1]


def main():
    root = ROOT / 'work/v20-original-dataassets'
    records = []
    for path in sorted(root.rglob('*.uexp')):
        relative = path.relative_to(root).as_posix()
        if '/CommonUI/' in relative:
            continue
        data = path.read_bytes()
        for match in re.finditer(rb'[\x20-\x7e]{3,}', data):
            start = match.start()
            try:
                value = read_serialized_value(data, start)
            except (ValueError, UnicodeError):
                continue
            if start >= 41 and re.fullmatch(rb'[0-9A-Fa-f]{32}\0', data[start-37:start-4]):
                records.append(dict(asset=relative, offset=start, source=value.text))
    (ROOT/'work/v20-dataasset-inventory.json').write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding='utf8')

    image = Path(r'E:\SteamLibrary\steamapps\common\Project Starborn\Untitled_Space_Game\Binaries\Win64\Untitled_Space_Game-Win64-Shipping.exe')
    data = image.read_bytes()
    pe = pefile.PE(str(image), fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase
    section = next(s for s in pe.sections if s.Name.startswith(b'.text'))
    code = data[section.PointerToRawData:section.PointerToRawData+section.SizeOfRawData]
    code_va = base + section.VirtualAddress

    def wide(va):
        try:
            off = pe.get_offset_from_rva(va-base)
            end = off
            while end+2 <= len(data) and end-off < 4000 and data[end:end+2] != b'\0\0':
                end += 2
            s = data[off:end].decode('utf-16-le')
            return s if all(c.isprintable() or c in '\r\n\t' for c in s) else None
        except (ValueError, UnicodeError, pefile.PEFormatError):
            return None

    native = []
    for match in re.finditer(b'\xe8', code):
        i = match.start()
        if i+5 > len(code) or code_va+i+5+struct.unpack_from('<i',code,i+1)[0] != 0x1411448e0:
            continue
        va = code_va+i
        if not 0x144c00000 <= va <= 0x145300000:
            continue
        values = {}
        for pattern, name in ((b'\x48\x8d\x15','namespace'),(b'\x4c\x8d\x05','key'),(b'\x4c\x8d\x0d','source')):
            j=code.rfind(pattern,max(0,i-80),i)
            if j>=0:
                values[name]=wide(code_va+j+7+struct.unpack_from('<i',code,j+3)[0])
        if set(values)=={'namespace','key','source'} and all(v is not None for v in values.values()):
            native.append(dict(call_va=hex(va),**values))
    unique = {(r['namespace'],r['key'],r['source']):r for r in native}
    native = sorted(unique.values(),key=lambda r:(r['namespace'],r['key']))
    (ROOT/'work/v20-native-inventory.json').write_text(json.dumps(native,ensure_ascii=False,indent=2),encoding='utf8')
    print(f'DataAsset localized strings: {len(records)}; native identities: {len(native)}')


if __name__ == '__main__':
    main()
