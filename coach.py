"""Melee Replay Coach: reads your Slippi replays and tells you why you lose and what to practice first."""
import argparse
import ctypes
import datetime
import locale
import pathlib
import sys
from collections import Counter

import numpy as np
import peppi_py

CHARACTERS = ['Mario', 'Fox', 'Captain Falcon', 'Donkey Kong', 'Kirby', 'Bowser', 'Link', 'Sheik', 'Ness', 'Peach',
              'Ice Climbers', 'Ice Climbers', 'Pikachu', 'Samus', 'Yoshi', 'Jigglypuff', 'Mewtwo', 'Luigi', 'Marth',
              'Zelda', 'Young Link', 'Dr. Mario', 'Falco', 'Pichu', 'Game & Watch', 'Ganondorf', 'Roy']
MULTIJUMP = {4, 15}  # Kirby and Jigglypuff keep their extra jumps in states 341-345
MOVES = {2: 'jab', 3: 'jab', 4: 'jab', 5: 'jab', 6: 'dash attack', 7: 'ftilt', 8: 'utilt', 9: 'dtilt', 10: 'fsmash',
         11: 'usmash', 12: 'dsmash', 13: 'nair', 14: 'fair', 15: 'bair', 16: 'uair', 17: 'dair', 18: 'neutral B',
         19: 'side B', 20: 'up B', 21: 'down B', 50: 'getup attack', 51: 'getup attack', 52: 'pummel', 53: 'fthrow',
         54: 'bthrow', 55: 'uthrow', 56: 'dthrow', 61: 'ledge attack', 62: 'ledge attack'}
AERIAL_LANDING = {70: 'nair', 71: 'fair', 72: 'bair', 73: 'uair', 74: 'dair'}
SITUATIONS = [(14, 14, 'standing'), (15, 19, 'walking or turning'), (20, 23, 'dashing or running'),
              (24, 34, 'jumping or falling'), (35, 37, 'helpless fall'), (38, 38, 'tumbling'), (39, 41, 'crouching'),
              (42, 43, 'landing'), (44, 64, 'ground attack'), (65, 69, 'aerial attack'),
              (70, 74, 'landing from an aerial'), (178, 182, 'shielding'), (183, 198, 'lying on the ground'),
              (199, 204, 'teching'), (212, 222, 'grabbing'), (233, 235, 'rolling or spotdodging'),
              (236, 236, 'airdodging'), (252, 263, 'on the ledge')]
TECHS = {183: 'missed', 191: 'missed', 199: 'in place', 200: 'forward', 201: 'backward'}
GETUPS = {186: 'stand up', 194: 'stand up', 187: 'attack', 195: 'attack',
          188: 'roll', 189: 'roll', 196: 'roll', 197: 'roll'}
LEDGE = {254: 'stand up', 255: 'stand up', 256: 'attack', 257: 'attack', 258: 'roll', 259: 'roll',
         260: 'jump', 262: 'jump'}
SHIELD_BUTTONS = 0x70  # Z, R and L all count for L-canceling

