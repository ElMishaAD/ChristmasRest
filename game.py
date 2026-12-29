"""Everything the game asks for from its own menu: AIs, downloads and the replay coach.

Runs in its own process. It opens the ChristmasRest ISO in Dolphin and talks with iso/christmasrest.c through a small block of the
game's memory, `mail`: the game leaves a question there and this answers it.
"""
import argparse
import configparser
import contextlib
import ctypes
import io
import json
import logging
import os
import pathlib
import shutil
import struct
import tempfile
import textwrap
import threading
import time
import unicodedata
from collections import Counter
from ctypes import wintypes

import melee
import onnxruntime
from melee.slippstream import EnetDisconnected
from slippi_ai import dolphin as dolphin_lib
from slippi_ai import eval_lib, models, onnx_policies, session, utils

import ai
import clips
import coach
import melee_iso

LINES, WIDTH, DRILLS = 12, 46, 100  # like christmasrest.c
MODELS, LOAD, COACH, CLIPS = 1, 2, 3, 4
DONE, WORKING, FAILED = 0, 1, 2
HUMAN, AI = 1, 2  # ports
PROGRESS, PLAN = 3, 4  # pages of the coach, after the reports of Slippi and of the AI and the videos
OWN = 200  # like christmasrest.c: the exercise of your character with the shortest streak
EXERCISES = {'l-cancel': 0, 'tech': 9, 'recovery': 19, 'neutral': 20, 'combos': 21, 'punishes': OWN}  # their place in DRILLS, in drills.c
WEEKS = 8  # in each chart
RECENT = 50  # games for your ELO: you improve, so the old ones stop counting


class Closed(Exception):
  """The game is not there any more."""


class _Region(ctypes.Structure):
  _fields_ = [('base', ctypes.c_ulonglong), ('_', ctypes.c_ulonglong), ('_p', wintypes.DWORD), ('_i', wintypes.WORD),
              ('size', ctypes.c_ulonglong), ('state', wintypes.DWORD), ('protect', wintypes.DWORD), ('type', wintypes.DWORD)]


class Mail:
  FIELDS = {name: 8 + 4 * i for i, name in enumerate((
      'spanish', 'character', 'rival', 'beat', 'ask', 'mine', 'theirs', 'item', 'port', 'ask_id', 'answer_id', 'state', 'total', 'update'))}
  LINE = 8 + 4 * len(FIELDS)
  ROWS = LINE + WIDTH
  BEST = (ROWS + LINES * WIDTH + 3) // 4 * 4
  PLAN = BEST + 4 * DRILLS

  def __init__(self, pid):
    k = self.kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    k.OpenProcess.restype = wintypes.HANDLE
    k.VirtualQueryEx.argtypes = [wintypes.HANDLE, ctypes.c_ulonglong, ctypes.c_void_p, ctypes.c_size_t]
    for f in (k.ReadProcessMemory, k.WriteProcessMemory):
      f.argtypes = [wintypes.HANDLE, ctypes.c_ulonglong, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p]
    self.process = k.OpenProcess(0x438, False, pid)  # query, read and write
    self.at = None
    self.offset = melee_iso.BASE - 0x80000000 + melee_iso.CODE.read_bytes().index(melee_iso.MAIL)

  def _read(self, at, size):
    data = ctypes.create_string_buffer(size)
    return data.raw if self.kernel.ReadProcessMemory(self.process, at, data, size, None) else b''

  def find(self):
    """The game's 24 MB, in Dolphin's memory. They appear a moment after Dolphin opens."""
    region, at = _Region(), 0
    while self.kernel.VirtualQueryEx(self.process, at, ctypes.byref(region), ctypes.sizeof(region)):
      if region.type == 0x40000 and region.size >= 0x1800000 and self._read(region.base + self.offset, 8) == melee_iso.MAIL:
        self.at = region.base + self.offset
        return True
      at = region.base + region.size
    return False

  def read(self, offset, size):
    data = self._read(self.at, 8) == melee_iso.MAIL and self._read(self.at + offset, size)
    if not data:
      raise Closed
    return data

  def write(self, offset, data):
    if not self.kernel.WriteProcessMemory(self.process, self.at + offset, data, len(data), None):
      raise Closed

  def __getitem__(self, name):
    return struct.unpack('>i', self.read(self.FIELDS[name], 4))[0]

  def __setitem__(self, name, value):
    self.write(self.FIELDS[name], struct.pack('>i', value))

  def say(self, text):
    self.write(self.LINE, plain(text)[:WIDTH - 1].encode().ljust(WIDTH, b'\0'))

  def rows(self, rows):
    self.write(self.ROWS, b''.join(plain(r)[:WIDTH - 1].encode().ljust(WIDTH, b'\0') for r in rows).ljust(LINES * WIDTH, b'\0'))

  def best(self, values=None):
    if values is None:
      return list(struct.unpack(f'>{DRILLS}i', self.read(self.BEST, 4 * DRILLS)))
    self.write(self.BEST, struct.pack(f'>{DRILLS}i', *values))

  def plan(self, exercises):
    """Which exercise goes in each row; None for a row of text."""
    self.write(self.PLAN, struct.pack(f'>{LINES}i', *(-1 if e is None else e for e in [*exercises, *[None] * LINES][:LINES])))


