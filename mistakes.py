"""Finds the moments of a replay that cost the most, and says why.

A small network trained on ranked games looks at every frame and says how likely you are to win the current stock. Where that
drops, something went wrong; the reasons come from plain rules about what both players were doing.
The same network knows what each rank does next, so it also tells which rank your choices look like.
"""
import functools
import pathlib

import numpy as np

import coach

NET = pathlib.Path(__file__).with_name('mistakes.npz')
STAGES = {stage: ledge for stage, (ledge, _, _) in coach.STAGES.items()}  # where the ledge is; the network knows them in this order
OPTIONS = ['wait', 'move', 'jump', 'aerial', 'ground attack', 'special', 'shield', 'grab', 'roll', 'spotdodge', 'airdodge', 'got hit']
CHAR, STATE, X, Y, PERCENT, JUMPS, AIR = 0, 1, 2, 3, 4, 8, 9
PLATINUM, MASTER = 0, 5  # ranks the network can be asked to think of
AHEAD = 24  # frames in which the next choice is looked for
ATTACKS = {**dict.fromkeys(range(44, 50), 'jab'), 50: 'dash attack', **dict.fromkeys(range(51, 56), 'ftilt'), 56: 'utilt', 57: 'dtilt',
           **dict.fromkeys(range(58, 63), 'fsmash'), 63: 'usmash', 64: 'dsmash', 65: 'nair', 66: 'fair', 67: 'bair', 68: 'uair', 69: 'dair',
           **coach.AERIAL_LANDING}
NAMES = {  # of what the player does, in Spanish
    'wait': 'esperar', 'move': 'moverse por el suelo', 'aerial': 'aéreo', 'special': 'especial (B)', 'shield': 'escudo', 'roll': 'rodar',
    'spotdodge': 'spotdodge', 'airdodge': 'airdodge o wavedash', 'laser': 'láser', 'double jump': 'salto', 'a hit': 'un golpe', 'nothing': 'nada',
    'letting go of shield': 'soltar el escudo', 'running': 'correr', 'landing': 'aterrizar', 'dodging': 'esquivar', 'wavedashing': 'hacer wavedash',
    'missing a grab': 'fallar un agarre', 'getting up': 'levantarte', 'leaving the ledge': 'dejar el borde', 'being hit': 'recibir otro golpe',
    'changing action': 'cambiar de acción'}
JUST = {'shielding': 'letting go of shield', 'dashing or running': 'running', 'jumping or falling': 'landing', 'rolling or spotdodging': 'dodging',
        'airdodging': 'wavedashing', 'grabbing': 'missing a grab', 'teching': 'getting up', 'lying on the ground': 'getting up',
        'on the ledge': 'leaving the ledge', 'tumbling': 'being hit'}
NEUTRAL = ('standing', 'walking or turning', 'crouching', 'landing', 'other')


def t(english, spanish):
  return spanish if coach.spanish else english


def name(what):
  return NAMES.get(what) or coach.t(what) if coach.spanish else what


# What the network sees

def between(state, low, high):
  return (state >= low) & (state <= high)


def is_hurt(state):
  return (between(state, 75, 91) | between(state, 223, 232) | between(state, 239, 243) | between(state, 266, 304) | between(state, 327, 338)
          | (state == 38))


def is_free(state):
  return between(state, 14, 34) | between(state, 39, 42) | between(state, 178, 180) | between(state, 252, 253)


def player(post, keep):
  """One row of whole numbers per frame. The network was trained with exactly these."""
  c = lambda data: np.array(data)[keep]
  scaled = lambda data, k: np.clip(np.nan_to_num(data.astype(float)) * k, -32000, 32000)
  state, air, v = c(post.state).astype(int), c(post.airborne).astype(int), post.velocities
  columns = [c(post.character), state, scaled(c(post.position.x), 64), scaled(c(post.position.y), 64), scaled(c(post.percent), 32),
             scaled(c(post.shield), 100), c(post.stocks), c(post.direction), c(post.jumps), air, c(post.hurtbox_state), c(post.hitlag),
             np.where(is_hurt(state), scaled(c(post.misc_as), 1), 0), scaled(np.where(air > 0, c(v.self_x_air), c(v.self_x_ground)), 1000),
             scaled(c(v.self_y), 1000), scaled(c(v.knockback_x), 1000), scaled(c(v.knockback_y), 1000),
             np.clip(np.nan_to_num(c(post.state_age)), -1, 250)]
  return np.stack([np.asarray(x).astype(np.int16) for x in columns], 1)


