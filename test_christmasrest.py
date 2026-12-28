"""Run with: python test_christmasrest.py"""
import json
import pathlib
import tempfile
import time
import tkinter as tk

import christmasrest as cr

assert cr.shorten('C:/a/b.iso', lambda s: True) == 'C:/a/b.iso'
assert cr.shorten('C:/a long folder/b.iso', lambda s: len(s) <= 10) == 'C:/…/b.iso'
assert cr.shorten('C:/a', lambda s: False) == '…'


def window():
  root, shown = tk.Tk(), []
  root.withdraw()
  root.iconify, root.deiconify = lambda: shown.append('minimized'), lambda: shown.append('back')
  return root, cr.App(root), shown


def wait(root, done):
  end = time.time() + 10
  while not done():
    assert time.time() < end
    root.update()
    time.sleep(.01)


def close(root):
  for job in root.tk.call('after', 'info'):
    root.after_cancel(job)
  root.destroy()


class Game:
  """Instead of the process of the game, which never opens here."""
  exitcode, alive, logs = 1, True, [('INFO', 'Connected to console')]

  def is_alive(self):
    return self.alive

  def poll_logs(self):
    logs, self.logs = self.logs, []
    return logs


# The window with an invented Slippi and ISO
with tempfile.TemporaryDirectory() as folder:
  folder = pathlib.Path(folder)
  iso = folder / 'melee.iso'
  iso.write_bytes(b'another game')
  cr.DATA, cr.SETTINGS = folder, folder / 'settings.json'
  cr.helper.registered = cr.slippi.check_dolphin = lambda *a: None
  cr.slippi.detect_slippi = lambda: (str(folder), '')
  cr.ai.dolphin_running, cr.ai.start = lambda: True, None
  cr.ai.newer = lambda: 'v9.9.9-beta'
  opened, cr.webbrowser.open = [], lambda url: opened.append(url)
  root, app, _ = window()
  offered = lambda: [w for w in app.page.winfo_children() if w.winfo_class() == 'TButton' and 'v9.9.9' in str(w.cget('text'))]
  wait(root, offered)
  offered()[0].invoke()
  assert opened == ['https://github.com/ElMishaAD/ChristmasRest/releases/tag/v9.9.9-beta']
  cr.ai.newer = lambda: None
  def states():
    return [str(state.cget('text')) for _, _, state, _ in app.files]
  def press_and_wait():
    app.enter(None)
    assert app.bar.winfo_manager() and app.buttons[-1].instate(['disabled'])
    wait(root, lambda: app.buttons[-1].instate(['!disabled']))
    assert not app.bar.winfo_manager()  # it stops with the work
    return app.status.get(), str(app.message.cget('style'))

  assert states() == ['Found', 'Missing'] and app.status.get() == 'Choose your Melee ISO.'
  app.iso.set(str(iso))
  assert states() == ['Found', 'Found'] and app.status.get() == 'Ready.'
  assert press_and_wait() == ('That is not an unmodified Melee NTSC 1.02 ISO.', 'Bad.TLabel') and states() == ['Found', 'Wrong']
  app.dolphin.set(str(folder / '..'))  # changing the other one does not make it good
  assert states() == ['Found', 'Wrong'] and app.status.get() == 'Choose your Melee ISO.'
  iso = iso.rename(folder / 'good.iso')
  app.iso.set(str(iso))
  assert states() == ['Found', 'Found'] and str(app.message.cget('style')) == 'TLabel'
  cr.slippi.iso_md5 = lambda path: cr.slippi.MELEE_102_MD5
  assert press_and_wait() == ('Close Dolphin first.', 'Bad.TLabel') and states() == ['Found', 'Found']
  app.save()
  close(root)

  # Not the first time: it starts without a click, asks once about the helper, minimizes, and comes back if the game fails
  game, asked = Game(), []
  cr.ai.dolphin_running, cr.ai.start = lambda: False, lambda **config: game
  cr.build_iso, cr.melee_iso.configure, cr.coach.documents = lambda *a: folder / 'ours.iso', lambda *a: None, lambda: folder
  cr.helper.turn = lambda on: None
  root, app, shown = window()
  cr.messagebox.askyesno = lambda *a, **k: bool(asked.append(app.bar.winfo_manager()))
  assert app.buttons[-1].instate(['disabled']) and app.bar.winfo_manager()
  wait(root, lambda: shown)
  assert shown == ['minimized'] and asked == [''] and not app.bar.winfo_manager() and app.status.get().startswith('Playing.')
  assert json.loads(cr.SETTINGS.read_text(encoding='utf-8'))['ours'] == str(folder / 'ours.iso')
  game.alive = False
  wait(root, lambda: len(shown) == 2)
  assert shown[1] == 'back' and 'last-game.log' in app.status.get() and app.buttons[-1].instate(['!disabled'])
  close(root)

  # Windows does not let the game start: the window says so and can try again
  def refused(**config):
    raise OSError('refused')
  cr.ai.start = refused
  root, app, _ = window()
  wait(root, lambda: app.buttons[-1].instate(['!disabled']))
  assert app.status.get() == 'Something failed: refused' and not app.bar.winfo_manager()
  close(root)
print('ok')