SPANISH = {
    'jab': 'jab', 'getup attack': 'ataque al levantarse', 'ledge attack': 'ataque desde el borde', 'pummel': 'golpe en agarre',
    'neutral B': 'B neutral', 'side B': 'B lateral', 'up B': 'B arriba', 'down B': 'B abajo', 'grab': 'agarre',
    'other': 'otro', 'standing': 'quieto', 'walking or turning': 'andando o girando',
    'dashing or running': 'corriendo', 'jumping or falling': 'saltando o cayendo', 'helpless fall': 'caída indefensa',
    'tumbling': 'dando vueltas', 'crouching': 'agachado', 'landing': 'aterrizando', 'ground attack': 'ataque en el suelo',
    'aerial attack': 'ataque aéreo', 'landing from an aerial': 'aterrizando de un aéreo', 'shielding': 'escudo',
    'lying on the ground': 'tirado en el suelo', 'teching': 'haciendo tech', 'grabbing': 'agarrando',
    'rolling or spotdodging': 'rodando o esquivando', 'airdodging': 'airdodge', 'on the ledge': 'en el borde',
    'special move': 'ataque especial', 'missed': 'fallado', 'in place': 'en el sitio', 'forward': 'hacia delante',
    'backward': 'hacia atrás', 'stand up': 'ponerse de pie', 'attack': 'atacar', 'roll': 'rodar', 'jump': 'saltar',
    'let go': 'soltarse', 'got hit': 'recibir un golpe', 'bottom': 'abajo', 'side': 'un lado', 'top': 'arriba',
    'never pressed': 'no pulsas', 'too late': 'pulsas tarde', 'too early': 'pulsas demasiado pronto',
    'only pressed as the aerial started': 'pulsas solo al lanzar el ataque',
    'none': 'ninguno', 'you': 'tú', 'rivals': 'rivales',
    'Reading {} replays...': 'Leyendo {} replays...',
    'GAMES': 'PARTIDAS', 'PUNISHES': 'CASTIGOS', 'DEATHS': 'MUERTES', 'L-CANCELS': 'L-CANCELS', 'HABITS': 'HÁBITOS',
    'PRACTICE THIS FIRST': 'PRACTICA ESTO PRIMERO', 'LEVEL': 'NIVEL',
    'What you choose to do is closer to a master than in {}% of platinum games, {}% of diamond and {}% of master.':
        'Lo que decides hacer se parece más a un máster que en el {}% de las partidas de platino, el {}% de diamante y el {}% de máster.',
    'There is no data below platinum, so further down it only tells you that you are not there yet.':
        'No hay datos por debajo de platino: más abajo solo te dice que aún no has llegado.',
    'Where you look least like a master: {}': 'Donde menos pareces un máster: {}',
    'It looks at when you attack, defend or wait, not at your technique or whether you win. With few games, a hint.':
        'Mira cuándo atacas, te defiendes o esperas, no tu técnica ni si ganas. Con pocas partidas, es una pista.',
    '{} games as {}: {} won, {} lost{}': '{} partidas con {}: {} ganadas, {} perdidas{}',
    ', {} undecided': ', {} sin decidir',
    '{}: {} openings, {:.0f}% average damage, {:.1f} openings per kill':
        '{}: {} entradas, {:.0f}% de daño medio, {:.1f} entradas por vida',
    '{}: {} openings, {:.0f}% average damage, no kills': '{}: {} entradas, {:.0f}% de daño medio, ninguna vida',
    'They open you up with: {}': 'Con qué te abren: {}',
    'What you were doing: {}': 'Qué estabas haciendo: {}',
    '{} stocks lost, {:.0f}% on average': '{} vidas perdidas, al {:.0f}% de media',
    'Last hit: {}': 'Último golpe: {}', 'Off the: {}': 'Mueres por: {}',
    'Helpless after an airdodge: {}': 'Indefenso tras un airdodge: {}',
    '{}: {} of {} ({:.0f}%)': '{}: {} de {} ({:.0f}%)', '{}: no aerial landings': '{}: ningún aterrizaje con aéreo',
    'By move: {}': 'Por ataque: {}', 'Your misses: {}': 'Tus fallos: {}',
    'Techs, {}: {}': 'Techs, {}: {}', 'After a missed tech: {}': 'Tras fallar el tech: {}', 'From the ledge: {}': 'Desde el borde: {}',
    'L-cancel: you land {:.0f}%, your rivals {:.0f}%. Press L, R or Z in the last 7 frames before you touch the ground.':
        'L-cancel: haces el {:.0f}%, tus rivales el {:.0f}%. Pulsa L, R o Z en los últimos 7 fotogramas antes de tocar el suelo.',
    '  Most of your misses: {}.': '  La mayoría de tus fallos: {}.',
    'Teching: you miss {:.0f}% of your knockdowns, your rivals {:.0f}%. Press L or R just before you hit the ground.':
        'Tech: fallas el {:.0f}% de tus caídas, tus rivales el {:.0f}%. Pulsa L o R justo antes de tocar el suelo.',
    'Recovery: {} of your {} stocks were lost falling helpless after an airdodge.':
        'Recuperación: {} de tus {} vidas se perdieron cayendo indefenso tras un airdodge.',
    'Punishes: you deal {:.0f}% per opening, your rivals {:.0f}%. You get in; work on what comes after the first hit.':
        'Castigos: haces un {:.0f}% por entrada, tus rivales un {:.0f}%. Sabes entrar; trabaja lo que viene tras el primer golpe.',
    'Neutral: you get {} openings, your rivals {}. You get hit most while: {}.':
        'Neutral: consigues {} entradas, tus rivales {}. Donde más te golpean: {}.',
    'COMBOS': 'COMBOS', '{}: {} hits right after another, {:.0f}% true': '{}: {} golpes seguidos, {:.0f}% asegurados (true)',
    'You could act before: {}': 'Pudiste hacer algo antes de: {}',
    'For how long: half of the times, {:.0f} frames or more': 'Cuánto tiempo: la mitad de las veces, {:.0f} fotogramas o más',
    'True ones where other DI left you {} units further or more: {}': 'Asegurados en los que otra DI te dejaba {} unidades más lejos o más: {}',
    'It does not know if your rival would have followed you.': 'No sabe si tu rival te habría seguido.',
    'Combos: you could act before {:.0f}% of the hits that came after another, your rivals {:.0f}%. Do not wait for the next one: jump or attack as soon as you can.':
        'Combos: pudiste hacer algo antes del {:.0f}% de los golpes seguidos, tus rivales del {:.0f}%. No esperes al siguiente: salta o ataca en cuanto puedas.',
    'right': 'la derecha', 'up and right': 'arriba y la derecha', 'up': 'arriba', 'up and left': 'arriba y la izquierda',
    'left': 'la izquierda', 'down and left': 'abajo y la izquierda', 'down': 'abajo', 'down and right': 'abajo y la derecha',
    'You land {:.0f}%, your rivals {:.0f}%': 'Haces el {:.0f}%, tus rivales el {:.0f}%',
    'You miss {:.0f}%, your rivals {:.0f}%': 'Fallas el {:.0f}%, tus rivales el {:.0f}%',
    'Fell helpless: {} of {} stocks': 'Indefenso tras airdodge: {} de {} vidas',
    'Per opening: {:.0f}, your rivals {:.0f}': 'Por entrada: {:.0f}, tus rivales {:.0f}',
    'Late to escape: {:.0f}%, your rivals {:.0f}%': 'Tardas en salir: {:.0f}%, rivales {:.0f}%',
    'You open {} times, your rivals {}': 'Entras {} veces, tus rivales {}',
    'L-CANCELS YOU LAND, OF EACH 100': 'L-CANCELS QUE HACES, DE CADA 100', 'FALLS YOU TECH, OF EACH 100': 'CAIDAS CON TECH, DE CADA 100',
    'DAMAGE PER OPENING': 'DAÑO POR ENTRADA', 'STOCKS LOST HELPLESS, OF EACH 100': 'VIDAS PERDIDAS INDEFENSO, DE CADA 100',
    'Since {}: from {:.0f} to {:.0f}': 'Desde el {}: de {:.0f} a {:.0f}',
    'Nothing stands out against these rivals.': 'Nada destaca frente a estos rivales.',
    'Too few games: this needs at least {} to give advice.': 'Pocas partidas: hacen falta al menos {} para dar consejos.',
    'Compared only with the rivals in these replays. Treat it as a hint, not a verdict.':
        'Comparado solo con los rivales de estos replays. Tómalo como una pista, no como un veredicto.',
    'Skipped: {}': 'Omitidos: {}', 'not 1v1': 'no son 1 contra 1', 'unreadable': 'ilegibles', 'too short': 'demasiado cortos',
    'you are not in it': 'no sales tú', 'same connect code on both sides': 'mismo código en los dos lados',
    'too old': 'demasiado antiguos', 'other character': 'otro personaje',
    'No replays found in {}': 'No hay replays en {}',
    'No usable replays.': 'Ningún replay sirve.',
    'These replays have no connect codes. Which port are you (1-4)? ': 'Estos replays no tienen código de Slippi. ¿Qué puerto eres (1-4)? ',
    'Press Enter to close': 'Pulsa Intro para cerrar',
}
MIN_GAMES = 5
FAR = 10  # units: about as wide as Fox
STAGES = {2: (63.35, 198, 202), 3: (87.75, 230, 180), 8: (56., 173, 168), 28: (77.27, 255, 250), 31: (68.4, 224, 200),
          32: (85.57, 246, 188)}  # where the ledge is, and how far to a side or up you can go before you die