def choices(state, character):
  """What the player does next in every frame, as an index of OPTIONS. The network was trained with exactly these."""
  now, jumps = np.zeros(len(state), int), (state >= 341) & (state <= 345) if character in coach.MULTIJUMP else np.zeros(len(state), bool)
  for what, low, high in ((1, 15, 23), (2, 24, 34), (3, 65, 74), (4, 44, 64), (6, 178, 182), (7, 212, 222), (8, 233, 234), (9, 235, 235), (10, 236, 236)):
    now[between(state, low, high)] = what
  now[(state >= 341) & ~jumps], now[jumps], now[is_hurt(state)] = 5, 2, 11
  frame, following = np.arange(len(state)), np.zeros(len(state), int)

  def soon(at):
    """In which frames one of these comes within AHEAD, and the first one after each."""
    k = np.searchsorted(at, frame, side='right')
    near = k < len(at)
    near[near] = at[k[near]] - frame[near] <= AHEAD
    return near, at[k[near]]
  for what in (1, 2):  # a jump says more than a dash
    following[soon(np.flatnonzero(now == what))[0]] = what
  near, first = soon(np.flatnonzero((np.diff(now, prepend=now[0]) != 0) & (now >= 3)))
  following[near] = now[first]
  return following


@functools.cache
def weights():
  return {key: value.astype(np.float32) for key, value in np.load(NET).items() if value.dtype.kind == 'f'}


def network(net, x, stage, rank=MASTER):
  """x[n, 2, 18] -> per frame: chance of winning this stock and the game for player 0, and what that rank does there next."""
  n, stage = len(x), next((i + 1 for i, s in enumerate(STAGES) if s == stage), 0)
  c = lambda k: x[..., k]
  relu, layer = lambda v: np.maximum(v, 0), lambda k, v: v @ net[k + '_w'] + net[k + '_b']
  norm = lambda v: v / np.sqrt((v ** 2).mean(-1, keepdims=True) + 1e-6)
  numbers = np.stack([
      c(2) / 3200, c(3) / 3200, abs(c(2)) / 3200, c(4) / 3200, (c(4) / 3200) ** 2, c(5) / 6000, c(6) == 1, c(6) == 2, c(6) == 3, c(6) >= 4,
      c(7), c(8) / 2, c(8) == 0, c(9), c(10) > 0, c(11) / 10, c(12) / 40, c(13) / 2000, c(14) / 2000, c(15) / 2000, c(16) / 2000,
      c(17).clip(0, 60) / 30, c(17) < 3, c(12) > 0], -1).astype(np.float32)
  char, state = c(CHAR).astype(int).clip(0, 26), c(STATE).astype(int)
  action = np.where(state < 341, state, 341 + char * 60 + (state - 341).clip(0, 59))  # from 341 on each character has their own
  each = relu(layer('enc', np.concatenate([net['char'][char], net['act'][action], numbers], -1)))
  game = np.broadcast_to(np.concatenate([net['stage'][stage], net['rank'][rank + 1]]), (n, 16))
  place = x[..., [X, Y]] / 3200

  def view(a, b):
    d = place[:, b] - place[:, a]
    return np.concatenate([each[:, a], each[:, b], game, d, abs(d[:, :1]), np.sqrt((d ** 2).sum(-1, keepdims=True) + 1e-6)], -1)
  h = relu(layer('in', np.concatenate([view(0, 1), view(1, 0)]).astype(np.float32)))
  k = 0
  while f'a{k}_w' in net:
    h = h + layer(f'z{k}', relu(layer(f'a{k}', norm(h))))
    k += 1
  out = layer('out', norm(h))
  habits = np.exp(out[:n, 2:14] - out[:n, 2:14].max(-1, keepdims=True))
  return 1 / (1 + np.exp(out[:n, 0] - out[n:, 0])), 1 / (1 + np.exp(out[n:, 1] - out[:n, 1])), habits / habits.sum(-1, keepdims=True)