def plain(text):
  """The game's font only has letters, numbers and $()+,-./:<>_~"""
  text = unicodedata.normalize('NFKD', text.replace('%', '/100')).encode('ascii', 'ignore').decode()
  return text.translate(str.maketrans('[]{};*|&=!#', '()(),+/+:. ', '?"\'@^`\\'))


def t(english, spanish):
  return spanish if coach.spanish else english


def label(model, player):
  if model.name == ai.REYN.name:
    return 'Reyn: ' + t(player, ai.ORDERS[player])
  return t('like ', 'como ') + player if player else model.name


def listed(found, everything):
  """(text, AI) of each row of the list. The one in brackets, without AI, changes between the short list and the whole one."""
  names = dict(easy=t('Easy', 'Facil'), medium=t('Medium', 'Medio'), hard=t('Hard', 'Dificil'), impossible=t('Impossible', 'Imposible'))
  named = [(label(x[0], x[3]), x) for x in found]
  if everything:
    return [(t('(See fewer AIs)', '(Ver menos IAs)'), None), *named]
  return [*((names[level], x) for level, x in ai.levels(found).items()), (t(f'(See all {len(found)} AIs)', f'(Ver las {len(found)} IAs)'), None),
          *(row for row in named if row[1][3])]


def key(model, player):
  return f'{model.sha256}:{player}' if player else model.sha256


def my_elo(results):
  elo, low, high = ai.elo(results)
  if low == ai.SCALE[0]:
    return t(f'under {high}', f'menos de {high}')
  if high == ai.SCALE[-1]:
    return t(f'over {low}', f'mas de {low}')
  return f'{elo} ({low}-{high})'


def elo_report(results):
  title, note = t('YOUR ELO', 'TU ELO'), t('It is the scale of the ELO of the AIs, not a Slippi rank.', 'Es la escala del ELO de las IAs, no un rango de Slippi.')
  if not results:
    return f"{title}\n  {t('Finish a match against an AI with ELO and it appears here.', 'Termina una partida contra una IA con ELO y saldra aqui.')}\n\n"
  won = sum(won for _, won in results)
  advice = (t('You need a win: choose an AI with less ELO.', 'Te falta ganar alguna: elige una IA con menos ELO.') if not won else
            t('You need a loss: choose an AI with more ELO.', 'Te falta perder alguna: elige una IA con mas ELO.') if won == len(results) else
            t('The closer the AI is to your ELO, the more each match tells.', 'Cuanto mas cerca de tu ELO este la IA, mas afina cada partida.'))
  return (f"{title}\n  {my_elo(results)}\n  " + t(f'Your last {len(results)} matches against AIs with ELO: {won}-{len(results) - won}.',
          f'Tus ultimas {len(results)} partidas contra IAs con ELO: {won}-{len(results) - won}.') + f'\n  {advice}\n  {note}\n\n')


