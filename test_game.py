"""Run with: python test_game.py"""
import configparser
import itertools
import os
import pathlib
import re
import shutil
import tempfile
import threading
import types

import ai
import clips
import coach
import game
import melee_iso

# The program and the game must agree on where everything is in `mail`
source = (melee_iso.CODE.parent / 'christmasrest.c').read_text()
body = source[:source.index('} mail =')].rpartition('struct {')[2]
names = re.findall(r'\w+', re.sub(r'//.*|\b(u32|int)\b|magic\[2\]', '', body[:body.index('char line')]))
assert names == list(game.Mail.FIELDS), names
for name, value in (('LINES', game.LINES), ('WIDTH', game.WIDTH), ('DRILLS_MAX', game.DRILLS), ('OWN', game.OWN), ('PLAN', game.PLAN), ('VIDEO', 2)):
  assert re.search(rf'\b{name} = {value}\b', source), name

# The practice plan sends you to the exercises it means
drills = (melee_iso.CODE.parent / 'drills.c').read_text()
drills = re.findall(r'^  \{(?:BOTH\(|\{)"([^"]+)"', drills[drills.index('static const Drill DRILLS[] = {'):], re.M)
assert {kind: drills[n] for kind, n in game.EXERCISES.items() if n != game.OWN} == {
    'l-cancel': 'L-cancel', 'tech': 'Tech', 'recovery': 'AI: recover', 'neutral': 'AI: first hit', 'combos': 'AI: landing'}
weeks = {'2026-12-14': dict(cancels=5, landings=50, techs=1, falls=5, damage=300., openings=20, helpless=2, deaths=20),
         '2026-12-21': dict(cancels=30, landings=60, techs=9, falls=30, damage=500., openings=25, helpless=3, deaths=30)}
for coach.spanish in (False, True):
  tips = [(kind, '', short) for kind in game.EXERCISES for short in [coach.t('Fell helpless: {} of {} stocks', 100, 200)]]
  for some in ([], tips[:1], tips + tips, *itertools.permutations(tips)):
    rows = game.practice_plan(some, weeks)
    assert rows[0][0] is not None and len(rows) <= game.LINES and all(len(game.plain(text)) < game.WIDTH for _, text in rows), rows
    assert [e for e, _ in rows].count(game.OWN) == 1
  assert game.practice_plan(tips[:1], weeks)[2][1].strip() == coach.t('Since {}: from {:.0f} to {:.0f}', '14/12', 10, 50)
  report = game.wrap(game.progress_report(weeks, {'2026-12-21': 1240}))
  assert '  14/12 ----- 10' in report and f"  21/12 {'-' * 26} 1240" in report and all(len(line) < game.WIDTH for line in report), report
  assert sum(line.startswith('  14/12') for line in report) == 3  # too few falls that week to say anything
  assert len(game.wrap(game.progress_report({}, {}))) == 2
coach.spanish = False
values = [(coach.week(1.8e9 + 7 * 86400 * n), n) for n in range(12)]
assert game.chart('X', values).count('/') == game.WEEKS and values[0][0] == '2027-01-11'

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

menu = lambda: types.SimpleNamespace(menu_state=game.melee.Menu.CHARACTER_SELECT, frame=0)


def fight(frame, **stocks):
  players = {int(port[1:]): types.SimpleNamespace(stock=n) for port, n in stocks.items()}
  return types.SimpleNamespace(menu_state=game.melee.Menu.IN_GAME, frame=frame, players=players)


class Agent:
  stopped, seen, set_controller = False, 0, lambda self, pad: None

  def step(self, frame):
    assert set(frame.players) == {1, 2}  # the real one fails too
    self.seen += 1

  def stop(self):
    self.stopped = True


def play(g, *frames):
  """Game.run with these frames instead of Dolphin."""
  left = iter(frames)
  def next_gamestate():
    for frame in left:
      return frame() if callable(frame) else frame
    raise game.Closed
  pad = types.SimpleNamespace(release_all=lambda: None)
  console = types.SimpleNamespace(_process=types.SimpleNamespace(pid=0))
  game.dolphin_lib.Dolphin = lambda **options: types.SimpleNamespace(next_gamestate=next_gamestate, controllers={game.AI: pad}, console=console)
  game.Mail, g.answer_all = lambda pid: g.mail, lambda: None
  try:
    g.run()
  except game.Closed:
    pass