def table(game, k):
  """(frames of the replay in use, x) from the side of player k (0 or 1)."""
  ids = np.array(game.frames.id)
  keep = coach.final_frames(ids)
  keep = keep[ids[keep] >= 0]
  return keep, np.stack([player(game.frames.ports[side].leader.post, keep) for side in (k, 1 - k)], 1)


def style(x, stage):
  """How much more the choices of player 0 look like a master's than like a platinum's, for each of OPTIONS."""
  now, x = choices(x[:, 0, STATE].astype(int), int(x[0, 0, CHAR]))[::AHEAD], x[::AHEAD]
  master, platinum = (np.take_along_axis(network(weights(), x, stage, rank)[2], now[:, None], 1)[:, 0] for rank in (MASTER, PLATINUM))
  score = np.bincount(now, np.log(master + 1e-9) - np.log(platinum + 1e-9), len(OPTIONS)) / len(x)
  score[-1] = 0  # getting hit is not a choice
  return score


def level(styles):
  """Of one or more games: % of the games of platinum, diamond and master players that they beat, and the choices furthest from a master's."""
  known, mean = np.load(NET), np.mean(styles, 0)
  far = (mean[:-1] - known['style_mean']) / known['style_sd']
  return [round(100 * float(np.mean(known['levels'][k] < mean.sum()))) for k in range(3)], [OPTIONS[k] for k in np.argsort(far)[:2] if far[k] < 0]


class Replay:
  """A game from the side of player k (0 or 1)."""

  def __init__(self, game, k):
    keep, self.x = table(game, k)
    ports = [game.frames.ports[k], game.frames.ports[1 - k]]
    self.first, self.stage = int(game.frames.id[int(keep[0])].as_py()), game.start.stage
    self.me, self.rival = (coach.Side(p, keep) for p in ports)
    stick = ports[0].leader.pre.joystick
    self.stick = np.stack([np.array(stick.x)[keep], np.array(stick.y)[keep]], 1)
    parts = [network(weights(), self.x[i:i + 4096], self.stage) for i in range(0, len(self.x), 4096)]
    self.chance, self.win, self.habits = (np.concatenate(p) for p in zip(*parts))

  def off_stage(self, i, who=0):
    x, y, air = self.x[i, who, [X, Y, AIR]]
    return bool(abs(x / 64) > STAGES.get(self.stage, 80) and air or y / 64 < -8)

  def percent(self, i, who=0):
    return int(self.x[i, who, PERCENT] / 32)

  def alive_until(self, i):
    """i is where the next stock begins: the last frame before the death."""
    while i > 1 and self.me.state[i - 1] <= 10:
      i -= 1
    return i - 1

  def special(self, i):
    """Which B move is going on, by where the stick was when it began."""
    while i > 0 and self.me.state[i - 1] >= 341:
      i -= 1
    x, y = max(self.stick[max(0, i - 2):i + 1], key=lambda v: abs(v).sum())
    way = 'neutral B' if max(abs(x), abs(y)) < .5 else 'side B' if abs(x) >= abs(y) else 'up B' if y > 0 else 'down B'
    return {(1, 'neutral B'): 'laser', (22, 'neutral B'): 'laser', (1, 'down B'): 'shine', (22, 'down B'): 'shine',
            (15, 'down B'): 'Rest'}.get((self.me.character, way), way)


# Why

