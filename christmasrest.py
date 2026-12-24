"""ChristmasRest: practice Melee, play against AIs and find out why you lose."""
import argparse
import contextlib
import io
import json
import multiprocessing
import os
import pathlib
import queue
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import ai
import coach
import melee_iso
from slippi_ai import models
from slippi_ai.gui import settings as slippi

DATA = pathlib.Path(os.environ.get('LOCALAPPDATA') or pathlib.Path.home()) / 'ChristmasRest'
SETTINGS = DATA / 'settings.json'
ISO = DATA / 'ChristmasRest.iso'
SPANISH = {
    'Your files': 'Tus archivos', 'Slippi Dolphin folder': 'Carpeta de Slippi Dolphin', 'Melee ISO (NTSC 1.02)': 'ISO de Melee (NTSC 1.02)',
    'Choose...': 'Elegir...', 'Play against an AI': 'Jugar contra la IA', 'Train': 'Entrenar', 'Analyze my replays': 'Analizar mis replays',
    'You play': 'Tú juegas con', 'The AI plays': 'La IA juega con', 'Play': 'Jugar', 'Stop': 'Parar', 'AI': 'IA', 'Level': 'Nivel',
    'Knows your character': 'Conoce a tu personaje', 'Download': 'Descarga', 'ready': 'lista', 'yes': 'sí',
    'Easiest first. In the game, choose the stage and press A on "Play against the AI". You are port 1.':
        'De más fácil a más difícil. En el juego, elige escenario y pulsa A en "Jugar contra la IA". Eres el puerto 1.',
    'AIs by vladfi1 (phillip). Never use bots in Slippi Ranked or Unranked.':
        'IAs de vladfi1 (phillip). Nunca uses bots en Ranked ni Unranked de Slippi.',
    'Opens Melee with the ChristmasRest menu: practice L-cancels and see after each landing if you were early, late or right.\n\n'
    'The first time, it builds the ChristmasRest ISO from yours. Your ISO is not changed. It needs about 1.4 GB.':
        'Abre Melee con el menú de ChristmasRest: practica el L-cancel y mira en cada aterrizaje si has pulsado pronto, tarde o bien.\n\n'
        'La primera vez crea la ISO de ChristmasRest a partir de la tuya. Tu ISO no cambia. Necesita unos 1,4 GB.',
    'My Slippi games': 'Mis partidas de Slippi', 'My games against the AI': 'Mis partidas contra la IA',
    'Other folder...': 'Otra carpeta...', 'Choose the Slippi Dolphin folder.': 'Elige la carpeta de Slippi Dolphin.',
    'That folder has no Slippi Dolphin.': 'En esa carpeta no está Slippi Dolphin.', 'Choose your Melee ISO.': 'Elige tu ISO de Melee.',
    'That is not an unmodified Melee NTSC 1.02 ISO.': 'Esa no es una ISO de Melee NTSC 1.02 sin modificar.',
    'Close Dolphin first.': 'Cierra antes Dolphin.', 'Choose an AI from the list.': 'Elige una IA de la lista.',
    'Checking your ISO...': 'Comprobando tu ISO...', 'Loading the list of AIs...': 'Cargando la lista de IAs...',
    'Downloading {}: {:.0f}%': 'Descargando {}: {:.0f}%', 'Preparing the ChristmasRest ISO...': 'Preparando la ISO de ChristmasRest...',
    'Playing. Close Dolphin or press Stop to finish.': 'Jugando. Cierra Dolphin o pulsa Parar para terminar.',
    'The AI is too slow on this PC: it will play badly.': 'La IA va demasiado lenta en este PC: jugará mal.',
    'Reading replays...': 'Leyendo replays...', 'Ready.': 'Listo.', 'ChristmasRest is open in Dolphin.': 'ChristmasRest está abierto en Dolphin.',
    'Game finished.': 'Partida terminada.', 'Something failed: {}': 'Algo ha fallado: {}',
    '{} AIs': '{} IAs',
}


def t(text, *args):
  text = SPANISH.get(text, text) if coach.spanish else text
  return text.format(*args) if args else text


class Problem(Exception):
  """Something the player can fix; the message says what."""


def documents():
  return coach.documents() / 'ChristmasRest'