def chart(title, values):
  """[(monday, value)] as bars that start at zero."""
  highest = max(value for _, value in values) or 1
  return f'{title}\n' + ''.join(f"  {coach.short_day(monday)} {'-' * round(26 * value / highest)} {value:.0f}\n" for monday, value in values[-WEEKS:]) + '\n'


def progress_report(weeks, elo):
  charts = [chart(t('YOUR ELO AGAINST THE AI', 'TU ELO CONTRA LA IA'), sorted(elo.items()))] if elo else []
  for kind, (title, *_) in coach.METRICS.items():
    values = coach.by_week(weeks, kind)
    if values:
      charts.append(chart(coach.t(title), values))
  if not charts:
    return t('Play a few more games and your weeks will appear here.', 'Juega unas cuantas partidas mas y aqui saldran tus semanas.')
  return (t('Each line is a week, from its Monday. Weeks with few games are left out.', 'Cada linea es una semana, desde su lunes. Las de pocas partidas no salen.')
          + '\n\n' + ''.join(charts))


def practice_plan(tips, weeks):
  """[(exercise or None, text)]: up to four exercises, each with the reason, and how it has changed if it is known."""
  chosen, rows = {}, []
  for kind, _, short in tips:
    chosen.setdefault(EXERCISES[kind], (short, coach.trend(weeks, kind)))
  for extra in [e for e in chosen if e != OWN][3:]:  # with these and the one of your character, the screen is full
    del chosen[extra]
  chosen.setdefault(OWN, (t('The one of your character you do worst', 'El de tu personaje que peor llevas'), ''))
  for exercise, reasons in chosen.items():
    rows += [(exercise, ''), *((None, f'   {reason}') for reason in reasons if reason)]
  return rows


def wrap(report):
  lines = []
  for line in plain(report).splitlines():
    indent = ' ' * (len(line) - len(line.lstrip()))
    lines += textwrap.wrap(line, WIDTH - 2, subsequent_indent=indent + '  ') or ['']
  return lines