def explain(r, s):
  """(kind, title, what happened, what to do) of the punish that begins on frame s."""
  states, before, now = r.me.state, int(r.me.state[s - 1]), int(r.me.state[s])
  grabbed = 223 <= now <= 232
  move = name(coach.MOVES.get(int(r.rival.landed[s]), 'a hit'))
  hit = t('got grabbed', 'te agarró') if grabbed else t(f'got hit by {move}', f'te dio con {move}')
  doing = coach.situation(before, r.me.character)
  same = lambda test: next((k for k in range(min(s, 300)) if not test(int(states[s - 1 - k]))), 300)  # frames in a row
  if r.off_stage(s - 1):
    if r.x[s - 1, 0, JUMPS]:
      return 'recovery', t('Caught on the way back', 'Te cazó volviendo al escenario'), t(f'You were off stage and {hit}.', f'Estabas fuera y {hit}.'), t(
          'You still had a jump: keep it until you see what they do, and change your timing.', 'Aún tenías salto: guárdalo hasta ver qué hace y cambia el momento de volver.')
    return 'recovery', t('Caught on the way back', 'Te cazó volviendo al escenario'), t(
        f'You were off stage, with no jumps left, and {hit}.', f'Estabas fuera, ya sin saltos, y {hit}.'), t(
        'Mix up your recovery: height, timing, and ledge or stage.', 'Varía la vuelta: altura, momento y si vas al borde o al escenario.')
  if before in coach.AERIAL_LANDING:
    move = ATTACKS[before]
    began = s - 1
    while began and states[began - 1] == before:
      began -= 1
    if r.me.cancel[began] == 2:
      return 'lcancel', t(f'Missed L-cancel: {move}', f'L-cancel fallado: {move}'), t(
          f'Landing your {move} left you open and you {hit}.', f'Al aterrizar el {move} te quedaste vendido y {hit}.'), t(
          'Press L, R or Z in the last 7 frames before you touch the ground.', 'Pulsa L, R o Z en los 7 fotogramas antes de tocar el suelo.')
    return 'landing', t(f'You landed your {move} in their range', f'Aterrizaste el {move} a su alcance'), t(
        f'The L-cancel was fine, but you came down in front of them and {hit}.', f'El L-cancel estaba bien, pero caíste delante y {hit}.'), t(
        f'Do the {move} later, closer to the ground, or land behind them.', f'Haz el {move} más tarde, más pegado al suelo, o cae por detrás.')
  if 65 <= before <= 69:
    move = ATTACKS[before]
    return 'aerial', t(f'Your {move} lost the trade', f'Perdiste el intercambio con el {move}'), t(
        f'You {hit} in the middle of your {move}.', f'{hit[0].upper() + hit[1:]} en mitad de tu {move}.'), t(
        'Their move was faster or longer: wait for it to miss, then go in.', 'Su golpe era más rápido o más largo: espera a que falle y entra después.')
  if before in ATTACKS:
    move = ATTACKS[before]
    return 'whiff', t(f'Punished {move}', f'Castigado: {move}'), t(f'You {hit} before your {move} ended.', f'{hit[0].upper() + hit[1:]} antes de que acabara tu {move}.'), t(
        f'Use {move} only when it will reach; otherwise move and wait for their mistake.', f'Usa {move} solo si llega seguro; si no, muévete y espera su fallo.')
  if doing == 'special move':
    move = name(r.special(s - 1))
    return 'special', t(f'Punished {move}', f'Castigado: {move}'), t(f'You {hit} during {move}.', f'{hit[0].upper() + hit[1:]} mientras hacías {move}.'), t(
        f'It leaves you open for a moment: use {move} far away or when they cannot answer.', f'Te deja vendido un momento: usa {move} lejos o cuando no pueda responder.')
  if doing == 'grabbing':
    return 'whiffgrab', t('Missed grab', 'Agarre fallado'), t(f'Your grab caught nothing and you {hit}.', f'Tu agarre no cogió nada y {hit}.'), t(
        'A missed grab is very slow: grab a shield or a landing.', 'Un agarre fallado es muy lento: agarra un escudo o un aterrizaje.')
  if doing == 'lying on the ground':
    return 'tech', t('No tech', 'No hiciste tech'), t(f'You stayed on the ground and {hit}.', f'Te quedaste en el suelo y {hit}.'), t(
        'Press L or R just before you hit the ground, and change where you go.', 'Pulsa L o R justo antes de tocar el suelo y varía hacia dónde sales.')
  if doing == 'teching':
    return 'techread', t('They read your tech', 'Te leyó el tech'), t(f'They waited for you after the tech and you {hit}.', f'Te esperó al salir del tech y {hit}.'), t(
        'Change it: in place, towards them or away.', 'Cámbialo: en el sitio, hacia delante o hacia atrás.')
  if doing == 'shielding':
    held = same(lambda v: 178 <= v <= 182) / 60
    return 'shieldgrab' if grabbed else 'shield', t('Grabbed in shield', 'Te agarró en el escudo') if grabbed else t('Your shield did not hold', 'El escudo no te salvó'), t(
        f'You had been shielding for {held:.1f} s and {hit}.', f'Llevabas {held:.1f} s con el escudo y {hit}.'), t(
        'Do not stay in shield: jump, wavedash or grab as soon as they miss.', 'No te quedes en el escudo: salta, haz wavedash o agarra en cuanto falle.')
  if doing == 'rolling or spotdodging':
    return 'roll', t('Punished dodge', 'Esquiva castigada'), t(f'You {hit} as the dodge ended.', f'{hit[0].upper() + hit[1:]} al salir de la esquiva.'), t(
        'It is slow and easy to read. Better dash back, or shield and jump.', 'Es lenta y se ve venir. Mejor dash atrás, o escudo y salto.')
  if doing == 'airdodging' or doing == 'landing' and 236 in states[max(0, s - 25):s]:
    return 'wavedash', t('Punished airdodge', 'Airdodge castigado'), t(f'You {hit} during your airdodge or wavedash.', f'{hit[0].upper() + hit[1:]} durante el airdodge o wavedash.'), t(
        'Do it out of their range, or backwards.', 'Hazlo fuera de su alcance o hacia atrás.')
  if doing == 'helpless fall':
    return 'helpless', t('Falling helpless', 'Caías indefenso'), t(f'You could do nothing and {hit}.', f'No podías hacer nada y {hit}.'), t(
        'Aim for the ledge or a platform, not in front of them.', 'Apunta al borde o a una plataforma, no delante suyo.')
  if doing == 'on the ledge':
    return 'ledge', t('Hit at the ledge', 'Te dio en el borde'), t(f'You {hit} hanging or getting up.', f'Colgado o subiendo, {hit}.'), t(
        'Let go and come back with an aerial or a wavedash, and change it every time.', 'Suéltate y vuelve con un aéreo o wavedash, y ve cambiando.')
  if doing == 'jumping or falling':
    return 'jump', t('Caught in the air', 'Te cazó en el aire'), t(f'You were in the air without attacking and {hit}.', f'Estabas en el aire sin atacar y {hit}.'), t(
        'There is no shield in the air: jump to attack or to reach a platform.', 'En el aire no hay escudo: salta para atacar o para ir a una plataforma.')
  if doing == 'dashing or running':
    if (r.x[s - 1, 1, X] - r.x[s - 1, 0, X]) * r.x[s - 1, 0, 7] > 0:
      return 'dash', t('You ran into it', 'Corriste hacia su golpe'), t(f'You were running at them and {hit}.', f'Ibas corriendo hacia tu rival y {hit}.'), t(
          'Stop outside their range, dash back, and punish the miss.', 'Frena fuera de su alcance, haz dash atrás y castiga cuando falle.')
    return 'dash', t('Caught running away', 'Te alcanzó huyendo'), t(f'You were running away and {hit}.', f'Ibas corriendo hacia fuera y {hit}.'), t(
        'You cannot defend with your back turned: wavedash back facing them.', 'De espaldas no puedes defenderte: haz wavedash atrás sin girarte.')
  still = same(lambda v: coach.situation(v, r.me.character) in NEUTRAL)
  if still >= 20:
    return 'idle', t('Hit standing still', 'Te dio en parado'), t(f'You had been almost still for {still / 60:.1f} s and {hit}.', f'Llevabas {still / 60:.1f} s casi en parado y {hit}.'), t(
        'At that distance keep moving: dash back, shield or a quick hit.', 'A esa distancia hay que moverse: dash atrás, escudo o un golpe rápido.')
  j = max(s - 1 - still, 0)
  last = coach.situation(int(states[j]), r.me.character)
  ended = name(r.special(j) if last == 'special move' else ATTACKS.get(int(states[j])) or JUST.get(last, 'changing action'))
  return 'late', t('You ended in their range', 'Acabaste a su alcance'), t(f'Right after {ended}, before you did anything else, you {hit}.', f'Justo después de {ended}, antes de hacer nada más, {hit}.'), t(
      'Think where each action ends: far from them, or with shield ready.', 'Piensa dónde acaba cada acción: lejos, o con el escudo listo.')