OTHER = 80, 170, 160
spanish = False


def t(text, *args):
  text = SPANISH.get(text, text) if spanish else text
  return text.format(*args) if args else text


class Skip(Exception):
  """This replay cannot be used; the message says why."""


def situation(state, character):
  if state >= 341:  # from here on every character has their own states
    return 'jumping or falling' if character in MULTIJUMP and state <= 345 else 'special move'
  return next((name for low, high, name in SITUATIONS if low <= state <= high), 'other')


def openings(state, percent, stocks):
  """Punishes taken as (start, damage, killed). One ends after 45 frames back in control, as in Slippi's own stats."""
  between = lambda low, high: (state >= low) & (state <= high)
  hurt = between(75, 91) | between(223, 232) | between(239, 243) | between(266, 304) | between(327, 338) | (state == 38)
  control = between(14, 24) | between(39, 41) | between(44, 64) | (state == 212)
  hurt, control, stocks = hurt.tolist(), control.tolist(), stocks.tolist()  # one by one, lists are much faster than arrays
  found, start, free = [], None, 0
  for i in range(1, len(state)):
    if start is None:
      if hurt[i] and not hurt[i - 1]:
        start, free = i, 0
      continue
    free = 0 if hurt[i] else free + (free > 0 or control[i])
    died = stocks[i] < stocks[i - 1]
    if died or free > 45 or i == len(state) - 1:
      found.append((start, float(percent[start - 1:i].max() - percent[start - 1]), bool(died)))
      start = None
  return found


