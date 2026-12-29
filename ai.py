"""Local games against phillip, vladfi1's AI (https://github.com/vladfi1/slippi-ai)."""
import http.client
import json
import math
import os
import pathlib
import re
import subprocess
import urllib.request

from slippi_ai import models, session
from slippi_ai.gui import runner

VERSION = '0.9.0'
REPO = 'ElMishaAD/ChristmasRest'
CHARACTERS = {
    'FOX': 'Fox', 'FALCO': 'Falco', 'MARTH': 'Marth', 'SHEIK': 'Sheik', 'JIGGLYPUFF': 'Jigglypuff', 'PEACH': 'Peach',
    'CPTFALCON': 'Captain Falcon', 'POPO': 'Ice Climbers', 'PIKACHU': 'Pikachu', 'YOSHI': 'Yoshi', 'SAMUS': 'Samus',
    'LUIGI': 'Luigi', 'DOC': 'Dr. Mario', 'GANONDORF': 'Ganondorf', 'MARIO': 'Mario', 'DK': 'Donkey Kong',
    'LINK': 'Link', 'YLINK': 'Young Link', 'NESS': 'Ness', 'BOWSER': 'Bowser', 'KIRBY': 'Kirby', 'MEWTWO': 'Mewtwo',
    'ZELDA': 'Zelda', 'PICHU': 'Pichu', 'GAMEANDWATCH': 'Game and Watch', 'ROY': 'Roy'}


def frisson(name, release, size, sha256, characters=CHARACTERS):
  return models.ModelInfo(
      name=name, url=f'https://github.com/ElMishaAD/ChristmasRest/releases/download/{release}/{name}.onnx', sha256=sha256, size=size,
      format_version=1, batch_size=1, agent_type='RL', characters=list(characters), opponents=[], delay=0)


# Frisson Labs' AIs, the only ones that play everybody. We converted them to phillip's format, so our releases serve them.
FAYNT = frisson('faynt-10m-d0', 'v0.8.0-beta', 41616542, '8635666aeec3ad8fc5b94b33d5e65a176262fe073012dab1aeb3884e6e69df7d')
# Faynt that also obeys an order. Its authors measured the orders with these four characters.
REYN = frisson('reyn-26c-d0', 'v0.8.3-beta', 45320088, '0654c24a7091c46a4274a842958e1deb1ba1d432014dc94e3e9e0c2fea750d37',
               ['FOX', 'FALCO', 'MARTH', 'MARIO'])
FRISSON = [
    FAYNT,
    frisson('faynt-10m-base-d0', 'v0.8.3-beta', 41616532, '2e34f81357b0d4f94a6d1e57d97334e92b11ff79abe846636fb259de636c9c57'),
    frisson('faynt-10m-expert-d0', 'v0.8.3-beta', 41616534, '619082e0debb0f09c1028326d36b57bd6db7d1d520b3c3d7416f2e00a14bbd33'),
    frisson('faynt-75m-d0', 'v0.8.3-beta', 94130789, 'c0f9dcb81a44520b05a1164e142744eb2d7158f0282d8c1d718287d5074096a0'),
    frisson('faynt-75m-expert-d0', 'v0.8.3-beta', 94160160, '95bf9e2dc954e98a54915dfb072bb53393bc8c0bd234b8adedf9cbe10c047fa4')]
# The orders that change how it plays, measured in the game, by the names they have inside the model, and in Spanish. Out because we could not see
# them: defensive, grounded, tech chase and ledge stall.
ORDERS = {'pressure': 'agresivo', 'lasers': 'laseres', 'grabs': 'agarres', 'dash dance': 'dash dance', 'platforms': 'plataformas',
          'airborne': 'por el aire'}

# player: the models whose author trained them to play like that player too. It comes from the models' own metadata.
# Hungrybox, Mang0, Wizzrobe, M2K and others asked not to be in any AI: never add them.
PLAYERS = json.loads(pathlib.Path(__file__).with_name('players.json').read_text(encoding='utf-8'))


SCALE = range(0, 5001, 10)  # the published AIs go from 470 to 3400


def without_account(run):
  """Deletes the Slippi login from the temporary Dolphin folder, so a bot can never go online."""
  def wrapped(console, *args, **kwargs):
    home = console._get_dolphin_home_path()
    # Never the player's own folder: libmelee always plays from a temporary copy.
    if not console.temp_dir or not os.path.abspath(home).startswith(os.path.abspath(console.temp_dir)):
      raise RuntimeError('Expected a temporary Dolphin folder.')
    for folder, _, files in os.walk(home):
      if 'user.json' in files:
        os.remove(os.path.join(folder, 'user.json'))
    return run(console, *args, **kwargs)
  return wrapped


