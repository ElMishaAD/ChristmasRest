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
                         shield=np.zeros(n, bool), character=1), **data)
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

fields = lambda text: [(name, spec) for _, name, spec, _ in string.Formatter().parse(text) if name is not None]
for english, spanish in coach.SPANISH.items():
  assert len(fields(english)) == len(fields(spanish)), english
print('ok')
