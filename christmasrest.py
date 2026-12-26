"""ChristmasRest: practice Melee, play against AIs and find out why you lose, all from the game's own menu.

This window only asks for Slippi and the player's ISO. Then it builds the ChristmasRest ISO, opens it, and gets out of the way:
game.py answers what the menu of the game asks for.
"""
import multiprocessing
import sys

if __name__ == '__main__':
  multiprocessing.freeze_support()  # in the .exe, the game's processes start here: they do not need this window
if __name__ == '__main__' and '--watch' in sys.argv:  # before the big libraries, which the helper does not need
  import helper
  helper.watch()
  sys.exit()

import os
os.environ.setdefault('OPENBLAS_NUM_THREADS', '4')  # before numpy: it reserves 30 MB per thread in each of our three processes

import contextlib
import json
import pathlib
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import ai
import coach
import helper
import melee_iso
from slippi_ai.gui import settings as slippi

DATA, SETTINGS = helper.DATA, helper.SETTINGS
SPANISH = {
    'Slippi Dolphin folder': 'Carpeta de Slippi Dolphin', 'Melee ISO (NTSC 1.02)': 'ISO de Melee (NTSC 1.02)',
    'Choose...': 'Elegir...', 'Open the game': 'Abrir el juego',
    'Everything is inside the game: AIs, training and the replay coach. Your controller is port 1.\n'
    'The first time, this makes a ChristmasRest ISO from yours (about 1.4 GB). Your ISO is not changed.':
        'Todo está dentro del juego: las IAs, el entrenamiento y el coach de replays. Tu mando es el puerto 1.\n'
        'La primera vez se crea la ISO de ChristmasRest a partir de la tuya (unos 1,4 GB). Tu ISO no cambia.',
    'AIs by vladfi1 (phillip). Never use bots in Slippi Ranked or Unranked.':
        'IAs de vladfi1 (phillip). Nunca uses bots en Ranked ni Unranked de Slippi.',
    'Choose the Slippi Dolphin folder.': 'Elige la carpeta de Slippi Dolphin.',
    'That folder has no Slippi Dolphin.': 'En esa carpeta no está Slippi Dolphin.', 'Choose your Melee ISO.': 'Elige tu ISO de Melee.',
    'That is not an unmodified Melee NTSC 1.02 ISO.': 'Esa no es una ISO de Melee NTSC 1.02 sin modificar.',
    'Close Dolphin first.': 'Cierra antes Dolphin.', 'Checking your ISO...': 'Comprobando tu ISO...',
    'Preparing the ChristmasRest ISO...': 'Preparando la ISO de ChristmasRest...', 'Opening the game...': 'Abriendo el juego...',
    'Playing. Keep this window open, minimized; it closes with the game.':
        'Jugando. Deja esta ventana abierta, minimizada; se cierra con el juego.',
    "When I open ChristmasRest from Slippi's game list, open this program too":
        'Cuando abra ChristmasRest desde la lista de juegos de Slippi, abrir también este programa',
    "Do you want the AIs to work too when you open ChristmasRest from Slippi's game list?\n\n"
    'A small helper will start with Windows and wait in the background. When you open ChristmasRest there, it closes that window and '
    'opens the game again with this program connected. It does nothing with other games.\n\nYou can change it later in this window.':
        '¿Quieres que las IAs funcionen también cuando abras ChristmasRest desde la lista de juegos de Slippi?\n\n'
        'Un pequeño ayudante arrancará con Windows y esperará en segundo plano. Cuando abras ChristmasRest ahí, cerrará esa ventana y '
        'volverá a abrir el juego con este programa conectado. Con otros juegos no hace nada.\n\nPuedes cambiarlo después en esta ventana.',
    'Ready.': 'Listo.', 'Something failed: {}': 'Algo ha fallado: {}',
}


def t(text, *args):
  text = SPANISH.get(text, text) if coach.spanish else text
  return text.format(*args) if args else text


def build_iso(iso, dolphin):
  """Next to the player's ISO, a folder that Slippi already shows in its game list; in ours if that one is read-only."""
  inside, beside = DATA / 'ChristmasRest.iso', pathlib.Path(iso).with_name('ChristmasRest.iso')
  if beside.exists() and not melee_iso.is_ours(beside):  # never write over a game of the player
    return melee_iso.build(iso, dolphin, inside)
  try:
    ours = melee_iso.build(iso, dolphin, beside)
  except PermissionError:
    return melee_iso.build(iso, dolphin, inside)
  with contextlib.suppress(OSError):
    melee_iso.name_in_slippi(dolphin)
    inside.unlink(missing_ok=True)  # beta 0.5 kept it there
  return ours


