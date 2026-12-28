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
import webbrowser
from tkinter import filedialog, font, messagebox, ttk

import ai
import coach
import helper
import melee_iso
from slippi_ai.gui import settings as slippi

DATA, SETTINGS = helper.DATA, helper.SETTINGS
SPANISH = {
    'Slippi Dolphin folder': 'Carpeta de Slippi Dolphin', 'Melee ISO (NTSC 1.02)': 'ISO de Melee (NTSC 1.02)',
    'Choose folder': 'Elegir carpeta', 'Choose ISO': 'Elegir ISO', 'Open the game': 'Abrir el juego',
    'Found': 'Encontrada', 'Missing': 'Falta', 'Wrong': 'Incorrecta',  # said of the folder and of the ISO
    'Never use bots in Slippi Ranked or Unranked.': 'Nunca uses bots en Ranked ni Unranked de Slippi.',
    'The first time, this makes a separate ISO of about 1.4 GB. Yours is not changed.':
        'La primera vez se crea una ISO aparte de unos 1,4 GB. La tuya no cambia.',
    'Your controller is port 1.': 'Tu mando es el puerto 1.',
    'AIs: phillip, by vladfi1, and Faynt, by Frisson Labs (MIT license).':
        'IAs: phillip, de vladfi1, y Faynt, de Frisson Labs (licencia MIT).',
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
    'Download the new version: {}': 'Descargar la versión nueva: {}',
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
    if inside.parent != beside.parent:  # beta 0.5 kept it there
      inside.unlink(missing_ok=True)
  return ours


def shorten(path, fits):
  """A long path keeps its drive and its end, which is what tells one file from another."""
  return next((s for s in (path, *(f'{path[:3]}…{path[i:]}' for i in range(4, len(path)))) if fits(s)), '…')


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
    self.saved, self.wrong = saved(SETTINGS), None  # wrong: the path that turned out to be something else
    found_dolphin, found_iso = slippi.detect_slippi()
    self.dolphin = tk.StringVar(value=self.saved.get('dolphin') or found_dolphin)
    self.iso = tk.StringVar(value=self.saved.get('iso') or found_iso)
    self.status = tk.StringVar()
    self.helper = tk.BooleanVar(value=bool(helper.registered()))
    self.build()
    root.protocol('WM_DELETE_WINDOW', self.close)
    root.after(100, self.poll)
    threading.Thread(target=self.look_for_update, daemon=True).start()
    if self.saved.get('good_iso'):  # not the first time
      self.play()

  def build(self):
    root, snow, ink, white, red, green = self.root, '#f7f3ec', '#22262a', '#ffffff', '#a3202c', '#1f6b45'
    muted, line, edge, off = '#5c574f', '#ddd5c8', '#857d70', '#e6e0d5'
    def px(n):  # Windows' scaling only reaches the text by itself
      return round(n * root.winfo_fpixels('1i') / 96)
    root.title('ChristmasRest')
    root.configure(bg=snow)
    root.resizable(False, False)
    # Our own colors: Windows' native ones turn unreadable with custom or high contrast themes
    style, bold = ttk.Style(), ('Segoe UI', 10, 'bold')
    style.theme_use('clam')
    style.configure('.', background=snow, foreground=ink, font=('Segoe UI', 10))
    style.configure('Muted.TLabel', foreground=muted)
    style.configure('Bold.TLabel', font=bold)
    style.configure('Good.TLabel', foreground=green, font=bold)
    style.configure('Bad.TLabel', foreground=red, font=bold)
    # Without the dotted line of the theme: the focus is a thick edge, easier to see
    style.layout('TButton', [('Button.border', {'sticky': 'nswe', 'children': [
        ('Button.padding', {'sticky': 'nswe', 'children': [('Button.label', {'sticky': 'nswe'})]})]})])
    style.layout('TCheckbutton', [('Checkbutton.indicator', {'side': 'left', 'sticky': ''}), ('Checkbutton.border', {
        'side': 'left', 'children': [('Checkbutton.padding', {'children': [('Checkbutton.label', {})]})]})])
    for name, back, hover, press, text, around, focus in (('TButton', white, '#efe8db', line, ink, edge, ink),
                                                          ('Main.TButton', green, '#185638', '#113f29', white, green, white)):
      style.configure(name, background=back, foreground=text, anchor='center', padding=(px(12), px(5)))
      colors = [('disabled', off), ('pressed', press), ('active', hover)]
      style.map(name, background=colors, foreground=[('disabled', muted)],
                bordercolor=[('disabled', off), ('focus', ink), ('', around)],
                **dict.fromkeys(('lightcolor', 'darkcolor'), [('disabled', off), ('focus', focus), *colors[1:], ('', back)]))
    style.configure('Main.TButton', font=('Segoe UI', 12, 'bold'), padding=px(9))
    # Filled when it is on: this theme marks it with an X, which could read as a no
    style.configure('TCheckbutton', relief='raised', borderwidth=1, indicatorsize=px(13), indicatormargin=(0, 0, px(4), 0), padding=(px(4), px(2)))
    style.map('TCheckbutton', background=[('active', snow)], indicatorbackground=[('selected', green), ('', white)],
              indicatorforeground=[('', white)], **dict.fromkeys(('bordercolor', 'lightcolor', 'darkcolor'), [('focus', ink), ('', snow)]))
    style.configure('TProgressbar', background=green, troughcolor=off, bordercolor=off, lightcolor=green, darkcolor=green, sliderlength=px(96))

    tk.Label(root, text='ChristmasRest', font=('Segoe UI', 20, 'bold'), fg=white, bg=red, bd=0, anchor='w', padx=px(24), pady=px(8)).pack(fill='x')
    page = self.page = ttk.Frame(root, padding=(px(24), px(8), px(24), px(24)))
    page.pack(fill='both')
    for column, width in enumerate((320, 128, 128)):
      page.columnconfigure(column, minsize=px(width))
    measure = font.Font(root, ('Segoe UI', 10)).measure
    self.fits = lambda text: measure(text) <= px(424)
    self.buttons, self.files = [], []
    for row, label, value, missing, button, choose in (
        (0, 'Slippi Dolphin folder', self.dolphin, 'Choose the Slippi Dolphin folder.', 'Choose folder', self.choose_dolphin),
        (3, 'Melee ISO (NTSC 1.02)', self.iso, 'Choose your Melee ISO.', 'Choose ISO', self.choose_iso)):
      state, path = ttk.Label(page), ttk.Label(page, style='Muted.TLabel')
      ttk.Label(page, text=t(label), style='Bold.TLabel').grid(row=row, column=0, sticky='w', pady=(px(12), 0))
      state.grid(row=row, column=1, sticky='e', padx=(0, px(16)), pady=(px(12), 0))
      path.grid(row=row + 1, column=0, columnspan=2, sticky='w', pady=(0, px(12)))
      self.buttons.append(ttk.Button(page, text=t(button), command=choose))
      self.buttons[-1].grid(row=row, column=2, rowspan=2, sticky='ew')
      tk.Frame(page, height=1, bg=line).grid(row=row + 2, column=0, columnspan=3, sticky='ew')
      self.files.append((value, missing, state, path))
      value.trace_add('write', self.look)
    self.buttons.append(ttk.Button(page, text=t('Open the game'), command=self.play, style='Main.TButton'))
    self.buttons[-1].grid(row=6, column=0, columnspan=3, sticky='ew', pady=(px(24), 0))
    self.buttons[-1].focus_set()
    root.bind('<Return>', self.enter)
    self.bar = ttk.Progressbar(page, mode='indeterminate')
    self.show_bar = lambda: self.bar.place(in_=self.buttons[-1], rely=1, y=px(6), relwidth=1, height=px(12))
    self.message = ttk.Label(page, textvariable=self.status, wraplength=px(576))
    self.message.grid(row=7, column=0, columnspan=3, sticky='w', pady=(px(24), px(16)))  # the bar goes in this gap
    tk.Frame(page, height=1, bg=line).grid(row=8, column=0, columnspan=3, sticky='ew', pady=(0, px(16)))
    ttk.Checkbutton(page, text=t("When I open ChristmasRest from Slippi's game list, open this program too"), variable=self.helper,
                    command=self.turn_helper).grid(row=9, column=0, columnspan=3, sticky='w', pady=(0, px(12)))
    for row, (text, kind) in enumerate((
        ('Never use bots in Slippi Ranked or Unranked.', 'Bold.TLabel'), ('Your controller is port 1.', 'TLabel'),
        ('The first time, this makes a separate ISO of about 1.4 GB. Yours is not changed.', 'TLabel'),
        ('AIs: phillip, by vladfi1, and Faynt, by Frisson Labs (MIT license).', 'Muted.TLabel')), 10):
      ttk.Label(page, text=t(text), style=kind, wraplength=px(576)).grid(row=row, column=0, columnspan=3, sticky='w', pady=(px(4), 0))
    self.look()

  def look_for_update(self):
    tag = ai.newer()
    if tag:
      self.events.put(lambda: self.offer(tag))

  def offer(self, tag):
    ttk.Button(self.page, text=t('Download the new version: {}', tag), command=lambda: webbrowser.open(f'https://github.com/{ai.REPO}/releases/tag/{tag}')
               ).grid(row=14, column=0, columnspan=3, sticky='ew', pady=(16, 0))

  def look(self, *_):
    """Says of each file if it is there, and asks for the first one that is not good."""
    ask = []
    for value, missing, state, path in self.files:
      there = os.path.exists(value.get())
      good = there and value.get() != self.wrong
      state.configure(text=t('Found' if good else 'Wrong' if there else 'Missing'), style='Good.TLabel' if good else 'Bad.TLabel')
      path.configure(text=shorten(value.get(), self.fits))
      ask += [] if good else [missing]
    self.show([*ask, 'Ready.'][0])

  def show(self, text, *args, error=False):
    self.status.set(t(text, *args))
    self.message.configure(style='Bad.TLabel' if error else 'TLabel')

  def enter(self, _):
    """Enter presses the button that has the focus; from anywhere else, it opens the game."""
    focus = self.root.focus_get()
    (focus if focus in self.buttons else self.buttons[-1]).invoke()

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
    self.work(False)  # now it waits for the player
    self.helper.set(messagebox.askyesno('ChristmasRest', t(
        "Do you want the AIs to work too when you open ChristmasRest from Slippi's game list?\n\n"
        'A small helper will start with Windows and wait in the background. When you open ChristmasRest there, it closes that window and '
        'opens the game again with this program connected. It does nothing with other games.\n\nYou can change it later in this window.'),
        default='no', parent=self.root))
    self.work(True)
    self.saved['asked_helper'] = True
    self.turn_helper()

  def enable(self, on):
    for button in self.buttons:
      button.configure(state='normal' if on else 'disabled')
    self.work(not on)

  def work(self, on):
    if on:
      self.show_bar()
      self.bar.start(20)
    else:
      self.bar.stop()
      self.bar.place_forget()

  def say(self, text, *args, error=False):
    self.events.put(lambda: self.show(text, *args, error=error))

  def poll(self):
    with contextlib.suppress(queue.Empty):
      while True:
        self.events.get_nowait()()
    if self.session:
      alive = self.session.is_alive()
      for _, message in self.session.poll_logs():
        self.log.append(message)
        if 'Connected to console' in message:
          self.show('Playing. Keep this window open, minimized; it closes with the game.')
          self.work(False)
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
      self.wrong = dolphin
      raise Problem('That folder has no Slippi Dolphin.')
    if not iso or not os.path.isfile(iso):
      raise Problem('Choose your Melee ISO.')
    stat = os.stat(iso)
    seen = [iso, stat.st_size, stat.st_mtime]
    if self.saved.get('good_iso') != seen:
      self.say('Checking your ISO...')
      if slippi.iso_md5(iso) != slippi.MELEE_102_MD5:
        self.wrong = iso
        raise Problem('That is not an unmodified Melee NTSC 1.02 ISO.')
      self.saved['good_iso'] = seen
    if ai.dolphin_running():
      raise Problem('Close Dolphin first.')

  def play(self):
    self.enable(False)
    self.wrong = None
    self.look()
    dolphin, iso, replays = self.dolphin.get(), self.iso.get(), coach.documents() / 'ChristmasRest'

    def prepare():  # in a thread, which talks to the window only through self.events
      try:
        self.check_files(dolphin, iso)
        self.say('Preparing the ChristmasRest ISO...')
        replays.mkdir(parents=True, exist_ok=True)
        ours = build_iso(iso, dolphin)
        melee_iso.configure(ours, coach.spanish, *saved(DATA / 'progress.json').get('characters', (0, 0)))
      except Problem as e:
        self.events.put(self.look)
        self.say(str(e), error=True)
      except Exception as e:  # shown to the player
        self.say('Something failed: {}', e, error=True)
      else:
        self.events.put(lambda: start(ours))
        return
      self.events.put(lambda: self.enable(True))

    def start(ours):
      try:
        self.saved['ours'] = str(ours)
        self.save()
        self.ask_helper()
        self.save()
        self.log = []
        self.show('Opening the game...')
        self.session = ai.start(dolphin=dolphin, iso=str(ours), melee=iso, replays=str(replays), data=str(DATA), spanish=coach.spanish)
      except Exception as e:  # raised here, it would stop poll() and leave the window stuck
        self.show('Something failed: {}', e, error=True)
        self.enable(True)
    threading.Thread(target=prepare, daemon=True).start()

  def ended(self):
    code, self.session = self.session.exitcode, None
    (DATA / 'last-game.log').write_text('\n'.join(self.log), encoding='utf-8')
    if not code:
      self.root.destroy()
      return
    self.show('Something failed: {}', DATA / 'last-game.log', error=True)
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