def comeback(r, left, death):
  """A life lost off the stage after a cheap hit, or without any: what was tried to get back."""
  states, last, did = r.me.state, r.alive_until(death), []
  for i in range(left, last + 1):
    if states[i] == states[i - 1]:
      continue
    jumped = states[i] in (27, 28) or r.me.character in coach.MULTIJUMP and 341 <= states[i] <= 345
    what = 'double jump' if jumped else 'airdodge' if states[i] == 236 else r.special(i) if states[i] >= 341 > states[i - 1] else None
    if what and what not in did[-1:]:
      did.append(what)
  hits, jumps = int((np.diff(r.me.percent[left:last + 1]) > 0).sum()), int(r.x[last, 0, JUMPS])
  used, percent = ', '.join(map(name, did or ['nothing'])), r.percent(left)
  what = t(f'You left the stage at {percent}% and used: {used}. ', f'Saliste del escenario con {percent}% y usaste: {used}. ') + (
      t(f'You got hit {hits} more times.', f'Recibiste {hits} golpes más fuera.') if hits > 1 else
      t('You got hit once more.', 'Recibiste otro golpe fuera.') if hits else t('Nobody touched you out there.', 'Nadie te tocó fuera.')) + (
      t(' You still had a jump.', ' Te sobró algún salto.') if jumps else '')
  todo = (t('Use the jump before you fall: it was your best way back.', 'Gasta el salto antes de caer: era tu mejor vuelta.') if jumps else
          t('After an airdodge you are helpless: only if it reaches the ledge.', 'El airdodge te deja indefenso: solo si llega al borde.') if 'airdodge' in did else
          t('They were waiting: change height and timing, or go straight to the ledge.', 'Te esperaban: cambia la altura y el momento, o ve directo al borde.') if hits else
          t('Start going back earlier and from higher, aiming at the ledge.', 'Empieza a volver antes y desde más arriba, apuntando al borde.'))
  return 'comeback', t('You did not make it back', 'No volviste al escenario'), what, todo