class Problem(Exception):
  """Something the player can fix; the message says what."""


def saved(path):
  try:
    return json.loads(path.read_text(encoding='utf-8'))
  except (OSError, ValueError):
    return {}


class App:
  def __init__(self, root):
    self.root, self.events, self.session, self.log = root, queue.Queue(), None, []
    self.saved = saved(SETTINGS)
    found_dolphin, found_iso = slippi.detect_slippi()
    self.dolphin = tk.StringVar(value=self.saved.get('dolphin') or found_dolphin)
    self.iso = tk.StringVar(value=self.saved.get('iso') or found_iso)
    self.status = tk.StringVar(value=t('Ready.'))
    self.helper = tk.BooleanVar(value=bool(helper.registered()))
    self.build()
    root.protocol('WM_DELETE_WINDOW', self.close)
    root.after(100, self.poll)
    if self.saved.get('good_iso'):  # not the first time
      self.play()

  def build(self):
    root, snow, ink, white, red, green = self.root, '#f7f3ec', '#22262a', '#ffffff', '#a3202c', '#1f6b45'
    root.title('ChristmasRest')
    root.configure(bg=snow)
    root.resizable(False, False)
    # Our own colors: Windows' native ones turn unreadable with custom or high contrast themes
    style = ttk.Style()
    style.theme_use('clam')
    style.configure('.', background=snow, foreground=ink, fieldbackground=white, font=('Segoe UI', 10))
    style.configure('TButton', background=green, foreground=white, padding=(12, 4))
    style.map('TButton', background=[('disabled', '#d8d4cc'), ('active', '#2a8658')], foreground=[('disabled', '#6b6b6b')])
    style.map('TCheckbutton', background=[('active', snow)])
    style.map('TEntry', fieldbackground=[('readonly', white)], foreground=[('readonly', ink)])
    tk.Label(root, text='ChristmasRest', font=('Segoe UI', 20, 'bold'), fg='white', bg=red, pady=8).pack(fill='x')
    page = ttk.Frame(root, padding=12)
    page.pack(fill='both')
    self.buttons = []
    for row, (label, value, choose) in enumerate((
        ('Slippi Dolphin folder', self.dolphin, self.choose_dolphin), ('Melee ISO (NTSC 1.02)', self.iso, self.choose_iso))):
      ttk.Label(page, text=t(label)).grid(row=row, column=0, sticky='w', pady=3)
      ttk.Entry(page, textvariable=value, state='readonly', width=64).grid(row=row, column=1, padx=8)
      self.buttons.append(ttk.Button(page, text=t('Choose...'), command=choose))
      self.buttons[-1].grid(row=row, column=2)
    for row, text in ((2, 'Everything is inside the game: AIs, training and the replay coach. Your controller is port 1.\n'
                          'The first time, this makes a ChristmasRest ISO from yours (about 1.4 GB). Your ISO is not changed.'),
                      (3, 'AIs by vladfi1 (phillip). Never use bots in Slippi Ranked or Unranked.')):
      ttk.Label(page, text=t(text), wraplength=720).grid(row=row, column=0, columnspan=3, sticky='w', pady=(8, 0))
    ttk.Checkbutton(page, text=t("When I open ChristmasRest from Slippi's game list, open this program too"), variable=self.helper,
                    command=self.turn_helper).grid(row=4, column=0, columnspan=3, sticky='w', pady=(8, 0))
    self.buttons.append(ttk.Button(page, text=t('Open the game'), command=self.play))
    self.buttons[-1].grid(row=5, column=0, sticky='w', pady=(14, 0))
    ttk.Label(page, textvariable=self.status, wraplength=520).grid(row=5, column=1, columnspan=2, sticky='w', padx=8, pady=(14, 0))

  def turn_helper(self):
    try:
      helper.turn(self.helper.get())
    except OSError as e:  # Windows or an antivirus did not allow it
      self.helper.set(bool(helper.registered()))
      messagebox.showerror('ChristmasRest', t('Something failed: {}', e), parent=self.root)

  def ask_helper(self):
    """Once. Off unless the player says yes."""
    if self.saved.get('asked_helper') or self.helper.get():
      return
    self.helper.set(messagebox.askyesno('ChristmasRest', t(
        "Do you want the AIs to work too when you open ChristmasRest from Slippi's game list?\n\n"
        'A small helper will start with Windows and wait in the background. When you open ChristmasRest there, it closes that window and '
        'opens the game again with this program connected. It does nothing with other games.\n\nYou can change it later in this window.'),
        default='no', parent=self.root))
    self.saved['asked_helper'] = True
    self.turn_helper()

  def enable(self, on):
    for button in self.buttons:
      button.configure(state='normal' if on else 'disabled')

  def say(self, text, *args):
    self.events.put(lambda: self.status.set(t(text, *args)))

  def poll(self):
    with contextlib.suppress(queue.Empty):
      while True:
        self.events.get_nowait()()
    if self.session:
      alive = self.session.is_alive()
      for _, message in self.session.poll_logs():
        self.log.append(message)
        if 'Connected to console' in message:
          self.status.set(t('Playing. Keep this window open, minimized; it closes with the game.'))
          self.root.iconify()
      if not alive:
        self.ended()
    self.root.after(100, self.poll)

  def save(self):
    DATA.mkdir(parents=True, exist_ok=True)
    self.saved.update(dolphin=self.dolphin.get(), iso=self.iso.get())
    SETTINGS.write_text(json.dumps(self.saved, indent=2), encoding='utf-8')

  def choose_dolphin(self):
    folder = filedialog.askdirectory(initialdir=self.dolphin.get() or None)
    if folder:
      self.dolphin.set(os.path.normpath(folder))
      self.save()

  def choose_iso(self):
    file = filedialog.askopenfilename(filetypes=[('Melee', '*.iso *.gcm'), ('*', '*.*')])
    if file:
      self.iso.set(os.path.normpath(file))
      self.save()

  def check_files(self, dolphin, iso):
    """The ISO's hash is remembered while the file stays the same."""
    if not dolphin:
      raise Problem('Choose the Slippi Dolphin folder.')
    if slippi.check_dolphin(dolphin):
      raise Problem('That folder has no Slippi Dolphin.')
    if not iso or not os.path.isfile(iso):
      raise Problem('Choose your Melee ISO.')
    stat = os.stat(iso)
    seen = [iso, stat.st_size, stat.st_mtime]
    if self.saved.get('good_iso') != seen:
      self.say('Checking your ISO...')
      if slippi.iso_md5(iso) != slippi.MELEE_102_MD5:
        raise Problem('That is not an unmodified Melee NTSC 1.02 ISO.')
      self.saved['good_iso'] = seen
    if ai.dolphin_running():
      raise Problem('Close Dolphin first.')

  def play(self):
    self.enable(False)
    dolphin, iso, replays = self.dolphin.get(), self.iso.get(), coach.documents() / 'ChristmasRest'

    def prepare():  # in a thread, which talks to the window only through self.events
      try:
        self.check_files(dolphin, iso)
        self.say('Preparing the ChristmasRest ISO...')
        replays.mkdir(parents=True, exist_ok=True)
        ours = build_iso(iso, dolphin)
        melee_iso.configure(ours, coach.spanish, *saved(DATA / 'progress.json').get('characters', (0, 0)))
      except Problem as e:
        self.say(str(e))
      except Exception as e:  # shown to the player
        self.say('Something failed: {}', e)
      else:
        self.events.put(lambda: start(ours))
        return
      self.events.put(lambda: self.enable(True))

    def start(ours):
      self.saved['ours'] = str(ours)
      self.save()
      self.ask_helper()
      self.save()
      self.log = []
      self.status.set(t('Opening the game...'))
      self.session = ai.start(dolphin=dolphin, iso=str(ours), melee=iso, replays=str(replays), data=str(DATA), spanish=coach.spanish)
    threading.Thread(target=prepare, daemon=True).start()

  def ended(self):
    code, self.session = self.session.exitcode, None
    (DATA / 'last-game.log').write_text('\n'.join(self.log), encoding='utf-8')
    if not code:
      self.root.destroy()
      return
    self.status.set(t('Something failed: {}', DATA / 'last-game.log'))
    self.enable(True)
    self.root.deiconify()

  def close(self):
    if self.session:
      self.session.kill()
    self.root.destroy()


def main():
  helper.claim(helper.PROGRAM_OPEN)
  if helper.registered():
    with contextlib.suppress(OSError):
      helper.turn(True)  # this folder may be a new one
  coach.spanish = coach.system_language() == 'es'
  with contextlib.suppress(AttributeError, OSError):  # sharp text on scaled screens
    import ctypes
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
  root = tk.Tk()
  # Tk only prints errors raised by buttons, and there is no console
  root.report_callback_exception = lambda kind, error, trace: messagebox.showerror('ChristmasRest', f'{kind.__name__}: {error}')
  App(root)
  root.mainloop()


if __name__ == '__main__':
  main()
