"""Run with: python test_ai.py"""
import pathlib
import tempfile

import ai
from slippi_ai import models


class Console:
  def __init__(self, home, temp_dir):
    self.home, self.temp_dir = str(home), temp_dir and str(temp_dir)

  def _get_dolphin_home_path(self):
    return self.home


def run(console):
  return not list(pathlib.Path(console.home).rglob('user.json'))


with tempfile.TemporaryDirectory() as folder:
  home = pathlib.Path(folder) / 'User'
  login = home / 'Slippi' / 'user.json'
  login.parent.mkdir(parents=True)
  login.write_text('{}')
  # The player's own folder: refuses to start and keeps the login
  try:
    ai.without_account(run)(Console(home, None))
    raise AssertionError('started from the real folder')
  except RuntimeError:
    assert login.exists()
  # The temporary copy: the game starts without a login
  assert ai.without_account(run)(Console(home, folder))

def published(name, characters):
  return models.ModelInfo(name, '', name, 1, 1, 1, 'RL', characters, characters, 21)


# Characters nobody trained an AI for: only the generalist plays them, and without a rating
with tempfile.TemporaryDirectory() as folder:
  saved = pathlib.Path(folder) / 'index.json'
  saved.write_text('{"models": [{"sha256": "super-gm", "ratings": {"FOX": 3000}}]}')
  entries = [published('super-gm', ['FOX']), published('gm', ['FOX']), published('ness', ['NESS'])]
  models.get_index = lambda refresh: models.Index(entries)
  models.saved_index_path = lambda: saved
  models.ModelInfo.compatible = lambda self: True
  names = lambda theirs: [(m.name, rating) for m, rating, _, _ in ai.opponents('MARIO', theirs)]
  assert set(ai.UNTRAINED) < set(ai.CHARACTERS)
  for character in ai.UNTRAINED:
    assert names(character) == [('super-gm', None)], character
  assert not any(names(character) for character in ('PICHU', 'GAMEANDWATCH', 'ROY'))
  assert names('FOX') == [('super-gm', 3000), ('gm', None)] and names('NESS') == [('ness', None)]

  # A player: one line, first, with the best model against yours. Those who asked to be left out never appear
  zain = [name for name in ai.PLAYERS['Zain'] if name not in ai.PLAYERS['Kodorin']][:2]
  entries[:] = [published(zain[0], ['MARTH']), models.ModelInfo(zain[1], '', zain[1], 1, 1, 1, 'RL', ['MARTH'], ['MARIO'], 21)]
  assert [(m.name, player) for m, _, _, player in ai.opponents('MARIO', 'MARTH')][0] == (zain[1], 'Zain')
  assert [player for _, _, _, player in ai.opponents('MARIO', 'MARTH')] == ['Zain', None, None]
  assert not {'Hungrybox', 'Mang0', 'Wizzrobe', 'M2K', 'OkayP', 'Plup', 'Medz'} & set(ai.PLAYERS)
print('ok')