class Game:
  def __init__(self, config):
    self.config, self.agent, self.next_agent, self.playing, self.score = config, None, None, None, None
    self.index, self.reports, self.newest, self.slow, self.games, self.saving = None, {}, {}, None, [], threading.Lock()
    self.facts = {}  # what coach.run returned for each source
    self.progress_file = pathlib.Path(config['data']) / 'progress.json'
    try:
      self.progress = json.loads(self.progress_file.read_text(encoding='utf-8'))
    except (OSError, ValueError):
      self.progress = {}
    self.progress = {'best': [], 'characters': [], 'games': {}, 'model': {}, 'elo': [], 'elo_weeks': {}} | self.progress

  def save(self):
    unfinished = self.progress_file.with_suffix('.part')
    try:
      with self.saving:  # three threads come here
        unfinished.write_text(json.dumps(self.progress), encoding='utf-8')
        os.replace(unfinished, self.progress_file)
    except OSError:  # a full disk must not end the game
      logging.exception('Could not save the progress.')

  # The frames of the game, for the AI

  def run(self):
    options = session.default_dolphin_config()
    options.path, options.iso = self.config['dolphin'], self.config['iso']
    options.copy_home_directory, options.fullscreen = True, None  # keep the player's controller and video settings
    options.save_replays, options.replay_dir = True, self.config['replays']
    options.online_delay = 0  # it delays everybody's controller; the AIs that must wait do it themselves
    self.dolphin = dolphin_lib.Dolphin(
        players={HUMAN: dolphin_lib.Human(), AI: dolphin_lib.AI()}, **options.to_kwargs())
    self.dolphin._menuing_controllers = []  # our menu chooses the characters
    self.mail = Mail(self.dolphin.console._process.pid)
    threading.Thread(target=self.answer_all, daemon=True).start()
    pad = self.dolphin.controllers[AI]
    while True:
      frame = self.dolphin.next_gamestate()
      if dolphin_lib.is_menu_state(frame):
        self.finish()
        pad.release_all()
        continue
      if frame.frame == dolphin_lib.INITIAL_FRAME:
        self.finish()
        old, self.agent, self.playing = self.agent, None, None
        if old is not None:  # it was for the match before; this one may be a Versus, without it
          old.stop()
        if self.next_agent is not None and self.mail['ask'] == LOAD:
          (self.agent, self.playing), self.next_agent = self.next_agent, None
          self.agent.set_controller(pad)
        self.steps = []
      if self.agent is None:
        continue
      start = time.perf_counter()
      self.agent.step(frame)
      self.steps.append(time.perf_counter() - start)
      self.score = [int(frame.players[p].stock) for p in sorted(frame.players)]

  def finish(self):
    """Counts the last game, if somebody lost all their stocks."""
    score, self.score = self.score, None
    if not score or not self.playing:
      return
    slow = len(self.steps) > 600 and sum(self.steps[1:]) / len(self.steps) > 0.012
    self.slow = self.slow or slow
    if len(score) == 2 and (score[0] == 0) != (score[1] == 0):
      played, rating = self.playing
      games = self.progress['games'].setdefault(played, [0, 0])
      games[score[0] == 0] += 1
      if rating and not slow:  # an AI that is late plays worse than its rating
        self.progress['elo'] = [*self.progress['elo'], [rating, int(score[1] == 0)]][-RECENT:]
        elo, low, high = ai.elo(self.progress['elo'])
        if low > ai.SCALE[0] and high < ai.SCALE[-1]:  # without a win and a loss it is not known yet
          self.progress['elo_weeks'][coach.week(time.time())] = elo
      self.save()

  # The questions of the menu

  def answer_all(self):
    try:
      while not self.mail.find():
        if self.dolphin.console._process.poll() is not None:
          raise Closed
        time.sleep(.1)
      self.mail.best((self.progress['best'] + [0] * DRILLS)[:DRILLS])
      threading.Thread(target=self.beat, daemon=True).start()
      threading.Thread(target=self.look_for_update, daemon=True).start()
      answered = 0
      while True:
        asked = self.mail['ask_id']
        if asked != answered:
          self.answer(asked)
          answered = asked
        time.sleep(.01)
    except Closed:
      self.close()

  def look_for_update(self):
    if ai.newer():
      with contextlib.suppress(Closed):
        self.mail['update'] = 1

  def beat(self):
    """Tells the game we are here, and remembers its records and characters."""
    beat = 0
    with contextlib.suppress(Closed):
      while True:
        beat += 1
        self.mail['beat'] = beat
        best, characters = self.mail.best(), [self.mail['character'], self.mail['rival']]
        if any(best) and best != self.progress['best'] or characters != self.progress['characters']:
          self.progress.update(best=best, characters=characters)
          self.save()
        time.sleep(.5)

  def close(self):
    logging.info('The game was closed.')
    with contextlib.suppress(Exception):
      self.dolphin.console.stop()
    logging.shutdown()
    time.sleep(.3)  # for the last messages
    os._exit(0)

  def answer(self, asked):
    self.asked, order = asked, list(ai.CHARACTERS)
    what, item, port = self.mail['ask'], self.mail['item'], self.mail['port']
    mine, theirs = order[self.mail['mine']], order[self.mail['theirs']]
    job = {MODELS: self.list_models, LOAD: self.load, COACH: self.read_replays, CLIPS: self.make_clips}.get(what)
    if not job:
      return
    state = DONE
    try:
      job(mine, theirs, item, port)
    except Closed:
      raise
    except models.DownloadCancelled:
      return
    except clips.Missing as e:  # it already says what to do, and only just fits
      self.mail.say(str(e))
      state = FAILED
    except Exception as e:  # shown in the menu
      logging.exception('Could not answer the menu.')
      self.mail.say(t('Failed: ', 'Ha fallado: ') + str(e))
      state = FAILED
    if self.mail['ask_id'] == asked:
      self.mail['state'] = state
      self.mail['answer_id'] = asked

  def found(self, mine, theirs):
    try:
      return ai.opponents(mine, theirs, refresh=self.index is None)
    finally:
      self.index = True

  def list_models(self, mine, theirs, item, port):
    self.finish()
    found, first = self.found(mine, theirs), item & 0xFFFF
    shown, rows = listed(found, item >> 16), []
    for name, entry in shown[first:first + 10]:
      if not entry:
        rows.append(name)
        continue
      m, rating, knows, player = entry
      won, lost = self.progress['games'].get(key(m, player), (0, 0))
      status = t('ready', 'lista') if models.downloaded_path(m) else f'{m.size / 1e6:.0f}MB'
      rows.append(f"{'+' if knows else ' '}{name[:23]:<23}{'-' if rating is None else rating:>5} {f'{won}-{lost}':>5} {status}")
    self.mail.rows(rows)
    self.mail['total'] = len(shown)
    if self.slow:
      self.mail.say(t('The AI is too slow on this PC', 'La IA va demasiado lenta en este PC'))
      self.slow = None
    elif self.progress['elo']:
      self.mail.say(t(f'Your ELO: {my_elo(self.progress["elo"])}. +: knows yours', f'Tu ELO: {my_elo(self.progress["elo"])}. +: vs el tuyo'))
    else:
      self.mail.say(t(f'{len(found)} AIs. +: knows yours. d0: reacts instantly', f'{len(found)} IAs. +: vs el tuyo. d0: reaccion al acto'))

  def load(self, mine, theirs, item, port):
    found = self.found(mine, theirs)
    if item >= 0:
      model, rating, _, player = listed(found, item >> 16)[item & 0xFFFF][1]
    else:  # an exercise: the last one you chose, or the best you have, or the best there is
      rating = None  # it does not count for your ELO
      ready = [x for x in found if models.downloaded_path(x[0])]
      model, _, _, player = next((x for x in ready if key(x[0], x[3]) == self.progress['model'].get(theirs)),
                                 ([x for x in ready if x[1]] or ready or [x for x in found if x[1]] or found)[-1])

    def progress(got, size):
      self.mail.say(t('Downloading', 'Descargando') + f' {model.name[:20]}: {100 * got / size:.0f}%')
      if self.mail['ask_id'] != self.asked:
        raise models.DownloadCancelled
    path = models.download(model, progress)
    self.mail.say(t('Loading', 'Cargando') + f' {model.name[:30]}...')
    self.finish()
    flags = utils.map_nt(lambda flag: flag.default, session.player_flags()['ai'])
    flags['path'] = path
    flags['onnx']['providers'] = [onnx_policies.CPU]
    if player:
      flags['name'] = player
    # In the match you are always port 1, whichever port your controller is in
    agent = eval_lib.build_agent(port=AI, opponent_port=HUMAN, console_delay=0, **flags)
    agent.start()
    old, self.next_agent = self.agent, (agent, (key(model, player), rating))
    if old is not None:
      self.agent = None
      old.stop()
    if self.progress['model'].get(theirs) != key(model, player):
      self.progress['model'][theirs] = key(model, player)
      self.save()

  def read_replays(self, mine, theirs, item, port):
    source, first = item >> 16, item & 0xFFFF
    if source == 2:
      return self.list_games()
    if first == 0:  # going back up does not read them again, unless there are new ones
      for one in (0, 1) if source in (PROGRESS, PLAN) else (source,):
        self.study(one)
    if source == PLAN:
      return self.show_plan()
    if source == PROGRESS and first == 0:
      self.reports[PROGRESS] = wrap(progress_report(self.weeks(), self.progress['elo_weeks']))
    lines = self.reports[source]
    self.mail.rows(lines[first:first + LINES])
    self.mail['total'] = len(lines)
    self.mail.say(f'{first + 1}-{min(first + LINES, len(lines))} / {len(lines)}')

  def study(self, against_ai):
    folder = pathlib.Path(self.config['replays']) if against_ai else coach.documents() / 'Slippi'
    newest = max((f.stat().st_mtime for f in folder.rglob('*.slp')), default=0)
    if against_ai in self.reports and newest == self.newest.get(against_ai):
      return
    self.mail.say(t('Reading your last replays...', 'Leyendo tus ultimos replays...'))
    out, self.facts[against_ai] = io.StringIO(), None
    with contextlib.redirect_stdout(out):
      try:
        # Offline replays have no connect codes, but against the AI you are always port 1
        self.facts[against_ai] = coach.run(argparse.Namespace(paths=[folder], player=None, port=HUMAN if against_ai else None, last=200,
                                                              characters=1, lang='es' if coach.spanish else 'en'))
      except SystemExit as e:
        print(e)
    report = out.getvalue().strip()
    elo = elo_report(self.progress['elo']) if against_ai else ''
    self.reports[against_ai] = wrap(elo + (report.partition('\n')[2] or report))  # without "Reading..."
    self.newest[against_ai] = newest

  def weeks(self):
    """All your games, against people and against the AI: how you land or recover is yours, whoever the rival is."""
    weeks = {}
    for facts in filter(None, map(self.facts.get, (0, 1))):
      for monday, numbers in facts[2].items():
        weeks.setdefault(monday, Counter()).update(numbers)
    return weeks

  def show_plan(self):
    facts = [f for f in map(self.facts.get, (0, 1)) if f]  # what fails against people goes first
    if not facts:
      raise ValueError(t('play some games first', 'juega antes unas partidas'))
    rows = practice_plan([tip for f in facts for tip in f[1]], self.weeks())
    self.mail.rows([text for _, text in rows])
    self.mail.plan([exercise for exercise, _ in rows])
    self.mail['mine'] = list(ai.CHARACTERS).index(melee.Character(facts[0][0]).name)  # the game takes your character from here
    self.mail['total'] = len(rows)
    self.mail.say(t('From your last games, most basic first', 'Segun tus partidas: primero lo mas basico'))

  def list_games(self):
    """The newest games, from Slippi and against the AI, to choose one."""
    self.mail.say(t('Looking for your last games...', 'Buscando tus ultimas partidas...'))
    self.games = newest_games(coach.documents() / 'Slippi', pathlib.Path(self.config['replays']))
    self.mail.rows([row for _, _, row in self.games])
    self.mail['total'] = len(self.games)
    self.mail.say(t('It records your mistakes and explains them', 'Graba tus fallos y te los explica') if self.games else
                  t('No usable replays.', 'No hay partidas que sirvan.'))

  def make_clips(self, mine, theirs, item, port):
    path, player, _ = self.games[item & 0xFFFF]

    def stop():
      if self.mail['ask'] != CLIPS:  # you left the page
        raise models.DownloadCancelled
    video, found = clips.make(path, player, self.config['melee'], self.config['data'], pathlib.Path(self.config['replays']) / 'clips',
                              say=self.mail.say, stop=stop)
    if video:
      os.startfile(video)
    self.mail.say(t(f'{len(found)} mistakes. The video opens on your PC', f'{len(found)} fallos. El video se abre en tu PC') if video else
                  t('No big mistakes found in this one', 'En esta no veo fallos grandes'))


