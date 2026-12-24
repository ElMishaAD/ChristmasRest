"""Run with: python test_melee_iso.py"""
import re
import struct

import ai
import melee_iso

# The program and the game must agree on what each character number means
source = (melee_iso.CODE.parent / 'christmasrest.c').read_text()
names = re.findall(r'\{\d+, "(.*?)"\}', source[source.index('CHARACTERS[]'):source.index('STAGES[]')])
short = {'Captain Falcon': 'C. Falcon'}
assert names == [short.get(name, name) for name in ai.CHARACTERS.values()], names

# The compiled code can be configured, once
assert melee_iso.CODE.read_bytes().count(melee_iso.SETUP) == 1

# Inserted code ends by jumping back to just after where it was called
dol = bytearray(melee_iso.DOL_SIZE)
sites = {0x80343090: 0x40820010, 0x80343094: 0x3C60804F, 0x80343098: 0x38630C00, 0x803430B0: 0x40820030, 0x801601A8: 0x48044369,
         0x801AF700: 0x40820018, 0x801BFA20: 0x887F0004, 0x801B08F8: 0x38600001, 0x801B096C: 0x38600001}
struct.pack_into('>I', dol, 0, 0x100)
struct.pack_into('>I', dol, 72, 0x80003100)
struct.pack_into('>I', dol, 144, 0x400000)
for address, word in sites.items():
  struct.pack_into('>I', dol, address - 0x80003000, word)
out = melee_iso.patch(dol, bytes(32), [(0xC2005604, 1), (0x60000000, 0)])
jump = struct.unpack_from('>I', out, 0x80005604 - 0x80003000)[0]
start = 0x80005604 + (jump & 0x3FFFFFC)
back = struct.unpack_from('>I', out, melee_iso.DOL_SIZE + start - melee_iso.BASE + 4)[0]
offset = (back & 0x3FFFFFC) - (0x4000000 if back & 0x2000000 else 0)
assert start == melee_iso.BASE + 32 and start + 4 + offset == 0x80005608
print('ok')
