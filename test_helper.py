"""Run with: python test_helper.py"""
import contextlib
import os
import pathlib
import subprocess
import tempfile
import time
import winreg

import helper

# Windows says who has a file open
with tempfile.TemporaryDirectory() as folder:
  file = pathlib.Path(folder) / 'ñ.iso'
  with open(file, 'w'):
    assert helper.users(file) == {os.getpid()}
  assert helper.users(file) == set()

assert helper.claim('ChristmasRestTest') and not helper.claim('ChristmasRestTest')
assert helper.is_open('ChristmasRestTest') and not helper.is_open('ChristmasRestTestOther')

# What it does each second. A round is (open Dolphins, those with our ISO, is the program open)
US, OTHER = 10, 20
nothing = (set(), set(), False)


def rounds(*steps, before=()):
  """Runs the helper through these rounds, then turns it off. Returns the Dolphins it closed."""
  now, left, closed, opened = [None], list(steps), [], []
  def registered():
    now[0] = left.pop(0) if left else None
    return subprocess.list2cmdline(helper.command('--watch')) if now[0] else None
  fake = dict(claim=lambda name: True, our_iso=lambda: 'ours', registered=registered, dolphins=lambda: set(now[0][0]),
              users=lambda iso: set(now[0][1]) if now[0] else set(before), is_open=lambda name: now[0][2],
              close=lambda pid: closed.append(pid) or True)
  real = {name: getattr(helper, name) for name in fake}
  popen, subprocess.Popen = subprocess.Popen, lambda *a, **k: opened.append(a)
  try:
    vars(helper).update(fake)
    helper.watch(wait=0)
  finally:
    vars(helper).update(real)
    subprocess.Popen = popen
  assert len(opened) == len(closed)
  return closed


game, other, both = ({US}, {US}, False), ({OTHER}, set(), False), ({US, OTHER}, {US}, False)
ours = ({US}, {US}, True)
assert rounds(nothing, game, game) == [US]
assert rounds(({US}, set(), False), game, game) == [US]            # opened from the list, in the same Dolphin
assert rounds(nothing, game, nothing) == []                         # the list only looked at the ISO
assert rounds(other, other, other) == []                            # another game
assert rounds(both, both, both) == []                               # something else is open too
assert rounds(ours, ours, game, game, game) == []                   # the program's own game, when the program closes
assert rounds(game, game, game, before={US}) == []                  # already playing when the helper was turned on
assert rounds(ours, nothing, ({30}, {30}, False), ({30}, {30}, False)) == [30]

# On and off, in a registry key of our own
helper.RUN = r'Software\ChristmasRestTest'
popen, subprocess.Popen = subprocess.Popen, lambda *a, **k: None
try:
  assert helper.registered() is None
  helper.turn(False)
  helper.turn(True)
  assert '--watch' in helper.registered()
  helper.turn(False)
  assert helper.registered() is None
finally:
  subprocess.Popen = popen
  with contextlib.suppress(OSError):
    winreg.DeleteKey(winreg.HKEY_CURRENT_USER, helper.RUN)

# Closing a program waits until it is gone, with exit code 0
victim = subprocess.Popen(['ping', '-n', '30', '127.0.0.1'], stdout=subprocess.DEVNULL)
time.sleep(.3)
assert helper.close(victim.pid) and victim.wait(1) == 0
print('ok')