def ending(r, s, death):
  """How the stock ended, for a punish that begins on frame s."""
  last = r.alive_until(death)
  percent, hits = r.percent(last), int((np.diff(r.me.percent[s - 1:last + 1]) > 0).sum())
  side = coach.t({0: 'bottom', 1: 'side', 2: 'side'}.get(int(r.me.state[last + 1]), 'top'))
  return t(f' You died at {percent}% ({side})', f' Moriste con {percent}% ({side})') + (t(f' after {hits} hits.', f' tras {hits} golpes.') if hits > 1 else '.')


def escape(r, hits):
  """The last of the hits (of coach.follow_ups) that you could have avoided, in a sentence, or nothing."""
  for a, b, free, di in reversed(hits):
    move = r.me.hit_by(r.rival, b)
    move, percent = t('hit', 'golpe') if move == 'other' else name(move), r.percent(b)
    if free >= 5:  # less is hard to use
      return t(f' The {move} at {percent}% was not guaranteed: you had {free} frames to act.',
               f' El {move} del {percent}% no era seguro: tuviste {free} fotogramas para actuar.')
    if di and di[0] >= coach.FAR:
      where = coach.t(coach.stick(*di[1:]))
      return t(f' On the hit before the {move} at {percent}%, DI {where} left you {di[0]:.0f} units further from where they were.',
               f' En el golpe anterior al {move} del {percent}%, con DI hacia {where} quedabas {di[0]:.0f} unidades más lejos de donde estaba.')
  return ''