def newest_games(slippi, against_ai):
  """[(replay, connect code or port, line for the menu)], the newest first: half of each kind, or more if the other has fewer."""
  rows = {}
  for folder in (slippi, against_ai):
    games, codes, rows[folder] = [], Counter(), []
    for when, path in sorted(((f.stat().st_mtime, f) for f in folder.rglob('*.slp')), reverse=True)[:30]:
      with contextlib.suppress(coach.Skip):
        games.append((when, path, coach.read(path)))
        codes.update(c for c in map(coach.code_of, games[-1][2].start.players) if c)
    player = HUMAN if folder == against_ai else max(codes, key=codes.get, default=None)  # you are in all of them
    for when, path, g in games:
      mine = [k for k, p in enumerate(g.start.players) if player in (coach.code_of(p), int(p.port) + 1)]
      if len(mine) == 1:
        sides = [g.frames.ports[k].leader.post for k in (mine[0], 1 - mine[0])]
        names, stocks = zip(*((coach.CHARACTERS[int(s.character[0].as_py())][:11], int(s.stocks[-1].as_py())) for s in sides))
        day = time.strftime('%d/%m %H:%M', time.localtime(when))
        rows[folder].append((when, path, player, f'{day} {names[0]:>11} vs {names[1]:<11} {stocks[0]}-{stocks[1]}'))
  online, local = rows[slippi], rows[against_ai]
  half = LINES // 2
  chosen = online[:max(half, LINES - len(local))] + local[:max(half, LINES - len(online))]
  return [row[1:] for row in sorted(chosen, reverse=True)]


