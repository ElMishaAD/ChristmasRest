"""Local games against phillip, vladfi1's AI (https://github.com/vladfi1/slippi-ai)."""
import json
import math
import os
import pathlib
import subprocess

from slippi_ai import models, session
from slippi_ai.gui import runner

CHARACTERS = {
    'FOX': 'Fox', 'FALCO': 'Falco', 'MARTH': 'Marth', 'SHEIK': 'Sheik', 'JIGGLYPUFF': 'Jigglypuff', 'PEACH': 'Peach',
    'CPTFALCON': 'Captain Falcon', 'POPO': 'Ice Climbers', 'PIKACHU': 'Pikachu', 'YOSHI': 'Yoshi', 'SAMUS': 'Samus',
    'LUIGI': 'Luigi', 'DOC': 'Dr. Mario', 'GANONDORF': 'Ganondorf', 'MARIO': 'Mario', 'DK': 'Donkey Kong',
    'LINK': 'Link', 'YLINK': 'Young Link', 'NESS': 'Ness', 'BOWSER': 'Bowser', 'KIRBY': 'Kirby', 'MEWTWO': 'Mewtwo',
    'ZELDA': 'Zelda', 'PICHU': 'Pichu', 'GAMEANDWATCH': 'Game and Watch', 'ROY': 'Roy'}

# Frisson Labs' AI, the only one that plays everybody. We converted it to phillip's format, so our releases serve it.
FAYNT = models.ModelInfo(
    name='faynt-10m-d0', url='https://github.com/ElMishaAD/ChristmasRest/releases/download/v0.8.0-beta/faynt-10m-d0.onnx',
    sha256='8635666aeec3ad8fc5b94b33d5e65a176262fe073012dab1aeb3884e6e69df7d', size=41616542, format_version=1,
    batch_size=1, agent_type='RL', characters=list(CHARACTERS), opponents=[], delay=0)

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
  """(model, rating or None, trained against `mine`, player or None) for every AI that plays `theirs`:
  the ones that play like someone, each with its best model, and then all of them, easiest first."""
  index = models.get_index(refresh=refresh)
  ratings = {}
  for entry in json.loads(models.saved_index_path().read_text(encoding='utf-8'))['models']:
    ratings[entry['sha256']] = (entry.get('ratings') or {}).get(theirs)
  found = [(m, ratings.get(m.sha256), mine in m.opponents, None) for m in [*index.models, FAYNT]
           if theirs in m.characters and m.compatible()]
  found.sort(key=lambda x: (x[1] is None, x[1] or 0, x[0].name))
  styles = []
  for player, names in PLAYERS.items():
    able = [x for x in found if x[0].name in names]
    if able:
      styles.append(max(able, key=lambda x: (x[2], x[1] or 0))[:3] + (player,))
  return styles + found


def elo(results):
  """(ELO, lowest, highest) that explain these [rating of the AI, 1 if you won it or 0], with 95% confidence. Without a win there is no
  lowest, and without a loss no highest: then that end is the one of SCALE."""
  def likelihood(mine):
    return -sum(math.log1p(10 ** ((theirs - mine if won else mine - theirs) / 400)) for theirs, won in results)
  scores = {mine: likelihood(mine) for mine in SCALE}
  best = max(scores, key=scores.get)
  possible = [mine for mine in SCALE if scores[mine] > scores[best] - 1.92]
  return best, possible[0], possible[-1]


def dolphin_running():
  tasks = subprocess.run(['tasklist', '/FO', 'CSV', '/NH'], capture_output=True, text=True, errors='replace',
                         creationflags=subprocess.CREATE_NO_WINDOW).stdout
  return any('dolphin' in line.split('","')[0].lower() for line in tasks.splitlines())


def start(**config):
  """dolphin, iso (ours), melee (the player's), replays, data: paths; spanish."""
  return runner.SessionProcess(config)
