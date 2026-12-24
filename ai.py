"""Local games against phillip, vladfi1's AI (https://github.com/vladfi1/slippi-ai)."""
import json
import os
import subprocess

import melee
import onnxruntime
from slippi_ai import models, onnx_policies, session, utils
from slippi_ai.gui import runner

CHARACTERS = {
    'FOX': 'Fox', 'FALCO': 'Falco', 'MARTH': 'Marth', 'SHEIK': 'Sheik', 'JIGGLYPUFF': 'Jigglypuff', 'PEACH': 'Peach',
    'CPTFALCON': 'Captain Falcon', 'POPO': 'Ice Climbers', 'PIKACHU': 'Pikachu', 'YOSHI': 'Yoshi', 'SAMUS': 'Samus',
    'LUIGI': 'Luigi', 'DOC': 'Dr. Mario', 'GANONDORF': 'Ganondorf', 'MARIO': 'Mario', 'DK': 'Donkey Kong',
    'LINK': 'Link', 'YLINK': 'Young Link', 'NESS': 'Ness', 'BOWSER': 'Bowser', 'KIRBY': 'Kirby', 'MEWTWO': 'Mewtwo',
    'ZELDA': 'Zelda', 'PICHU': 'Pichu', 'GAMEANDWATCH': 'Game & Watch', 'ROY': 'Roy'}

WITHOUT_AI = ['Bowser', 'Kirby', 'Mewtwo', 'Zelda', 'Pichu', 'Game & Watch', 'Roy']  # nobody has published one yet


def _without_account(run):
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


def _play(config, stop_event, log_queue):
  onnxruntime.disable_telemetry_events()
  melee.Console.run = _without_account(melee.Console.run)
  _session_main(config, stop_event, log_queue)


_session_main = runner._child_main
runner._child_main = _play  # SessionProcess starts whatever this is


def opponents(mine, theirs, refresh=True):
  """(model, rating or None, trained against `mine`) for every AI that plays `theirs`, easiest first."""
  index = models.get_index(refresh=refresh)
  ratings = {}
  for entry in json.loads(models.saved_index_path().read_text(encoding='utf-8'))['models']:
    ratings[entry['sha256']] = (entry.get('ratings') or {}).get(theirs)
  found = [(m, ratings.get(m.sha256), mine in m.opponents) for m in index.models
           if theirs in m.characters and m.compatible()]
  return sorted(found, key=lambda x: (x[1] is None, x[1] or 0, x[0].name))


def dolphin_running():
  tasks = subprocess.run(['tasklist', '/FO', 'CSV', '/NH'], capture_output=True, text=True, errors='replace',
                         creationflags=subprocess.CREATE_NO_WINDOW).stdout
  return any('dolphin' in line.split('","')[0].lower() for line in tasks.splitlines())


def configure(dolphin_path, iso, model_path, delay, character, replays):
  """You are port 1, the AI is port 2."""
  players = {port: utils.map_nt(lambda flag: flag.default, session.player_flags()) for port in session.PORTS}
  players[1]['type'] = 'human'
  players[2].update(type='ai', character=melee.Character[character])
  players[2]['ai']['path'] = model_path
  players[2]['ai']['onnx']['providers'] = [onnx_policies.CPU]
  config = session.default_dolphin_config()
  config.path, config.iso = dolphin_path, iso
  config.online_delay = min(config.online_delay, delay)
  config.copy_home_directory, config.fullscreen = True, None  # keep the player's controller and video settings
  config.save_replays, config.replay_dir = True, str(replays)
  return session.SessionConfig(players=players, dolphin=config)


def start(*args):
  return runner.SessionProcess(configure(*args))