def plain_folder(folder):
  """The same folder, or another if its name has accents or ñ, as many Windows user names do: Dolphin cannot use those."""
  pathlib.Path(folder).mkdir(parents=True, exist_ok=True)
  short = ctypes.create_unicode_buffer(1024)
  ctypes.windll.kernel32.GetShortPathNameW(str(folder), short, len(short))
  for path in (str(folder), short.value):
    if path and path.isascii():
      return path
  other = pathlib.Path(os.environ['ProgramData']) / 'ChristmasRest' / plain(pathlib.Path(folder).name)
  other.mkdir(parents=True, exist_ok=True)
  return str(other)


def open_utf8(*args, encoding=None, **options):
  return open(*args, encoding='utf-8' if encoding in (None, 'locale') else encoding, errors='surrogateescape', **options)


def few_threads(options=onnxruntime.SessionOptions):
  """onnxruntime keeps every core busy waiting, and takes them from Dolphin: then the AI answers late and falls off the stage."""
  options = options()
  options.intra_op_num_threads = min(4, os.cpu_count() // 2 or 1)
  return options


def load_state(path, load_model=True, read=onnx_policies.load_state_from_disk):
  """phillip opens the whole AI twice, the first time only for its notes. They can be read from the file, and it loads in half the time."""
  state = read(path, load_model=False)
  if load_model:
    state['onnx_model'] = pathlib.Path(path).read_bytes()
  return state


def serve(config, stop_event=None):
  onnxruntime.disable_telemetry_events()
  onnxruntime.SessionOptions = few_threads
  onnx_policies.load_state_from_disk = load_state
  # Our own place for libmelee's copies of the player's Dolphin folder: one that could not be deleted at the end goes now
  copies = plain_folder(pathlib.Path(config['data']) / 'temp')
  for old in os.listdir(copies):
    shutil.rmtree(os.path.join(copies, old), ignore_errors=True)
  tempfile.tempdir = copies
  config['replays'] = plain_folder(config['replays'])
  # libmelee reads Dolphin's settings in Windows' old encoding, and fails with some accents; they are UTF-8
  melee.console.open = configparser.open = open_utf8
  melee.Console.run = ai.without_account(melee.Console.run)
  coach.spanish = config['spanish']
  eval_lib.disable_gpus()
  game = Game(config)
  try:
    game.run()
  except (EnetDisconnected, Closed):
    game.close()
