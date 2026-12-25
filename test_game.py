"""Run with: python test_game.py"""
import configparser
import pathlib
import re
import tempfile

import game
import melee_iso

# The program and the game must agree on where everything is in `mail`
source = (melee_iso.CODE.parent / 'christmasrest.c').read_text()
body = source[:source.index('} mail =')].rpartition('struct {')[2]
names = re.findall(r'\w+', re.sub(r'//.*|\b(u32|int)\b|magic\[2\]', '', body[:body.index('char line')]))
assert names == list(game.Mail.FIELDS), names
for name, value in (('LINES', game.LINES), ('WIDTH', game.WIDTH), ('DRILLS_MAX', game.DRILLS)):
  assert re.search(rf'\b{name} = {value}\b', source), name

# Every line of the coach fits in the game's screen
report = game.wrap('Título\n  1. ' + 'palabra ' * 40)
assert len(report) > 5 and all(len(game.plain(line)) < game.WIDTH and game.plain(line).isascii() for line in report)

with tempfile.TemporaryDirectory() as folder:
  # Dolphin gets a folder it can use, and settings with accents survive
  accents = pathlib.Path(folder) / 'Muñoz'
  assert pathlib.Path(game.plain_folder(accents)).name.isascii() and game.plain_folder(folder) == folder
  settings = pathlib.Path(folder) / 'Dolphin.ini'
  settings.write_text('[Core]\nISOPath0 = C:/Álvaro Íñigo\n', encoding='utf-8')
  configparser.open = game.open_utf8
  read = configparser.ConfigParser()
  read.read(settings)
  assert read['Core']['ISOPath0'] == 'C:/Álvaro Íñigo'
print('ok')