class App:
  def __init__(self, root):
    self.root, self.events, self.session, self.busy, self.log = root, queue.Queue(), None, False, []
    try:
      self.saved = json.loads(SETTINGS.read_text(encoding='utf-8'))
    except (OSError, ValueError):
      self.saved = {}
    found_dolphin, found_iso = slippi.detect_slippi()
    self.dolphin = tk.StringVar(value=self.saved.get('dolphin') or found_dolphin)
    self.iso = tk.StringVar(value=self.saved.get('iso') or found_iso)
    self.status = tk.StringVar(value=t('Ready.'))
    self.build()
    root.protocol('WM_DELETE_WINDOW', self.close)
    root.after(100, self.poll)
    self.list_ais()

  def build(self):
    root = self.root
    root.title('ChristmasRest')
    self.colors()
    root.minsize(820, 620)
    tk.Label(root, text='ChristmasRest', font=('Segoe UI', 20, 'bold'), fg='white', bg='#a3202c', pady=8).pack(fill='x')
    files = ttk.LabelFrame(root, text=t('Your files'), padding=8)
    files.pack(fill='x', padx=10, pady=8)
    files.columnconfigure(1, weight=1)
    for row, (label, value, choose) in enumerate((
        ('Slippi Dolphin folder', self.dolphin, self.choose_dolphin), ('Melee ISO (NTSC 1.02)', self.iso, self.choose_iso))):
      ttk.Label(files, text=t(label)).grid(row=row, column=0, sticky='w', pady=2)
      ttk.Entry(files, textvariable=value, state='readonly').grid(row=row, column=1, sticky='ew', padx=6)
      ttk.Button(files, text=t('Choose...'), command=choose).grid(row=row, column=2)
    ttk.Label(root, textvariable=self.status, padding=(10, 4), wraplength=780).pack(side='bottom', fill='x')
    tabs = ttk.Notebook(root)
    tabs.pack(fill='both', expand=True, padx=10)
    pages = [ttk.Frame(tabs, padding=10) for _ in range(3)]
    for page, name in zip(pages, ('Play against an AI', 'Train', 'Analyze my replays')):
      tabs.add(page, text=t(name))
    self.build_ai(pages[0])
    self.build_training(pages[1])
    self.build_coach(pages[2])

  def colors(self):
    """Our own colors: Windows' native ones turn unreadable with custom or high contrast themes."""
    snow, ink, white, red, green = '#f7f3ec', '#22262a', '#ffffff', '#a3202c', '#1f6b45'
    self.root.configure(bg=snow)
    self.root.option_add('*TCombobox*Listbox.background', white)
    self.root.option_add('*TCombobox*Listbox.foreground', ink)
    self.root.option_add('*TCombobox*Listbox.selectBackground', green)
    self.root.option_add('*TCombobox*Listbox.selectForeground', white)
    style = ttk.Style()
    style.theme_use('clam')
    style.configure('.', background=snow, foreground=ink, fieldbackground=white, font=('Segoe UI', 10))
    style.configure('TLabelframe.Label', foreground=red, font=('Segoe UI', 10, 'bold'))
    style.configure('TButton', background=green, foreground=white, padding=(12, 4))
    style.map('TButton', background=[('disabled', '#d8d4cc'), ('active', '#2a8658')], foreground=[('disabled', '#6b6b6b')])
    style.configure('TNotebook.Tab', background='#e6dfd3', padding=(14, 6))
    style.map('TNotebook.Tab', background=[('selected', red)], foreground=[('selected', white)])
    for box in ('TEntry', 'TCombobox'):
      style.map(box, fieldbackground=[('readonly', white)], foreground=[('readonly', ink)],
                selectbackground=[('readonly', white)], selectforeground=[('readonly', ink)])
    style.configure('Treeview', background=white, rowheight=24)
    style.configure('Treeview.Heading', background='#e6dfd3', font=('Segoe UI', 10, 'bold'))
    style.map('Treeview', background=[('selected', green)], foreground=[('selected', white)])

  def build_ai(self, page):
    names = sorted(ai.CHARACTERS.values())
    trained = sorted(set(ai.CHARACTERS.values()) - set(ai.WITHOUT_AI))
    top = ttk.Frame(page)
    top.pack(fill='x')
    self.mine, self.theirs = tk.StringVar(value=self.saved.get('mine', 'Fox')), tk.StringVar(value=self.saved.get('theirs', 'Fox'))
    for label, value, choices in (('You play', self.mine, names), ('The AI plays', self.theirs, trained)):
      ttk.Label(top, text=t(label)).pack(side='left')
      box = ttk.Combobox(top, textvariable=value, values=choices, state='readonly', width=16)
      box.pack(side='left', padx=(6, 18))
      box.bind('<<ComboboxSelected>>', lambda _: self.list_ais())
    self.stop_button = ttk.Button(top, text=t('Stop'), command=self.stop, state='disabled')
    self.stop_button.pack(side='right')
    self.play_button = ttk.Button(top, text=t('Play'), command=self.play)
    self.play_button.pack(side='right', padx=6)
    ttk.Label(page, text=t('Easiest first. In the game, choose the stage and press A on "Play against the AI". You are port 1.')).pack(anchor='w', pady=(8, 2))
    ttk.Label(page, text=t('AIs by vladfi1 (phillip). Never use bots in Slippi Ranked or Unranked.')).pack(anchor='w', pady=(0, 6))
    box = ttk.Frame(page)
    box.pack(fill='both', expand=True)
    self.table = ttk.Treeview(box, columns=('level', 'knows', 'download'), selectmode='browse')
    for column, title, width in (('#0', 'AI', 260), ('level', 'Level', 70), ('knows', 'Knows your character', 160), ('download', 'Download', 90)):
      self.table.heading(column, text=t(title))
      self.table.column(column, width=width, anchor='w' if column == '#0' else 'center')
    bar = ttk.Scrollbar(box, command=self.table.yview)
    self.table.configure(yscrollcommand=bar.set)
    bar.pack(side='right', fill='y')
    self.table.pack(fill='both', expand=True)
    self.table.bind('<Double-1>', lambda e: self.table.identify_row(e.y) and self.play())

  def build_training(self, page):
    ttk.Label(page, justify='left', wraplength=760, text=t(
        'Opens Melee with the ChristmasRest menu: practice L-cancels and see after each landing if you were early, late or right.\n\n'
        'The first time, it builds the ChristmasRest ISO from yours. Your ISO is not changed. It needs about 1.4 GB.')).pack(anchor='w')
    self.train_button = ttk.Button(page, text=t('Train'), command=self.train)
    self.train_button.pack(anchor='w', pady=12)

  def build_coach(self, page):
    top = ttk.Frame(page)
    top.pack(fill='x', pady=(0, 8))
    # Offline replays have no connect codes, but against the AI you are always port 1
    ttk.Button(top, text=t('My Slippi games'), command=lambda: self.analyze(coach.documents() / 'Slippi')).pack(side='left')
    ttk.Button(top, text=t('My games against the AI'), command=lambda: self.analyze(documents(), port=1)).pack(side='left', padx=6)
    ttk.Button(top, text=t('Other folder...'), command=self.analyze_other).pack(side='left')
    self.text = tk.Text(page, wrap='word', state='disabled', font=('Consolas', 10), height=10, bg='#ffffff', fg='#22262a')
    bar = ttk.Scrollbar(page, command=self.text.yview)
    self.text.configure(yscrollcommand=bar.set)
    bar.pack(side='right', fill='y')
    self.text.pack(fill='both', expand=True)

  # Slow work runs in a thread, which talks to the window only through self.events

  def work(self, message, job, done):
    if self.busy:
      return
    self.busy = True
    self.status.set(t(message))
    self.buttons()

    def target():
      try:
        result = job()
      except BaseException as e:  # shown to the player
        self.events.put(lambda e=e: self.finish(e, None, None))
      else:
        self.events.put(lambda: self.finish(None, done, result))
    threading.Thread(target=target, daemon=True).start()

  def finish(self, error, done, result):
    self.busy = False
    self.status.set(t('Ready.'))
    if error is not None:
      self.status.set(t(str(error)) if isinstance(error, Problem) else t('Something failed: {}', error))
    else:
      done(result)
    self.buttons()

  def say(self, text):
    self.events.put(lambda: self.status.set(text))

  def buttons(self):
    idle = 'disabled' if self.busy or self.session else 'normal'
    self.play_button.configure(state=idle)
    self.train_button.configure(state=idle)
    self.stop_button.configure(state='normal' if self.session else 'disabled')

  def poll(self):
    while True:
      try:
        event = self.events.get_nowait()
      except queue.Empty:
        break
      event()
    if self.session:
      alive = self.session.is_alive()
      for _, message in self.session.poll_logs():
        self.log.append(message)
        if 'running too slow' in message:
          self.status.set(t('The AI is too slow on this PC: it will play badly.'))
      if not alive:
        self.ended()
    self.root.after(100, self.poll)

  def save(self):
    DATA.mkdir(parents=True, exist_ok=True)
    self.saved.update(dolphin=self.dolphin.get(), iso=self.iso.get(), mine=self.mine.get(), theirs=self.theirs.get())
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
    """Runs in the worker thread. The ISO's hash is remembered while the file stays the same."""
    if not dolphin:
      raise Problem('Choose the Slippi Dolphin folder.')
    if slippi.check_dolphin(dolphin):
      raise Problem('That folder has no Slippi Dolphin.')
    if not iso or not os.path.isfile(iso):
      raise Problem('Choose your Melee ISO.')
    stat = os.stat(iso)
    seen = [iso, stat.st_size, stat.st_mtime]
    if self.saved.get('good_iso') != seen:
      self.say(t('Checking your ISO...'))
      if slippi.iso_md5(iso) != slippi.MELEE_102_MD5:
        raise Problem('That is not an unmodified Melee NTSC 1.02 ISO.')
      self.saved['good_iso'] = seen
    if ai.dolphin_running():
      raise Problem('Close Dolphin first.')

  def prepare_iso(self, dolphin, iso, mine, theirs, against_ai):
    self.say(t('Preparing the ChristmasRest ISO...'))
    melee_iso.build(iso, dolphin, ISO)
    order = list(ai.CHARACTERS)
    melee_iso.configure(ISO, order.index(mine), order.index(theirs), against_ai, coach.spanish)

  def key(self, name):
    return next(k for k, v in ai.CHARACTERS.items() if v == name)

  def list_ais(self):
    mine, theirs = self.key(self.mine.get()), self.key(self.theirs.get())

    def done(found):
      self.models = {m.sha256: m for m, _, _ in found}
      self.table.delete(*self.table.get_children())
      for m, rating, knows in found:
        self.table.insert('', 'end', iid=m.sha256, text=m.name, values=(
            '?' if rating is None else rating, t('yes') if knows else '-',
            t('ready') if models.downloaded_path(m) else f'{m.size / 1e6:.0f} MB'))
      self.status.set(t('{} AIs', len(found)))
      if (self.mine.get(), self.theirs.get()) != (ai.CHARACTERS[mine], ai.CHARACTERS[theirs]):
        self.root.after_idle(self.list_ais)  # changed while loading
    self.work('Loading the list of AIs...', lambda: ai.opponents(mine, theirs), done)

  def play(self):
    if self.busy or self.session:
      return
    chosen = self.table.selection()
    if not chosen:
      self.status.set(t('Choose an AI from the list.'))
      return
    model, mine, theirs = self.models[chosen[0]], self.key(self.mine.get()), self.key(self.theirs.get())
    dolphin, iso = self.dolphin.get(), self.iso.get()

    def job():
      self.check_files(dolphin, iso)
      documents().mkdir(parents=True, exist_ok=True)
      path = models.download(model, lambda got, size: self.say(t('Downloading {}: {:.0f}%', model.name, 100 * got / size)))
      self.prepare_iso(dolphin, iso, mine, theirs, True)
      return path

    def done(path):
      self.save()
      self.table.set(model.sha256, 'download', t('ready'))
      self.log = []
      self.session = ai.start(dolphin, str(ISO), path, model.delay, theirs, documents())
      self.status.set(t('Playing. Close Dolphin or press Stop to finish.'))
    self.work('Checking your ISO...', job, done)

  def stop(self):
    if self.session:
      self.stop_button.configure(state='disabled')
      self.session.kill()

  def ended(self):
    code, self.session = self.session.exitcode, None
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / 'last-game.log').write_text('\n'.join(self.log), encoding='utf-8')
    log = '\n'.join(self.log)
    # Closing Dolphin or pressing Stop ends the session with an error, which is normal once it connected
    if code and 'Connected to console' not in log:
      self.status.set(t('Something failed: {}', DATA / 'last-game.log'))
    else:
      self.status.set(t('Game finished.'))
    self.buttons()

  def train(self):
    dolphin, iso, mine, theirs = self.dolphin.get(), self.iso.get(), self.key(self.mine.get()), self.key(self.theirs.get())

    def job():
      self.check_files(dolphin, iso)
      self.prepare_iso(dolphin, iso, mine, theirs, False)
      melee_iso.play(dolphin, ISO)

    def done(_):
      self.save()
      self.status.set(t('ChristmasRest is open in Dolphin.'))
    self.work('Checking your ISO...', job, done)

  def analyze_other(self):
    folder = filedialog.askdirectory()
    if folder:
      self.analyze(pathlib.Path(folder))

  def analyze(self, folder, port=None):
    def job():
      out = io.StringIO()
      with contextlib.redirect_stdout(out):
        try:
          coach.run(argparse.Namespace(paths=[folder], player=None, port=port, last=200, characters=1,
                                       lang='es' if coach.spanish else 'en'))
        except SystemExit as e:
          print(e)
      return out.getvalue().strip()

    def done(report):
      self.text.configure(state='normal')
      self.text.delete('1.0', 'end')
      self.text.insert('1.0', report)
      self.text.configure(state='disabled')
    self.work('Reading replays...', job, done)

  def close(self):
    if self.session:
      self.session.kill()
    self.root.destroy()


def main():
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
  multiprocessing.freeze_support()
  main()
