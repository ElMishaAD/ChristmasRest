"""Run with: python test_melee_iso.py"""
import pathlib
import re
import struct
import tempfile

import ai
import christmasrest
import melee_iso

# The program and the game must agree on what each character number means
source = (melee_iso.CODE.parent / 'christmasrest.c').read_text()
names = re.findall(r'\{\d+, "(.*?)"\}', source[source.index('CHARACTERS[]'):source.index('STAGES[]')])
short = {'Captain Falcon': 'C. Falcon'}
assert names == [short.get(name, name) for name in ai.CHARACTERS.values()], names

# The compiled code can be configured, once
assert melee_iso.CODE.read_bytes().count(melee_iso.MAIL) == 1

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

# The recording codes are needed; the ones that make Fountain lighter are used if this Slippi has them
with tempfile.TemporaryDirectory() as folder:
  ini = pathlib.Path(folder) / 'codes.ini'
  recording, lagless = '$Required: Slippi Recording [A]\n*Note\n04000000 00000001 #A\n', '$Recommended: Lagless FoD [B]\n04000004 00000002\n'
  ini.write_text('[Gecko_Enabled]\n$Recommended: Lagless FoD\n[Gecko]\n' + recording + '\n$Other [C]\n04000008 00000003\n' + lagless)
  assert melee_iso.slippi_codes(ini) == [(0x04000000, 1), (0x04000004, 2)]
  ini.write_text(recording)
  assert melee_iso.slippi_codes(ini) == [(0x04000000, 1)]
  ini.write_text(lagless)
  try:
    melee_iso.slippi_codes(ini)
    raise AssertionError('accepted a Slippi without recording codes')
  except RuntimeError:
    pass

# Our ISO goes next to the player's, but never over it or over another game with our name
with tempfile.TemporaryDirectory() as folder:
  folder = pathlib.Path(folder)
  christmasrest.DATA, melee, ours = folder / 'data', folder / 'melee.iso', folder / 'ChristmasRest.iso'
  (folder / 'dolphin/User').mkdir(parents=True)
  melee.write_bytes(bytes(64))
  melee_iso.build = lambda iso, dolphin, target: target
  assert christmasrest.build_iso(melee, folder / 'dolphin') == ours
  assert 'Title = ChristmasRest\n' in (folder / 'dolphin' / melee_iso.NAME_FILE).read_text()
  ours.write_bytes(bytes(32) + melee_iso.TITLE)
  assert christmasrest.build_iso(melee, folder / 'dolphin') == ours
  christmasrest.DATA = folder  # the player's ISO can be there too
  assert christmasrest.build_iso(melee, folder / 'dolphin') == ours and ours.exists()
  christmasrest.DATA = folder / 'data'
  ours.write_bytes(bytes(64))
  assert christmasrest.build_iso(melee, folder / 'dolphin') == christmasrest.build_iso(ours, folder / 'dolphin') == folder / 'data/ChristmasRest.iso'
assert b'20XX' in melee_iso.TITLE  # what keeps the online codes out
print('ok')
