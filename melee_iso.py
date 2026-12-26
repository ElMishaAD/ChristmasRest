"""Builds the ChristmasRest ISO from the player's own Melee ISO, with our menu and exercises inside, and opens it.

The code comes from iso/christmasrest.c. The recording codes the AI and the replays need are read from the player's Slippi.
"""
import hashlib
import os
import pathlib
import re
import shutil
import struct

CODE = pathlib.Path(__file__).parent / 'iso/christmasrest.bin'
BASE = 0x804F0C00  # where the game's free memory starts; our code goes there and free memory moves up
DOL_AT, DOL_SIZE, NEW_DOL_AT = 0x1E800, 0x4385E0, 0x470000  # 0x460000 to 0x128B474 holds only random padding, no file
BANNER_AT = 0x128B474
# Slippi Dolphin loads its offline profile for modified games, without the online codes, when the title has "20XX".
# That is what keeps this ISO and its bots out of Ranked and Unranked.
TITLE = b'ChristmasRest (20XX)'
# Slippi's game list can show another name for a game and revision. Melee ends at revision 2, so 3 is only ours.
REVISION = 3
NAME_FILE = f'User/GameSettings/GALE01r{REVISION}.ini'
STAMP_AT = 0x3E0  # unused part of the disc header
MAIL = struct.pack('>2I', 0x43524953, 0x4D41494C)  # marks `mail` in christmasrest.c


def slippi_codes(ini):
  text = pathlib.Path(ini).read_text(encoding='utf-8', errors='replace')
  def lines(name):
    block = re.search(rf'^\${name} \[.*?(?=^[$\[]|\Z)', text, re.M | re.S)
    return [(int(a, 16), int(b, 16)) for a, b in re.findall(r'^([0-9A-F]{8}) ([0-9A-F]{8})', block[0], re.M)] if block else []
  recording = lines('Required: Slippi Recording')
  if not recording:
    raise RuntimeError('No Slippi recording codes in ' + str(ini))
  return recording + lines('Recommended: Lagless FoD')  # Slippi has it on for everybody, but not in modified games


def patch(dol, code, codes):
  head = list(struct.unpack('>54I', dol[:216]))
  code += bytes(-len(code) % 32)
  def at(address):
    for i in range(18):
      if head[36 + i] and head[18 + i] <= address < head[18 + i] + head[36 + i]:
        return head[i] + address - head[18 + i]
  def put(address, old, new):
    o = at(address)
    assert struct.unpack('>I', dol[o:o + 4])[0] == old, hex(address)
    dol[o:o + 4] = struct.pack('>I', new)
  def branch(source, target):
    return 0x48000000 | (target - source) & 0x3FFFFFC
  def write(address, new):
    o = at(address)
    assert o, hex(address)
    dol[o:o + 4] = struct.pack('>I', new)
  i = 0
  while i < len(codes):
    (kind, value), i = codes[i], i + 1
    address = 0x80000000 | kind & 0x1FFFFFF
    if kind >> 25 == 0x04 >> 1:  # write a word
      write(address, value)
    elif kind >> 25 == 0xC2 >> 1:  # insert code; its last word is where it jumps back
      start = BASE + len(code)
      body = [w for line in codes[i:i + value] for w in line]
      body[-1] = branch(start + 4 * len(body) - 4, address + 4)
      code += struct.pack(f'>{len(body)}I', *body)
      write(address, branch(address, start))
      i += value
    else:
      raise RuntimeError(f'Unknown Slippi code {kind:08X}')
  # Slippi notes the loaded codes in the replay: 0x800055FC returns the size of the list at *0x80005600. Ours is empty.
  start = BASE + len(code)
  code += struct.pack('>6I', 0x38600008, 0x4E800020, 0x00D0C0DE, 0x00D0C0DE, 0xF0000000, 0)  # li r3, 8; blr; list
  write(0x800055FC, branch(0x800055FC, start))
  write(0x80005600, start + 8)
  code += bytes(-len(code) % 32)
  slot = head[36:43].index(0)
  head[slot], head[18 + slot], head[36 + slot] = len(dol), BASE, len(code)
  end = BASE + len(code)
  put(0x80343090, 0x40820010, 0x60000000)  # OSInit: always use our start of free memory
  put(0x80343094, 0x3C60804F, 0x3C600000 | (end + 0x8000) >> 16)
  put(0x80343098, 0x38630C00, 0x38630000 | end & 0xFFFF)
  put(0x803430B0, 0x40820030, 0x48000030)  # and never move it back to the end of the stack
  put(0x801601A8, 0x48044369, 0x48000001 | (BASE - 0x801601A8) & 0x3FFFFFC)  # start through christmasrest_boot
  put(0x801AF700, 0x40820018, 0x40820AAC)  # no usable memory card: go on without saving instead of waiting for A
  put(0x801BFA20, 0x887F0004, 0x38600006)  # after the memory card check: straight to our menu
  put(0x801B08F8, 0x38600001, 0x38600006)  # title screen: go to our mode, not to the main menu
  put(0x801B096C, 0x38600001, 0x38600006)
  dol[:216] = struct.pack('>54I', *head)
  return bytes(dol) + code


