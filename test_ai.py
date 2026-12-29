"""Run with: python test_ai.py"""
import io
import json
import pathlib
import random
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


# Faynt plays everybody, and is the only one for some. It comes last: nobody has published its rating
FAYNTS = [m.name for m in ai.FRISSON[1:]]
with tempfile.TemporaryDirectory() as folder:
  saved = pathlib.Path(folder) / 'index.json'
  saved.write_text('{"models": [{"sha256": "super-gm", "ratings": {"FOX": 3000}}]}')
  entries = [published('super-gm', ['FOX']), published('gm', ['FOX']), published('ness', ['NESS'])]
  models.get_index = lambda refresh: models.Index(entries)
  models.saved_index_path = lambda: saved
  assert ai.FAYNT.compatible()
  models.ModelInfo.compatible = lambda self: True
  names = lambda theirs: [m.name for m, _, _, _ in ai.opponents('MARIO', theirs)]
  assert all(ai.FAYNT.name in names(character) for character in ai.CHARACTERS) and names('ROY') == [*FAYNTS, ai.FAYNT.name]
  assert names('FOX') == [ai.REYN.name] * len(ai.ORDERS) + ['super-gm', *FAYNTS, 'gm', ai.FAYNT.name] and names('NESS') == [*FAYNTS, 'ness', ai.FAYNT.name]
  assert all(len(m.sha256) == 64 and m.url.endswith(f'/{m.name}.onnx') for m in [*ai.FRISSON, ai.REYN])

  # Difficulties: by ELO, better one trained against yours; a missing one is left out, but there is always an impossible one
  def ladder(**elos):
    saved.write_text(json.dumps({'models': [{'sha256': name, 'ratings': {'FOX': elo}} for name, elo in elos.items()]}))
    entries[:] = [models.ModelInfo(name, '', name, 1, 1, 1, 'RL', ['FOX'], ['MARIO'] if name.startswith('mine') else [], 21) for name in elos]
    return {level: x[0].name for level, x in ai.levels(ai.opponents('MARIO', 'FOX')).items()}
  assert ladder(a=700, b=1100, c=1300, d=1500, e=2300, f=2700, g=3300) == dict(easy='a', medium='d', hard='e', impossible='g')
  assert ladder(a=1500, mine=1850, b=3300, mine2=2700) == dict(medium='mine', impossible='mine2')
  assert ladder(a=2300) == dict(hard='a', impossible=ai.FAYNT.name)

  # A player: one line, first, with the best model against yours. Those who asked to be left out never appear
  zain = [name for name in ai.PLAYERS['Zain'] if name not in ai.PLAYERS['Kodorin']][:2]
  entries[:] = [published(zain[0], ['MARTH']), models.ModelInfo(zain[1], '', zain[1], 1, 1, 1, 'RL', ['MARTH'], ['MARIO'], 21)]
  assert [(m.name, player) for m, _, _, player in ai.opponents('MARIO', 'MARTH')][0] == (zain[1], 'Zain')
  assert [player for _, _, _, player in ai.opponents('MARIO', 'MARTH')] == ['Zain', *ai.ORDERS, None, None, *[None] * len(ai.FRISSON)]
  assert not {'Hungrybox', 'Mang0', 'Wizzrobe', 'M2K', 'OkayP', 'Plup', 'Medz'} & set(ai.PLAYERS)

# A newer release, betas included; never a draft, a strange tag or an error
def releases(*tags):
  ai.urllib.request.urlopen = lambda *a, **k: io.BytesIO(json.dumps([dict(tag_name=tag, draft=tag.endswith('draft')) for tag in tags]).encode())
  return ai.newer()


major, minor, patch = map(int, ai.VERSION.split('.'))
assert releases('v0.1.0-beta', f'v{ai.VERSION}-beta', f'v{major}.{minor}.{patch + 1}-draft', 'v99.0.0/../x') is None and releases() is None
assert releases(f'v{major}.{minor}.{patch + 1}-beta', f'v{major}.{minor + 10}.0-beta', 'v0.2.0') == f'v{major}.{minor + 10}.0-beta'
for answer in (b'<html>', b'{"message": "rate limit"}'):
  ai.urllib.request.urlopen = lambda *a, **k: io.BytesIO(answer)
  assert ai.newer() is None
def offline(*a, **k):
  raise OSError
ai.urllib.request.urlopen = offline
assert ai.newer() is None

# ELO: 1-1 is the rating of the AI, 3-1 is 191 more, and without a win (or a loss) there is only one end
assert ai.elo([[1500, 1], [1500, 0]])[0] == 1500 and ai.elo([[1500, 1]] * 3 + [[1500, 0]])[0] == 1690
assert ai.elo([[1500, 0]] * 5)[1] == ai.SCALE[0] and ai.elo([[1500, 1]] * 5)[2] == ai.SCALE[-1]
# Pretend players of known ELO against AIs around them: the range has to hold it about 95% of the time
chance, inside = random.Random(1), 0
for _ in range(200):
  mine = chance.randint(800, 2800)
  results = [[theirs, int(chance.random() < 1 / (1 + 10 ** ((theirs - mine) / 400)))] for theirs in (mine + chance.randint(-400, 400) for _ in range(30))]
  _, low, high = ai.elo(results)
  inside += low - 10 <= mine <= high + 10
assert .92 <= inside / 200 <= .99, inside
print('ok')
