"""Run with: python test_mistakes.py"""
import types

import numpy as np

import coach
import mistakes

net = np.load(mistakes.NET)
assert len(net['kinds']) == len(net['weights']) and set(mistakes.JUST.values()) <= set(mistakes.NAMES)

# Fox and Marth on Final Destination, nobody moving
n = 600
x = np.zeros((n, 2, 18), np.int16)
x[:, 0, mistakes.CHAR], x[:, 1, mistakes.CHAR] = 1, 18
x[:, :, mistakes.STATE], x[:, :, 6], x[:, :, 5] = 14, 4, 6000
x[:, 0, mistakes.X], x[:, 1, mistakes.X], x[:, 0, 7], x[:, 1, 7] = -20 * 64, 20 * 64, 1, -1
floats = {k: v.astype(np.float32) for k, v in net.items() if v.dtype.kind == 'f'}
chance, win, habits = mistakes.network(floats, x, 32)
other, lose, _ = mistakes.network(floats, x[:, ::-1], 32)
assert np.allclose(chance + other, 1, atol=1e-4) and np.allclose(win + lose, 1, atol=1e-4) and np.allclose(habits.sum(1), 1, atol=1e-4)  # both players see the same game
hurt = x.copy()
hurt[:, 0, mistakes.PERCENT] = 120 * 32
assert mistakes.network(floats, hurt, 32)[0][0] < chance[0] - .1


behind = x.copy()
behind[:, 0, 6] = 1
assert mistakes.network(floats, behind, 32)[1][0] < .2 < win[0]  # one stock against four

# The next choice: a jump counts more than a dash, an attack more than a jump, if it comes soon enough
state = np.array([14] * 10 + [20] * 5 + [25] * 5 + [65] * 10 + [14] * 40 + [341] * 5)
after = mistakes.choices(state, 1)
assert after[[0, 19, 30, 45, 46, 69, 74]].tolist() == [3, 3, 0, 0, 5, 5, 0], after
assert mistakes.choices(state, 15)[69] == 2  # for Jigglypuff that is a jump
beaten, far = mistakes.level([mistakes.style(x, 32)])
assert beaten == sorted(beaten, reverse=True) and len(far) <= 2


def side(state, percent, stocks, **more):
  s = coach.Side.__new__(coach.Side)
  s.__dict__.update(dict(state=state, percent=percent, stocks=stocks, cancel=np.zeros(n, int), landed=np.full(n, 14), character=1, stuck=np.zeros(n, bool), lag=np.zeros(n, bool), air=np.zeros(n, bool),
                         at=np.zeros((n, 2)), push=np.zeros((n, 2)), moved=np.zeros((n, 2))), **more)
  return s


# A missed L-cancel, a hit, and off the stage to die
state = np.array([14] * 200 + [66] * 20 + [70] * 10 + [75] * 20 + [35] * 100 + [0] * 50 + [14] * 200)
percent = np.array([20] * 230 + [40] * 120 + [0] * 250)
cancel = np.zeros(n, int)
cancel[220] = 2
r = mistakes.Replay.__new__(mistakes.Replay)
r.me, r.rival = side(state, percent, np.array([4] * 350 + [3] * 250), cancel=cancel), side(np.full(n, 14), np.zeros(n), np.full(n, 4))
r.x, r.stage, r.stick, r.habits = x.copy(), 32, np.zeros((n, 2)), np.full((n, 12), 1 / 12)
r.x[:, 0, mistakes.STATE], r.x[:, 0, mistakes.PERCENT] = state, percent * 32
r.chance = np.array([.5] * 230 + [.2] * 120 + [.4] * 250)
for coach.spanish in (False, True):
  found = mistakes.find(r)
  assert [m['kind'] for m in found] == ['lcancel'] and found[0]['killed'] and found[0]['drop'] == .5, found
  assert 'nair' in found[0]['title'] and '40%' in found[0]['what'] and len(found[0]['masters']) == 3
  assert not mistakes.find(r, least=.6)
print('ok')