def nearest_press(shield, landing):
  """Frames from the closest shield press to the landing (negative = before it), or None."""
  presses = np.flatnonzero(shield[1:] & ~shield[:-1]) + 1 - landing
  presses = presses[(presses >= -30) & (presses <= 10)]
  return int(presses[np.abs(presses).argmin()]) if len(presses) else None


def follow_ups(victim, attacker, stage):
  """The hits that landed soon after another one, as (first, second, free, di) with the frames of both.

  free: how many frames the victim could act in before the second; 0 is a true combo. di: for a true one, (units, x, y): how much
  further from the attacker full DI would have left them, and where the stick had to point; None if unknown or it changed nothing.
  """
  state, stuck, between = victim.state, victim.stuck, lambda low, high: (victim.state >= low) & (victim.state <= high)
  held = between(223, 232) | between(266, 304) | between(327, 338)
  helpless = stuck | held | between(0, 13) | between(35, 37) | between(42, 43) | between(70, 74) | between(239, 243) | np.isin(state, (183, 185, 191, 193))
  hits = (np.diff(victim.percent, prepend=victim.percent[0]) > 0) & ~held | between(223, 232) & ~np.roll(between(223, 232), 1)
  hits, found = np.flatnonzero(hits).tolist(), []
  for a, b in zip(hits, hits[1:]):
    if held[a] or victim.stocks[a] != victim.stocks[b] or (attacker.state[a:b + 1] == attacker.state[a]).all():  # one move, many hits
      continue
    able = np.flatnonzero(~helpless[a + 1:b])
    free = b - a - 1 - int(able[0]) if len(able) else 0
    if free <= 45:
      found.append((a, b, free, None if free else best_di(victim, attacker, a, b, *STAGES.get(stage, OTHER))))
  return found


def best_di(victim, attacker, a, b, ledge, side, top):
  launch = a
  while launch < b and victim.lag[launch]:
    launch += 1
  before, after = victim.push[a], victim.push[launch]  # the game applies DI as the hit freeze ends
  if b - launch < 3 or not victim.lag[a] or not before.any() or not victim.air[launch:b].all():  # throws do not store the first one
    return None
  angle, speed = np.arctan2(before[1], before[0]), np.maximum(np.hypot(*after) - .051 * np.arange(1, b - launch), 0)
  own = np.cumsum(victim.moved[launch + 1:b], 0)

  def flight(angle):
    return victim.at[launch] + own + np.cumsum(speed)[:, None] * [np.cos(angle), np.sin(angle)]
  distance = lambda path: float(np.hypot(*(path[-1] - attacker.at[b - 1])))
  best, gain, real = None, 0., flight(np.arctan2(after[1], after[0]))
  if np.hypot(*(real[-1] - victim.at[b - 1])) > 2:  # they bounced off something: this is not how they flew
    return None
  for turn in (-1, 1):
    path = flight(angle + turn * np.radians(18))
    # shortcut: only the main floor counts, not the platforms, and the rival stays where they were; upgrade with the stage's lines
    across, up = abs(path[:, 0]), path[:, 1]
    if not ((up < 0) & (across < ledge) | (across > side) | (up > top)).any():
      more = distance(path) - distance(real)
      if more > gain:
        best, gain = turn, more
  return best and (gain, float(-best * np.sin(angle)), float(best * np.cos(angle)))


def stick(x, y):
  """The closest of the eight directions of the stick."""
  return ['right', 'up and right', 'up', 'up and left', 'left', 'down and left', 'down', 'down and right'][round(np.arctan2(y, x) / (np.pi / 4)) % 8]