def _serve(config, stop_event, log_queue):
  import game  # only the game's own process needs it
  session.run_session = game.serve
  _session_main(config, stop_event, log_queue)


_session_main = runner._child_main
runner._child_main = _serve  # SessionProcess starts whatever this is


def opponents(mine, theirs, refresh=True):
  """(model, rating or None, trained against `mine`, player or order or None) for every AI that plays `theirs`:
  the ones that play like someone, each with its best model, the ones that obey an order, and then all of them, easiest first."""
  index = models.get_index(refresh=refresh)
  ratings = {}
  for entry in json.loads(models.saved_index_path().read_text(encoding='utf-8'))['models']:
    ratings[entry['sha256']] = (entry.get('ratings') or {}).get(theirs)
  found = [(m, ratings.get(m.sha256), mine in m.opponents, None) for m in [*index.models, *FRISSON]
           if theirs in m.characters and m.compatible()]
  # An exercise without a rated AI takes the last one: Faynt's lightest with the best results
  found.sort(key=lambda x: (x[1] is None, x[1] or 0, x[0] is FAYNT, x[0].name))
  styles = []
  for player, names in PLAYERS.items():
    able = [x for x in found if x[0].name in names]
    if able:
      styles.append(max(able, key=lambda x: (x[2], x[1] or 0))[:3] + (player,))
  if theirs in REYN.characters:
    styles += [(REYN, None, False, order) for order in ORDERS]
  return styles + found


LEVELS = (('easy', 0, 0), ('medium', 1200, 1550), ('hard', 1900, 2250), ('impossible', 2600, 9999))  # lowest and ideal ELO of each, our choice


def levels(found):
  """{difficulty: one of the AIs that `opponents` found}, better one trained against your character. A character may lack some."""
  chosen = {}
  for name, low, ideal in LEVELS:
    high = min((l for _, l, _ in LEVELS if l > low), default=math.inf)
    able = [x for x in found if x[3] is None and x[1] is not None and low <= x[1] < high]
    if able:
      chosen[name] = min(able, key=lambda x: (not x[2], abs(x[1] - ideal)))
  # Without a strong one it is Faynt, which reacts instantly; nobody has published its ELO
  return chosen if 'impossible' in chosen else chosen | {'impossible': next(x for x in found if x[0] is FAYNT)}


def elo(results):
  """(ELO, lowest, highest) that explain these [rating of the AI, 1 if you won it or 0], with 95% confidence. Without a win there is no
  lowest, and without a loss no highest: then that end is the one of SCALE."""
  def likelihood(mine):
    return -sum(math.log1p(10 ** ((theirs - mine if won else mine - theirs) / 400)) for theirs, won in results)
  scores = {mine: likelihood(mine) for mine in SCALE}
  best = max(scores, key=scores.get)
  possible = [mine for mine in SCALE if scores[mine] > scores[best] - 1.92]
  return best, possible[0], possible[-1]


def newer():
  """The tag of the newest release if it is newer than this one; None if not, or without internet."""
  number = lambda tag: tuple(map(int, re.findall(r'\d+', tag)[:3]))
  request = urllib.request.Request(f'https://api.github.com/repos/{REPO}/releases?per_page=10', headers={'User-Agent': 'ChristmasRest'})
  try:
    with urllib.request.urlopen(request, timeout=5) as answer:
      tags = [r['tag_name'] for r in json.load(answer) if not r['draft'] and re.fullmatch(r'v\d+\.\d+\.\d+[a-z-]*', r['tag_name'])]
  except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError):
    return None
  newest = max(tags, key=number, default=None)
  return newest if newest and number(newest) > number(VERSION) else None


def dolphin_running():
  tasks = subprocess.run(['tasklist', '/FO', 'CSV', '/NH'], capture_output=True, text=True, errors='replace',
                         creationflags=subprocess.CREATE_NO_WINDOW).stdout
  return any('dolphin' in line.split('","')[0].lower() for line in tasks.splitlines())


def start(**config):
  """dolphin, iso (ours), melee (the player's), replays, data: paths; spanish."""
  return runner.SessionProcess(config)