with tempfile.TemporaryDirectory() as folder:
  g = game.Game(dict(data=folder, dolphin='', iso='', replays=''))
  g.mail = {'ask': game.LOAD}
  first = dict(p1=4, p2=4)
  # The match you asked for counts; the Versus after it is not the AI's, and may have nobody in port 2
  agent = Agent()
  g.next_agent = agent, ('fox', 1500)
  play(g, menu(), fight(-123, **first), fight(-122, p1=0, p2=2), menu(), fight(-123, p1=4, p3=4), fight(-122, p1=0, p3=1), menu(),
       fight(-123, **first), fight(-122, p1=3, p2=0), menu())
  assert g.progress['games'] == {'fox': [0, 1]} and agent.seen == 2 and agent.stopped
  # You went back while it was loading, and then played a Versus
  assert g.progress['elo'] == [[1500, 0]]
  agent, g.mail['ask'] = Agent(), 0
  g.next_agent = agent, ('fox', 1500)
  play(g, fight(-123, **first), fight(-122, p1=0, p2=2), menu())
  assert g.progress['games'] == {'fox': [0, 1]} and not agent.seen

  # Your ELO: only the last games against AIs that have one
  g.mail['ask'], g.progress['elo'] = game.LOAD, [[1000, 0]] * game.RECENT
  for rating in (2000, None):
    g.next_agent = Agent(), ('sheik', rating)
    play(g, fight(-123, **first), fight(-122, p1=1, p2=0), menu())
  assert g.progress['elo'] == [[1000, 0]] * (game.RECENT - 1) + [[2000, 1]] and g.progress['games']['sheik'] == [2, 0]
  for coach.spanish in (False, True):
    for results in ([[470, 0]], [[3375, 1]], [[1500, 1], [1500, 0]], [[3375, 1], [3375, 0]] * 25):
      line = game.t(f'Your ELO: {game.my_elo(results)}. +: knows yours', f'Tu ELO: {game.my_elo(results)}. +: vs el tuyo')
      assert len(line) < game.WIDTH and game.my_elo(results) in ' '.join(game.wrap(game.elo_report(results))), line
    assert 'ELO' in game.elo_report([])
  coach.spanish = False

  # The ELO of the week, once there is a win and a loss
  g.progress['elo'], g.progress['elo_weeks'] = [], {}
  for stocks, weeks in ((dict(p1=1, p2=0), []), (dict(p1=0, p2=1), [1500])):
    g.next_agent = Agent(), ('fox', 1500)
    play(g, fight(-123, **first), fight(-122, **stocks), menu())
    assert list(g.progress['elo_weeks'].values()) == weeks, g.progress['elo_weeks']

  # Three threads save the progress, and a full disk does not end the game
  failed = []
  game.logging.exception = failed.append
  threads = [threading.Thread(target=lambda: [g.save() for _ in range(50)]) for _ in range(3)]
  [thread.start() for thread in threads]
  [thread.join() for thread in threads]
  assert not failed and game.Game(dict(data=folder)).progress == g.progress
  g.progress_file = pathlib.Path(folder) / 'missing/progress.json'
  g.save()
  assert len(failed) == 1

  # An exercise takes the best AI you have: Faynt has no rating, so only when there is nothing else. In the match you are port 1
  model = lambda name: types.SimpleNamespace(name=name, sha256=name)
  rows = [(model('weak'), 1000, False, None), (model('strong'), 2000, False, None), (model('best'), 3000, False, None), (model('faynt'), None, False, None)]
  built, have = [], {'weak', 'strong', 'faynt'}
  ai.opponents = lambda *a, **k: rows
  game.models.downloaded_path = lambda m: m.name if m.name in have else None
  game.models.download = lambda m, progress: m.name
  game.eval_lib.build_agent = lambda **k: built.append(k) or types.SimpleNamespace(start=lambda: None, stop=lambda: None)
  g.mail, g.asked = types.SimpleNamespace(say=lambda text: None), 1
  g.load('FOX', 'FOX', -1, 3)
  assert g.next_agent[1] == ('strong', None)  # an exercise does not count for your ELO
  g.load('FOX', 'FOX', 2, 3)
  assert g.next_agent[1] == ('best', 3000) and built.pop()
  # The whole list starts with the row that goes back to the short one
  assert [name for name, x in game.listed(rows, 0) if x] == ['Easy', 'Hard', 'Impossible']
  assert [x for _, x in game.listed(rows, 1)] == [None, *rows] and all(game.listed(rows, n)[at][0][0] == '(' for n, at in ((0, 3), (1, 0)))
  g.load('FOX', 'FOX', 1 << 16 | 2, 3)
  assert g.next_agent[1] == ('strong', 2000) and built.pop()
  have -= {'weak', 'strong'}
  g.progress['model'] = {}
  g.load('FOX', 'FOX', -1, 3)
  assert [b['path'] for b in built] == ['strong', 'faynt'] and all(b['opponent_port'] == 1 for b in built), built

# What you have to install fits in the game's screen
os.environ['APPDATA'], which, shutil.which = 'C:/nothing', shutil.which, lambda *a, **k: None
for coach.spanish in (False, True):
  for find in (clips.find_ffmpeg, lambda: clips.private_dolphin('')):
    try:
      raise AssertionError(find())
    except clips.Missing as e:
      assert len(game.plain(str(e))) < game.WIDTH, e
shutil.which = which

# The copy of the playback Dolphin is made again if the game was closed in the middle
with tempfile.TemporaryDirectory() as folder:
  os.environ['APPDATA'] = folder
  config = pathlib.Path(folder) / 'Slippi Launcher/playback/User/Config'
  config.mkdir(parents=True)
  (config.parents[1] / 'Slippi Dolphin.exe').write_text('')
  for name in clips.SETTINGS:
    (config / name).write_text('Volume = 25\n')
  copytree = shutil.copytree
  def closed(source, target, **k):
    pathlib.Path(target).mkdir()
    shutil.copy2(source / 'Slippi Dolphin.exe', target)
    raise KeyboardInterrupt
  shutil.copytree = closed
  try:
    clips.private_dolphin(folder)
  except KeyboardInterrupt:
    shutil.copytree = copytree
  assert (clips.private_dolphin(folder) / 'User/Config/Dolphin.ini').read_text() == 'Volume = 0\n'
print('ok')