class Side:
  """One player's data and everything counted from it."""

  def __init__(self, port, keep):
    pre, post = port.leader.pre, port.leader.post
    if post.l_cancel is None or post.last_attack_landed is None or pre.buttons_physical is None or post.velocities is None:
      raise Skip('too old')
    column = lambda data: np.array(data)[keep]
    self.state, self.percent = column(post.state).astype(int), column(post.percent)
    self.stocks, self.cancel = column(post.stocks).astype(int), column(post.l_cancel)
    self.landed, self.character = column(post.last_attack_landed), int(post.character[0].as_py())
    self.shield = ((column(pre.buttons_physical).astype(int) & SHIELD_BUTTONS) > 0) | (
        np.maximum(column(pre.triggers_physical.l), column(pre.triggers_physical.r)) > .3)
    flags, v, pair = post.state_flags, post.velocities, lambda x, y: np.stack([column(x), column(y)], 1).astype(float)
    self.lag = (column(flags[1]).astype(int) & 0x20) > 0
    self.stuck, self.air = self.lag | ((column(flags[3]).astype(int) & 2) > 0), column(post.airborne).astype(int) > 0
    self.at, self.push, self.moved = pair(post.position.x, post.position.y), pair(v.knockback_x, v.knockback_y), pair(v.self_x_air, v.self_y)

  def hit_by(self, rival, i):
    return 'grab' if 223 <= self.state[i] <= 232 else MOVES.get(int(rival.landed[i]), 'other')

  def count(self, rival, stage=None):
    state = self.state
    self.combos = [(self.hit_by(rival, a), self.hit_by(rival, b), free, di) for a, b, free, di in follow_ups(self, rival, stage)]
    self.taken = openings(state, self.percent, self.stocks)
    self.doing, self.opened_by, self.misses = Counter(), Counter(), Counter()
    self.techs, self.getups, self.ledge, self.cancels, self.deaths = Counter(), Counter(), Counter(), Counter(), []

    for start, _, _ in self.taken:
      self.doing[situation(state[start - 1], self.character)] += 1
      self.opened_by[self.hit_by(rival, start)] += 1

    for i in np.flatnonzero(np.diff(self.stocks) < 0) + 1:
      dying = i
      while state[dying - 1] <= 10:
        dying -= 1
      hits = np.flatnonzero(np.diff(self.percent[:dying]) > 0) + 1
      last = int(hits[-1]) if len(hits) else 0
      self.deaths.append(dict(
          percent=float(self.percent[dying - 1]), move=MOVES.get(int(rival.landed[last]), 'other'),
          helpless=bool(35 <= state[dying - 1] <= 37 and 236 in state[last:dying]),
          side={0: 'bottom', 1: 'side', 2: 'side'}.get(int(state[dying]), 'top')))

    for i in np.flatnonzero(self.cancel):
      hit = bool(self.cancel[i] == 1)
      self.cancels[AERIAL_LANDING.get(int(state[i]), 'other'), hit] += 1
      if not hit:
        press, began = nearest_press(self.shield, i), i
        while 65 <= state[began - 1] <= 69:
          began -= 1
        self.misses['never pressed' if press is None else 'too late' if press > 0 else
                    'only pressed as the aerial started' if i + press <= began + 6 else 'too early'] += 1

    for i in np.flatnonzero(np.diff(state)) + 1:
      now, before = int(state[i]), int(state[i - 1])
      if now in TECHS:
        self.techs[TECHS[now]] += 1
      if now in GETUPS:
        self.getups[GETUPS[now]] += 1
      if before == 253 and now > 10:
        self.ledge[LEDGE.get(now, 'got hit' if 75 <= now <= 91 else 'let go')] += 1


def final_frames(ids):
  """Online replays store a frame again after each rollback; only its last version really happened."""
  _, from_end = np.unique(ids[::-1], return_index=True)
  return len(ids) - 1 - from_end


def code_of(player):
  return player.netplay.code.replace('＃', '#') if player.netplay else ''


def read(path):
  try:
    game = peppi_py.read_slippi(str(path))
  except Exception:  # peppi raises plain OSError/ValueError for damaged files
    raise Skip('unreadable')
  if len(game.start.players) != 2 or game.start.is_teams:
    raise Skip('not 1v1')
  if len(game.frames.id) < 30 * 60:
    raise Skip('too short')
  return game


def analyze(game, code, port):
  """(me, rival, won) with won None when nobody can be called the winner."""
  mine = [k for k, p in enumerate(game.start.players) if (code_of(p) == code if code else int(p.port) == port - 1)]
  if len(mine) != 1:
    raise Skip('same connect code on both sides' if mine else 'you are not in it')
  k = mine[0]
  keep = final_frames(np.array(game.frames.id))
  me, rival = Side(game.frames.ports[k], keep), Side(game.frames.ports[1 - k], keep)
  import mistakes  # it imports this file
  me.count(rival, game.start.stage)
  rival.count(me, game.start.stage)
  me.style = lambda: mistakes.style(mistakes.table(game, k)[1], game.start.stage)
  quitter = game.end.lras_initiator if game.end else None
  a, b = (me.stocks[-1], -me.percent[-1]), (rival.stocks[-1], -rival.percent[-1])
  if quitter is not None:
    won = int(quitter) != int(game.start.players[k].port)
  else:
    won = None if a == b or not game.end else bool(a > b)
  return me, rival, won