def find(r, least=.08):
  """The mistakes of a Replay, the most expensive first. s: the frame where it shows; d: a moment before, when you could still choose."""
  chance, me, rival, n, found = r.chance, r.me, r.rival, len(r.x), []
  deaths = list(np.flatnonzero(np.diff(me.stocks) < 0) + 1)
  follow_ups = coach.follow_ups(me, rival, r.stage)
  matters = dict(zip(*(np.load(NET)[k].tolist() for k in ('kinds', 'weights'))))

  def add(s, d, end, before, after, killed, why):
    found.append(dict(s=int(s), d=int(d), end=int(end), before=float(before), after=float(after), drop=float(before - after), killed=killed,
                      kind=why[0], title=why[1], what=why[2], todo=why[3]))

  for s, _, killed in coach.openings(me.state, me.percent, me.stocks):
    if s < 30:
      continue
    end = next((i for i in deaths if i >= s), n - 1) if killed else next((i for i in range(s + 5, n) if is_free(me.state[i:i + 20]).all()), n - 1)
    d = s - 1
    while d > max(0, s - 60) and not (is_free(me.state[d]) and not between(me.state[d], 178, 180)):
      d -= 1
    d = max(d - 6, 0)
    before, after = float(np.median(chance[max(0, d - 6):d + 7])), 0. if killed else float(chance[end])
    why, avoid = explain(r, s), escape(r, [h for h in follow_ups if s <= h[0] and h[1] <= end])
    if killed:
      gone = np.flatnonzero(chance[s:end] < before / 2)
      half = s + int(gone[0]) if len(gone) else end - 1
      left = next((i for i in range(half, s, -1) if not r.off_stage(i)), s) + 1
      if r.off_stage(half) and half - s > 40 and half - left > 15 and chance[s:left].min() > .7 * before:
        why, s, d = comeback(r, left, end), left, left  # the hit was cheap; the way back was not
      else:
        why = (*why[:2], why[2] + ending(r, s, end) + avoid, why[3])
    else:
      why = (*why[:2], why[2] + avoid, why[3])
    add(s, d, end, before, after, killed, why)

  for i in deaths:  # nobody had hit you
    if not any(m['killed'] and m['s'] <= i <= m['end'] for m in found):
      last = r.alive_until(i)
      left = next((k for k in range(last, max(0, last - 400), -1) if not r.off_stage(k)), max(0, last - 200)) + 1
      add(left, left, i, chance[max(0, left - 10)], 0, True, ('sd', *comeback(r, left, i)[1:]))

  for s, _, killed in coach.openings(rival.state, rival.percent, rival.stocks):  # the advantage was yours
    end = next((i for i in range(s + 5, n) if is_free(rival.state[i:i + 20]).all()), n - 1)
    peak, end = s + int(np.argmax(chance[s:end + 1])), min(end + 30, n - 1)
    if killed or end >= n - 30 or is_hurt(me.state[peak:end]).any() or r.off_stage(end) or me.stocks[end] < me.stocks[peak]:
      continue
    percent = r.percent(peak, 1)
    if any(r.off_stage(i, 1) for i in range(peak, end - 30, 5)):
      why = ('edgeguard', t('You let them come back', 'Le dejaste volver'), t(f'They were off stage at {percent}% and came back without another hit.', f'Estaba fuera del escenario con {percent}% y volvió sin recibir otro golpe.'),
             t('Get to the ledge first: hold it, or go out and hit.', 'Llega antes al borde: cógelo, o sal a golpear.'))
    else:
      why = ('drop', t('Dropped combo', 'Se te escapó el combo'), t(f'You had them at {percent}% and they got away without another hit.', f'Lo tenías con {percent}% y se te escapó sin otro golpe.'),
             t('After the first hit, dash after them and cover where they will land.', 'Tras el primer golpe, síguele con dash y cubre donde va a caer.'))
    add(peak, peak, end, chance[peak], chance[end], False, why)

  found = sorted((m for m in found if m['drop'] >= least), key=lambda m: -m['drop'] * matters.get(m['kind'], 1.))
  chosen = []
  for m in found:  # one per moment
    if all(m['s'] > o['end'] or m['end'] < o['s'] for o in chosen):
      act = next((i for i in range(m['d'], m['s'] + (r.alive_until(m['end']) - m['s'] if m['kind'] in ('comeback', 'sd') else 0) + 1)
                  if me.state[i] == 38 or is_free(me.state[i])), None)  # the first moment with a choice
      m['masters'] = []
      if act is not None:
        habits = r.habits[act].copy()
        habits[-1] = 0  # getting hit is not a choice
        m['masters'] = [(OPTIONS[k], float(habits[k] / habits.sum())) for k in np.argsort(-habits)[:3] if habits[k] > .03 * habits.sum()]
      chosen.append(m)
  return chosen
