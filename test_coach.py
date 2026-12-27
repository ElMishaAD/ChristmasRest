"""Run with: python test_coach.py"""
import string
import types

import numpy as np

import coach

# 10%, 20 free frames, 5% more: one opening. 60 free frames later, another one that kills.
state = np.array([14] * 5 + [75] * 10 + [14] * 20 + [75] * 10 + [14] * 60 + [75] * 10 + [0] * 5)
percent = np.array([0] * 5 + [10] * 30 + [15] * 70 + [40] * 10 + [0] * 5)
stocks = np.array([4] * 115 + [3] * 5)
assert coach.openings(state, percent, stocks) == [(5, 15.0, False), (105, 25.0, True)]

# Frames 2 and 3 were rolled back and stored again
assert coach.final_frames(np.array([1, 2, 3, 2, 3, 4])).tolist() == [0, 3, 4, 5]

shield = np.zeros(60, bool)
assert coach.nearest_press(shield, 50) is None
shield[40:45] = True
assert coach.nearest_press(shield, 50) == -10
shield[52] = True
assert coach.nearest_press(shield, 50) == 2


def side(**data):
  s = coach.Side.__new__(coach.Side)
  n = len(data['state'])
  s.__dict__.update(dict(percent=np.zeros(n), stocks=np.full(n, 4), cancel=np.zeros(n, int), landed=np.zeros(n, int),
                         shield=np.zeros(n, bool), character=1, stuck=np.zeros(n, bool), lag=np.zeros(n, bool), air=np.zeros(n, bool),
                         at=np.zeros((n, 2)), push=np.zeros((n, 2)), moved=np.zeros((n, 2))), **data)
  return s


# Hit by a down B, airdodges off stage and falls helpless to the bottom
state = np.array([14] * 5 + [75] * 10 + [236] * 10 + [35] * 10 + [0] * 5)
percent = np.where(np.arange(40) < 5, 0, 20)
me = side(state=state, percent=percent, stocks=np.where(np.arange(40) < 35, 4, 3))
me.count(side(state=np.full(40, 14), landed=np.full(40, 21)))
assert me.deaths == [dict(percent=20.0, move='down B', helpless=True, side='bottom')]
assert me.opened_by == {'down B': 1} and me.doing == {'standing': 1}

# Two missed L-cancels: one press as the aerial starts, one too early
state = np.array(([14] * 5 + [66] * 30 + [71] * 5) * 2)
cancel, shield = np.zeros(80, int), np.zeros(80, bool)
cancel[[35, 75]] = 2
shield[[7, 60]] = True
me = side(state=state, cancel=cancel, shield=shield)
me.count(side(state=np.full(80, 14)))
assert me.cancels == {('fair', False): 2}
assert me.misses == {'only pressed as the aerial started': 1, 'too early': 1}, me.misses

# Four hits: the second lands 3 frames after control is back, the third in the air with no way out, the fourth is the same move again
n = 60
stuck, lag, air = (np.zeros(n, bool) for _ in range(3))
stuck[5:12] = stuck[15:50] = lag[15:20] = air[20:50] = True
percent = np.select([np.arange(n) < k for k in (5, 15, 40, 45)], [0, 10, 20, 30], 40)
state = np.where(stuck, 88, 14)
at, push = np.zeros((n, 2)), np.zeros((n, 2))
me = side(state=state, percent=percent, stuck=stuck, lag=lag, air=air, at=at, push=push)
attacker = side(state=np.array([44] * 10 + [56] * 20 + [68] * 30), landed=np.full(n, 8))


def hit(angle, start, rival, turned=0):
  """The victim leaves from start at this angle (degrees) with no DI, or turned by it, and the rival waits at the end."""
  way = np.array([[np.cos(np.radians(v)), np.sin(np.radians(v))] for v in (angle, angle + turned)])
  push[15:20], push[20:] = 3 * way[0], 3 * way[1]
  at[20:40] = start + np.array([3 * i - .051 * i * (i + 1) / 2 for i in range(20)])[:, None] * way[1]
  attacker.at[39] = rival
  return coach.follow_ups(me, attacker, 32)


assert hit(90, (0, 30), (0, 0)) == [(5, 15, 3, None), (15, 40, 0, None)]  # from below, straight up is already the furthest
_, (_, _, _, (far, x, y)) = hit(90, (0, 30), (0, 77))  # right where you are going
assert 14 < far < 15 and abs(x) == 1 and abs(y) < 1e-9, (far, x, y)
_, (_, _, _, (far, x, y)) = hit(90, (0, 30), (15, 75), turned=-18)  # DI to the right took you to them
assert 28 < far < 30 and coach.stick(x, y) == 'left', (far, x, y)
assert hit(90, (0, 30), (0, 77), turned=18)[1][3][1] > 0  # no more to the left: only the right is left
assert coach.stick(*hit(0, (0, 5), (0, 0))[1][3][1:]) == 'up'  # DI down would go through the floor
assert hit(90, (235, 30), (235, 77))[1][3][1] < 0 and hit(90, (0, 145), (0, 192))[1][3] is None  # further out, or higher, you would die
at[39] += 5  # bounced off something on the way
assert coach.follow_ups(me, attacker, 32)[1][3] is None
me.count(attacker)
assert me.combos[0][:3] == ('utilt', 'utilt', 3) and [len(c) if c else c for c in coach.combos([me])[1:]] == [1, []] and coach.combos([me])[0] == 2
assert [coach.stick(*v) for v in ((1, 0), (0, 1), (-1, 0), (0, -1), (-1, -1))] == ['right', 'up', 'left', 'down', 'down and left']

fields = lambda text: [(name, spec) for _, name, spec, _ in string.Formatter().parse(text) if name is not None]
for english, spanish in coach.SPANISH.items():
  assert len(fields(english)) == len(fields(spanish)), english
print('ok')