def total(sides, name):
  return sum((getattr(s, name) for s in sides), Counter())


def ranking(counter, top=6):
  n = sum(counter.values())
  return ', '.join(f'{t(k)} {100 * v / n:.0f}%' for k, v in counter.most_common(top)) or t('none')


def punishes(sides):
  taken = [o for s in sides for o in s.taken]
  return len(taken), float(np.mean([o[1] for o in taken])) if taken else 0., sum(o[2] for o in taken)


def cancel_rate(sides):
  c = total(sides, 'cancels')
  return sum(n for (_, hit), n in c.items() if hit), sum(c.values())


def combos(sides):
  """(hits taken right after another, the ones that were not true, the true ones where DI mattered)"""
  taken = [c for s in sides for c in s.combos]
  return len(taken), [c for c in taken if c[2]], [c for c in taken if c[3] and c[3][0] >= FAR]


def week(when):
  """The Monday of that week, as 2026-12-28."""
  day = datetime.date.fromtimestamp(when)
  return (day - datetime.timedelta(day.weekday())).isoformat()


# What the progress looks at: title, what counts, out of what, scale, and how many a week needs before its number means something
METRICS = {'l-cancel': ('L-CANCELS YOU LAND, OF EACH 100', 'cancels', 'landings', 100, 20), 'tech': ('FALLS YOU TECH, OF EACH 100', 'techs', 'falls', 100, 20),
           'punishes': ('DAMAGE PER OPENING', 'damage', 'openings', 1, 20), 'recovery': ('STOCKS LOST HELPLESS, OF EACH 100', 'helpless', 'deaths', 100, 20)}


def tally(me, rival):
  """One game, in numbers that can be added to those of others."""
  (hit, landings), falls, (n, damage, _) = cancel_rate([me]), sum(me.techs.values()), punishes([rival])
  return Counter(cancels=hit, landings=landings, techs=falls - me.techs['missed'], falls=falls, damage=n * damage, openings=n,
                 helpless=sum(d['helpless'] for d in me.deaths), deaths=len(me.deaths))


def by_week(weeks, kind):
  """[(monday, value)] of the weeks with enough games, the oldest first."""
  _, part, whole, scale, least = METRICS[kind]
  return [(monday, scale * w[part] / w[whole]) for monday, w in sorted(weeks.items()) if w[whole] >= least]


def short_day(monday):
  return f'{monday[8:]}/{monday[5:7]}'


def trend(weeks, kind):
  values = by_week(weeks, kind) if kind in METRICS else []
  return t('Since {}: from {:.0f} to {:.0f}', short_day(values[0][0]), values[0][1], values[-1][1]) if len(values) > 1 else ''


def advice(me, rivals):
  """[(what to work on, the advice, the same in a few words)], the most basic first."""
  tips = []
  (mine, my_all), (theirs, their_all) = cancel_rate(me), cancel_rate(rivals)
  if my_all >= 20 and their_all >= 20:
    a, b = 100 * mine / my_all, 100 * theirs / their_all
    if a < 90 and a < b - 5 or a < 60:
      tips.append(('l-cancel', t('L-cancel: you land {:.0f}%, your rivals {:.0f}%. Press L, R or Z in the last 7 frames '
                                 'before you touch the ground.', a, b)
                   + '\n   ' + t('  Most of your misses: {}.', t(total(me, 'misses').most_common(1)[0][0])),
                   t('You land {:.0f}%, your rivals {:.0f}%', a, b)))

  deaths = [d for s in me for d in s.deaths]
  helpless = sum(d['helpless'] for d in deaths)
  if helpless >= 3 and helpless >= .1 * len(deaths):
    tips.append(('recovery', t('Recovery: {} of your {} stocks were lost falling helpless after an airdodge.', helpless, len(deaths)),
                 t('Fell helpless: {} of {} stocks', helpless, len(deaths))))

  mine, theirs = total(me, 'techs'), total(rivals, 'techs')
  if min(sum(mine.values()), sum(theirs.values())) >= 20:
    a, b = 100 * mine['missed'] / sum(mine.values()), 100 * theirs['missed'] / sum(theirs.values())
    if a > b + 5:
      tips.append(('tech', t('Teching: you miss {:.0f}% of your knockdowns, your rivals {:.0f}%. '
                             'Press L or R just before you hit the ground.', a, b), t('You miss {:.0f}%, your rivals {:.0f}%', a, b)))

  (they_open, they_deal, _), (i_open, i_deal, _) = punishes(me), punishes(rivals)
  if i_deal < .8 * they_deal:
    tips.append(('punishes', t('Punishes: you deal {:.0f}% per opening, your rivals {:.0f}%. You get in; work on what comes '
                               'after the first hit.', i_deal, they_deal), t('Per opening: {:.0f}, your rivals {:.0f}', i_deal, they_deal)))
  (mine, my_free, _), (theirs, their_free, _) = combos(me), combos(rivals)
  if min(mine, theirs) >= 50:
    a, b = 100 * len(my_free) / mine, 100 * len(their_free) / theirs
    if a > b + 10:
      tips.append(('combos', t('Combos: you could act before {:.0f}% of the hits that came after another, your rivals {:.0f}%. '
                               'Do not wait for the next one: jump or attack as soon as you can.', a, b),
                   t('Late to escape: {:.0f}%, your rivals {:.0f}%', a, b)))
  if i_open < .8 * they_open:
    tips.append(('neutral', t('Neutral: you get {} openings, your rivals {}. You get hit most while: {}.', i_open, they_open,
                              t(total(me, 'doing').most_common(1)[0][0])), t('You open {} times, your rivals {}', i_open, they_open)))
  return tips


