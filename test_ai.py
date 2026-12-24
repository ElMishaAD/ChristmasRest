"""Run with: python test_ai.py"""
import pathlib
import tempfile

import ai


class Console:
  def __init__(self, home, temp_dir):
    self.home, self.temp_dir = str(home), temp_dir and str(temp_dir)

  def _get_dolphin_home_path(self):
    return self.home


def run(console):
  return not list(pathlib.Path(console.home).rglob('user.json'))


with tempfile.TemporaryDirectory() as folder:
  home = pathlib.Path(folder) / 'User'
  login = home / 'Slippi' / 'user.json'
  login.parent.mkdir(parents=True)
  login.write_text('{}')
  # The player's own folder: refuses to start and keeps the login
  try:
    ai._without_account(run)(Console(home, None))
    raise AssertionError('started from the real folder')
  except RuntimeError:
    assert login.exists()
  # The temporary copy: the game starts without a login
  assert ai._without_account(run)(Console(home, folder))
print('ok')