def build(melee_iso, dolphin_path, target):
  """`melee_iso` must be an unmodified NTSC 1.02 ISO. Does nothing if `target` is already up to date."""
  target = pathlib.Path(target)
  codes = slippi_codes(pathlib.Path(dolphin_path) / 'Sys/GameSettings/GALE01r2.ini')
  with open(melee_iso, 'rb') as f:
    f.seek(DOL_AT)
    dol = patch(bytearray(f.read(DOL_SIZE)), CODE.read_bytes(), codes)
  assert NEW_DOL_AT + len(dol) < BANNER_AT
  stamp = hashlib.sha256(dol + TITLE).digest()
  if target.exists():
    with open(target, 'rb') as f:
      f.seek(STAMP_AT)
      if f.read(32) == stamp:
        return target
  target.parent.mkdir(parents=True, exist_ok=True)
  unfinished = target.with_suffix('.part')
  try:
    shutil.copyfile(melee_iso, unfinished)
    with open(unfinished, 'r+b') as f:
      def write(at, data):
        f.seek(at)
        f.write(data)
      write(NEW_DOL_AT, dol)
      write(7, bytes([REVISION]))
      write(0x420, struct.pack('>I', NEW_DOL_AT))
      write(0x20, TITLE.ljust(STAMP_AT - 0x20, b'\0') + stamp)
      write(BANNER_AT + 0x1820, b'ChristmasRest'.ljust(0x20, b'\0'))
      write(BANNER_AT + 0x1860, TITLE.ljust(0x40, b'\0'))
    os.replace(unfinished, target)
  finally:
    unfinished.unlink(missing_ok=True)
  return target


def is_ours(iso):
  with open(iso, 'rb') as f:
    f.seek(0x20)
    return f.read(13) == TITLE[:13]


def name_in_slippi(dolphin_path):
  """Makes Slippi's game list say just "ChristmasRest". Without this it says TITLE."""
  file = pathlib.Path(dolphin_path) / NAME_FILE
  if file.parents[1].is_dir() and not file.exists():
    file.parent.mkdir(exist_ok=True)
    file.write_text('[EmuState]\nTitle = ChristmasRest\n', encoding='utf-8')


def configure(iso, spanish, character, rival):
  """Characters are positions in ai.CHARACTERS."""
  with open(iso, 'r+b') as f:
    f.seek(NEW_DOL_AT + DOL_SIZE)
    at = f.read(CODE.stat().st_size).index(MAIL)
    f.seek(NEW_DOL_AT + DOL_SIZE + at + len(MAIL))
    f.write(struct.pack('>3i', spanish, character, rival))