def report(games):
  """Prints it, and returns the advice."""
  me, rivals = [g[0] for g in games], [g[1] for g in games]
  won, lost = sum(g[2] is True for g in games), sum(g[2] is False for g in games)
  draws = len(games) - won - lost
  print('\n' + t('GAMES'))
  print('  ' + t('{} games as {}: {} won, {} lost{}', len(games), CHARACTERS[me[0].character], won, lost,
                 t(', {} undecided', draws) if draws else ''))

  print('\n' + t('PRACTICE THIS FIRST'))
  tips = []
  if len(games) < MIN_GAMES:
    print('  ' + t('Too few games: this needs at least {} to give advice.', MIN_GAMES))
  else:
    tips = advice(me, rivals)
    for n, (_, tip, _) in enumerate(tips, 1):
      print(f'  {n}. {tip}')
    if not tips:
      print('  ' + t('Nothing stands out against these rivals.'))
    print('  ' + t('Compared only with the rivals in these replays. Treat it as a hint, not a verdict.'))

  import mistakes
  beaten, far = mistakes.level([s.style() for s in me[-50:]])  # enough, and each one takes a moment
  print('\n' + t('LEVEL'))
  print('  ' + t('What you choose to do is closer to a master than in {}% of platinum games, {}% of diamond and {}% of master.', *beaten))
  if beaten[0] < 10:
    print('  ' + t('There is no data below platinum, so further down it only tells you that you are not there yet.'))
  if far:
    print('  ' + t('Where you look least like a master: {}', ', '.join(t(mistakes.NAMES.get(what, what) if spanish else what) for what in far)))
  print('  ' + t('It looks at when you attack, defend or wait, not at your technique or whether you win. With few games, a hint.'))

  print('\n' + t('PUNISHES'))
  for who, victims in (('you', rivals), ('rivals', me)):
    n, damage, kills = punishes(victims)
    line = '{}: {} openings, {:.0f}% average damage, '
    print('  ' + (t(line + '{:.1f} openings per kill', t(who), n, damage, n / kills) if kills
                   else t(line + 'no kills', t(who), n, damage)))
  print('  ' + t('They open you up with: {}', ranking(total(me, 'opened_by'))))
  print('  ' + t('What you were doing: {}', ranking(total(me, 'doing'))))

  print('\n' + t('COMBOS'))
  for who, victims in (('you', rivals), ('rivals', me)):
    n, loose, _ = combos(victims)
    print('  ' + (t('{}: {} hits right after another, {:.0f}% true', t(who), n, 100 - 100 * len(loose) / n) if n else f'{t(who)}: {t("none")}'))
  _, loose, far = combos(me)
  if loose:
    print('  ' + t('You could act before: {}', ', '.join(f'{t(a)} → {t(b)} ({n})' for (a, b), n in Counter(c[:2] for c in loose).most_common(4))))
    print('  ' + t('For how long: half of the times, {:.0f} frames or more', np.median([c[2] for c in loose])))
  print('  ' + t('True ones where other DI left you {} units further or more: {}', FAR, len(far)))
  print('  ' + t('It does not know if your rival would have followed you.'))

  deaths = [d for s in me for d in s.deaths]
  print('\n' + t('DEATHS'))
  if deaths:
    print('  ' + t('{} stocks lost, {:.0f}% on average', len(deaths), np.mean([d['percent'] for d in deaths])))
    print('  ' + t('Last hit: {}', ranking(Counter(d['move'] for d in deaths))))
    print('  ' + t('Off the: {}', ranking(Counter(d['side'] for d in deaths))))
    print('  ' + t('Helpless after an airdodge: {}', sum(d['helpless'] for d in deaths)))
  else:
    print('  ' + t('none'))

  print('\n' + t('L-CANCELS'))
  for who, sides in (('you', me), ('rivals', rivals)):
    hit, n = cancel_rate(sides)
    print('  ' + (t('{}: {} of {} ({:.0f}%)', t(who), hit, n, 100 * hit / n) if n
                   else t('{}: no aerial landings', t(who))))
  c = total(me, 'cancels')
  if c:
    print('  ' + t('By move: {}', ', '.join(f'{t(m)} {c[m, True]}/{c[m, True] + c[m, False]}'
                                            for m in sorted({m for m, _ in c}))))
    print('  ' + t('Your misses: {}', ranking(total(me, 'misses'))))

  print('\n' + t('HABITS'))
  for who, sides in (('you', me), ('rivals', rivals)):
    print('  ' + t('Techs, {}: {}', t(who), ranking(total(sides, 'techs'))))
  print('  ' + t('After a missed tech: {}', ranking(total(me, 'getups'))))
  print('  ' + t('From the ledge: {}', ranking(total(me, 'ledge'))))
  return tips


def documents():
  if sys.platform != 'win32':
    return pathlib.Path.home()
  folder = ctypes.create_unicode_buffer(260)
  ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, folder)  # 5 = Documents, even if it was moved
  return pathlib.Path(folder.value)


def system_language():
  if sys.platform == 'win32':
    return 'es' if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3ff == 0x0a else 'en'
  return 'es' if (locale.getlocale()[0] or '').startswith('es') else 'en'


def run(args):
  """Prints the reports. Returns the character you play most, the advice for it and the tally of each week with all of them."""
  global spanish
  spanish = (args.lang or system_language()) == 'es'
  paths = args.paths or [documents() / 'Slippi']
  files = {f for p in paths for f in ([p] if p.is_file() else p.rglob('*.slp'))}
  files = sorted(files, key=lambda f: f.stat().st_mtime)[-args.last:]
  if not files:
    raise SystemExit(t('No replays found in {}', ', '.join(map(str, paths))))
  print(t('Reading {} replays...', len(files)), flush=True)

  skipped, games = Counter(), []
  for f in files:
    try:
      games.append((f.stat().st_mtime, read(f)))
    except Skip as why:
      skipped[str(why)] += 1
  # You are the connect code that shows up the most
  code, port = (args.player or '').upper().replace('＃', '#'), args.port
  if not code and not port:
    codes = Counter(c for _, g in games for c in map(code_of, g.start.players) if c)
    if codes:
      code = codes.most_common(1)[0][0]
    elif games and not (sys.stdin and sys.stdin.isatty()):  # nobody to ask
      port = 1
    elif games:
      answer = input(t('These replays have no connect codes. Which port are you (1-4)? ')).strip()
      port = int(answer) if answer in ('1', '2', '3', '4') else 1

  by_character, weeks = {}, {}
  for when, g in games:
    try:
      result = analyze(g, code, port)
      by_character.setdefault(CHARACTERS[result[0].character], []).append(result)
      weeks.setdefault(week(when), Counter()).update(tally(*result[:2]))
    except Skip as why:
      skipped[str(why)] += 1
  if skipped:
    print(t('Skipped: {}', ', '.join(f'{t(k)} {n}' for k, n in skipped.most_common())))
  if not by_character:
    raise SystemExit(t('No usable replays.'))
  if code:
    print(code)
  most = sorted(by_character.values(), key=len, reverse=True)[:args.characters]
  tips = [report(results) for results in most]
  return most[0][0][0].character, tips[0], weeks


def main():
  a = argparse.ArgumentParser(description=__doc__)
  a.add_argument('paths', nargs='*', type=pathlib.Path, help='replays or folders (default: Documents/Slippi)')
  a.add_argument('--player', help='your connect code, like ABCD#123 (default: the most common one)')
  a.add_argument('--port', type=int, choices=range(1, 5), help='your port, for offline replays without codes')
  a.add_argument('--last', type=int, default=200, help='how many of the newest replays to read (default: 200)')
  a.add_argument('--characters', type=int, default=1, help='report on your N most played characters (default: 1)')
  a.add_argument('--lang', choices=('en', 'es'))
  args = a.parse_args()
  sys.stdout.reconfigure(encoding='utf-8', errors='replace')
  try:
    run(args)
  except SystemExit as e:
    print(e)
    return 1
  finally:
    if getattr(sys, 'frozen', False) and sys.stdin and sys.stdin.isatty():  # double-clicked: keep the window open
      try:
        input('\n' + t('Press Enter to close'))
      except EOFError:
        pass


if __name__ == '__main__':
  sys.exit(main())
