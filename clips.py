"""Records the mistakes of a replay with Slippi's playback Dolphin and explains each one next to the game."""
import contextlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import threading
import time
import winreg

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import coach
import mistakes
from mistakes import name, t

WIDTH, HEIGHT, GAME = 1280, 720, 834  # the panel goes to the right of the game
PAUSE = 4 * 60  # frames the game stops at the mistake
LONGEST = 12 * 60
BACK, INK, DIM, LINE, BAD, GOOD, GOLD, BLUE = '#101820', '#f0f4f8', '#96a5b2', '#3c4b5a', '#ff5c5c', '#6edc8c', '#ffd666', '#3c6e96'
SETTINGS = {
    'Dolphin.ini': dict(DumpFrames=True, DumpFramesSilent=True, DumpAudio=True, DumpAudioSilent=True, Volume=0, SlippiJukeboxEnabled=False,
                        SlippiSaveReplays=False, SlippiEnableSpectator=False, SlotA=255, RenderToMain=False, Fullscreen=False,
                        RenderWindowWidth=640, RenderWindowHeight=480, EmulationSpeed='0.00000000'),  # as fast as it can
    'GFX.ini': dict(VSync=False, EFBScale=4, BitrateKbps=25000, InternalResolutionFrameDumps=True, DumpFramesAsImages=False, UseFFV1=False)}
HIDDEN = dict(creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))


class Missing(Exception):
  """Something the player has to install or choose; the message says what, in the 45 letters of the game's screen."""


def find_ffmpeg():
  found = shutil.which('ffmpeg')
  if not found:  # if you have just installed it, Windows knows where it is but this program's PATH is older
    with contextlib.suppress(OSError), winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Environment') as key:
      found = shutil.which('ffmpeg', path=os.path.expandvars(winreg.QueryValueEx(key, 'Path')[0]))
  if not found:
    raise Missing(t('Needs ffmpeg. Terminal: winget install ffmpeg', 'Falta ffmpeg. Terminal: winget install ffmpeg'))
  return found


def private_dolphin(data):
  """A copy of the playback Dolphin of the Slippi Launcher with our settings: the player's own is never changed."""
  original, copy = pathlib.Path(os.environ['APPDATA']) / 'Slippi Launcher/playback', pathlib.Path(data) / 'playback'
  exe = original / 'Slippi Dolphin.exe'
  if not exe.exists():
    raise Missing(t('First open a replay in the Slippi Launcher', 'Abre antes un replay en el Slippi Launcher'))
  if not (copy / exe.name).exists() or (copy / exe.name).stat().st_mtime != exe.stat().st_mtime:
    unfinished = copy.with_name('playback.part')  # the game may be closed in the middle
    for old in (copy, unfinished):
      shutil.rmtree(old, ignore_errors=True)
    shutil.copytree(original, unfinished, ignore=shutil.ignore_patterns('Dump', 'Cache', 'Logs', 'ScreenShots', 'StateSaves'))
    unfinished.rename(copy)
  for file, values in SETTINGS.items():
    path = copy / 'User/Config' / file
    text = path.read_text(encoding='utf-8-sig', errors='replace')
    for key, value in values.items():
      text = re.sub(rf'(?m)^{key} = .*$', f'{key} = {value}', text)
    path.write_text(text, encoding='utf-8')
  return copy


def record(dolphin, iso, replay, start, end, stop):
  """Frames start to end of the replay. Returns the video and the sound."""
  dump, order = dolphin / 'User/Dump', dolphin / 'order.json'
  shutil.rmtree(dump, ignore_errors=True)
  for folder in ('Frames', 'Audio'):
    (dump / folder).mkdir(parents=True)
  order.write_text(json.dumps(dict(mode='normal', replay=str(replay), startFrame=start, endFrame=end, isRealTimeMode=False,
                                   outputOverlayFiles=False, commandId=str(time.time()))), encoding='utf-8')
  window = subprocess.STARTUPINFO()
  window.dwFlags, window.wShowWindow = subprocess.STARTF_USESHOWWINDOW, 7  # minimized, without taking the focus
  process = subprocess.Popen([str(dolphin / 'Slippi Dolphin.exe'), '-i', str(order), '-b', '--cout', '-e', str(iso)], startupinfo=window,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors='replace')
  seen = [start]

  def listen():
    for line in process.stdout:
      if line.startswith('[CURRENT_FRAME]'):
        seen.append(int(line.split()[1]))
  threading.Thread(target=listen, daemon=True).start()
  try:
    limit = time.monotonic() + 90
    while seen[-1] < end and process.poll() is None and time.monotonic() < limit:
      stop()
      time.sleep(.05)
    time.sleep(.3)
  finally:
    subprocess.run(['taskkill', '/PID', str(process.pid)], capture_output=True, **HIDDEN)  # asks it to close: it still has to finish the file
    try:
      process.wait(10)
    except subprocess.TimeoutExpired:
      process.kill()
  video = list((dump / 'Frames').glob('*.avi'))
  if seen[-1] < end or not video:
    raise RuntimeError(t('Dolphin could not play this replay', 'Dolphin no pudo reproducir este replay'))
  return video[0], dump / 'Audio/dspdump.wav'


def font(size, bold=True):
  return ImageFont.truetype(f"C:/Windows/Fonts/{'segoeuib' if bold else 'segoeui'}.ttf", size)


def panel(m, chance, number, total):
  """What goes next to the game, and the box of the chart."""
  image = Image.new('RGB', (WIDTH - GAME, HEIGHT), BACK)
  draw, left, right, y = ImageDraw.Draw(image), 24, WIDTH - GAME - 24, 22

  def write(text, size, color, bold=False, gap=8):
    nonlocal y
    line, f = '', font(size, bold)
    for word in text.split() + [None]:
      if word is None or draw.textlength(f'{line} {word}', font=f) > right - left:
        draw.text((left, y), line, font=f, fill=color)
        y += int(size * 1.28)
        line = word
      else:
        line = f'{line} {word}'.strip()
    y += gap
  minutes, seconds = divmod(m['s'] // 60, 60)
  write(t(f'Mistake {number} of {total} · {minutes}:{seconds:02d} into the game', f'Fallo {number} de {total} · {minutes}:{seconds:02d} de partida'), 17, DIM, gap=6)
  write(m['title'], 30, BAD, True, 6)
  write(m['what'], 20, INK, gap=10)
  write(t('What to do', 'Qué hacer'), 19, GOLD, True, 0)
  write(m['todo'], 20, INK, gap=12)
  if m['masters']:
    write(t('What master players do from there', 'Qué hacen desde ahí los máster'), 17, GOLD, True, 2)
  for what, share in m['masters']:
    draw.rectangle((left, y + 4, left + int(150 * share), y + 18), fill=BLUE)
    draw.rectangle((left, y + 4, left + 150, y + 18), outline=LINE)
    draw.text((left + 160, y - 1), f'{name(what)}  {100 * share:.0f}%', font=font(17, False), fill=INK)
    y += 26
  box = (left, max(y + 34, 540), right, HEIGHT - 40)
  draw.text((left, box[1] - 27), t('Your chances of winning this stock', 'Tus opciones de ganar esta vida'), font=font(17), fill=GOLD)
  draw.rectangle(box, outline=LINE)
  middle = (box[1] + box[3]) // 2
  draw.line((left, middle, right, middle), fill=LINE)
  dead = m['end'] - m['a'] if m['killed'] else len(chance)  # from there on it is another stock
  draw.line([(left + (right - left) * i / max(1, len(chance) - 1), box[3] - (box[3] - box[1]) * float(v)) for i, v in enumerate(chance[:max(dead, 2)])], fill=GOOD, width=3)
  draw.text((left, HEIGHT - 34), f"{100 * m['before']:.0f}%  →  {100 * m['after']:.0f}%" + (t('   (you lose the stock)', '   (pierdes la vida)') if m['killed'] else ''), font=font(19), fill=INK)
  return np.array(image), box


def overview(replay, found):
  """The first thing in the video: the whole game in one chart, with every mistake on it."""
  image = Image.new('RGB', (WIDTH, HEIGHT), BACK)
  draw, (left, top, right, bottom) = ImageDraw.Draw(image), (60, 130, WIDTH - 60, 420)
  draw.text((left, 28), t('Your game', 'Tu partida'), font=font(38), fill=INK)
  draw.text((left, 84), t('Your chances of winning the game', 'Tus opciones de ganar la partida'), font=font(20), fill=GOLD)
  n = len(replay.win)
  across, up = (lambda i: left + (right - left) * i / max(1, n - 1)), (lambda v: bottom - (bottom - top) * float(v))
  for v in (0, .5, 1):
    draw.line((left, up(v), right, up(v)), fill=LINE)
    draw.text((left - 8, up(v)), f'{100 * v:.0f}%', font=font(15, False), fill=DIM, anchor='rm')
  for side, color in ((replay.me, BAD), (replay.rival, GOOD)):
    for i in np.flatnonzero(np.diff(side.stocks) < 0):
      draw.line((across(i), top, across(i), bottom), fill=color)
  smooth = [float(np.median(replay.win[max(0, i - 30):i + 31])) for i in range(0, n, 6)]
  draw.line([(across(6 * i), up(v)) for i, v in enumerate(smooth)], fill=INK, width=3)
  draw.text((right, 90), t('red: you lose a stock   green: they do', 'rojo: pierdes una vida   verde: la pierde el rival'), font=font(16, False), fill=DIM, anchor='ra')
  for number, m in enumerate(found, 1):
    x, y = across(m['s']), up(smooth[min(m['s'] // 6, len(smooth) - 1)])
    draw.ellipse((x - 13, y - 13, x + 13, y + 13), fill=GOLD)
    draw.text((x, y), str(number), font=font(17), fill=BACK, anchor='mm')
    minutes, seconds = divmod(m['s'] // 60, 60)
    column, row = divmod(number - 1, 3)
    draw.text((left + 580 * column, 446 + 40 * row), f"{number}.  {minutes}:{seconds:02d}  {m['title']}", font=font(21), fill=INK)
  beaten, _ = mistakes.level([mistakes.style(replay.x, replay.stage)])
  draw.text((left, 596), t('How close your choices are to a master, in this game', 'Cuánto se parecen tus decisiones a las de un máster, en esta partida'), font=font(20), fill=GOLD)
  draw.text((left, 632), t(f'More than in {beaten[0]}% of platinum games, {beaten[1]}% of diamond and {beaten[2]}% of master',
                           f'Más que en el {beaten[0]}% de las partidas de platino, el {beaten[1]}% de diamante y el {beaten[2]}% de máster'), font=font(21), fill=INK)
  return image


def paused(frame, title):
  image = Image.fromarray(np.concatenate([(frame[:, :GAME] * .62).astype(np.uint8), frame[:, GAME:]], 1))
  draw, size = ImageDraw.Draw(image), 40
  while draw.textlength(title, font=font(size)) > GAME - 60:
    size -= 2
  draw.rounded_rectangle((GAME / 2 - draw.textlength(title, font=font(size)) / 2 - 18, 96, GAME / 2 + draw.textlength(title, font=font(size)) / 2 + 18, 164), 8, fill=BACK)
  draw.text((GAME / 2, 130), title, font=font(size), fill=BAD, anchor='mm')
  return np.array(image)


CODEC = ['-c:v', 'libx264', '-preset', 'veryfast', '-crf', '21', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-shortest', '-movflags', '+faststart']  # the same in every part, to join them


def slide(ffmpeg, image, seconds, out):
  picture = out.with_suffix('.png')
  image.save(picture)
  subprocess.run([ffmpeg, '-v', 'error', '-y', '-loop', '1', '-framerate', '60', '-t', str(seconds), '-i', str(picture), '-f', 'lavfi', '-t', str(seconds),
                  '-i', 'anullsrc=r=32000:cl=stereo', *CODEC, str(out)], check=True, **HIDDEN)
  picture.unlink()


def edit(ffmpeg, video, sound, m, chance, number, total, out):
  """The recording with the panel, stopped for a moment at the mistake."""
  side, box = panel(m, chance, number, total)
  n, stop = len(chance), max(1, m['s'] - m['a'] - 3)
  a, b, c = stop / 60, PAUSE / 60, n / 60
  audio = (f'[1:a]atrim=0:{a},asetpts=N/SR/TB[x];anullsrc=r=32000:cl=stereo,atrim=0:{b}[y];[1:a]atrim={a}:{c},asetpts=N/SR/TB[z];'
           '[x][y][z]concat=n=3:v=0:a=1,apad[sound]')
  read = subprocess.Popen([ffmpeg, '-v', 'error', '-i', str(video), '-vf', f'scale={GAME}:{HEIGHT}', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                          stdout=subprocess.PIPE, **HIDDEN)
  write = subprocess.Popen([ffmpeg, '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{WIDTH}x{HEIGHT}', '-r', '60', '-i', '-', '-i', str(sound),
                            '-filter_complex', audio, '-map', '0:v', '-map', '[sound]', *CODEC, str(out)], stdin=subprocess.PIPE, **HIDDEN)
  size = GAME * HEIGHT * 3
  for i in range(n):
    raw = read.stdout.read(size)
    if len(raw) < size:
      break
    right = side.copy()
    now = box[0] + (box[2] - box[0]) * i // max(1, n - 1)
    right[box[1]:box[3], max(0, now - 1):now + 2] = 255
    frame = np.concatenate([np.frombuffer(raw, np.uint8).reshape(HEIGHT, GAME, 3), right], 1)
    if i == stop:
      still = paused(frame, m['title']).tobytes()
      for _ in range(PAUSE):
        write.stdin.write(still)
    write.stdin.write(frame.tobytes())
  read.kill()
  write.stdin.close()
  if write.wait():
    raise RuntimeError('ffmpeg')


def make(path, player, iso, data, folder, most=6, say=lambda text: None, stop=lambda: None):
  """The clips of one replay, all in one video. player: connect code, or port number. Returns (video or None, mistakes)."""
  ffmpeg, dolphin, game = find_ffmpeg(), private_dolphin(data), coach.read(path)
  mine = [k for k, p in enumerate(game.start.players) if player in (coach.code_of(p), int(p.port) + 1)]
  if len(mine) != 1:
    raise coach.Skip('you are not in it')
  replay = mistakes.Replay(game, mine[0])
  found, last = mistakes.find(replay)[:most], len(replay.x) - 8
  folder = pathlib.Path(folder)
  folder.mkdir(parents=True, exist_ok=True)
  parts = []
  for number, m in enumerate(found, 1):
    say(t(f'Recording {number} of {len(found)}...', f'Grabando {number} de {len(found)}...'))
    m['a'] = max(0, m['d'] - 110)
    b = min(last, max(m['s'] + 60, min(m['end'] + 45, m['a'] + LONGEST)))
    video, sound = record(dolphin, iso, path, m['a'] + replay.first, b + replay.first + 6, stop)
    parts.append(folder / f'{number}.mp4')  # not the replay's name: ffmpeg's list does not take every sign
    edit(ffmpeg, video, sound, m, replay.chance[m['a']:b], number, len(found), parts[-1])
  if not parts:
    return None, found
  parts.insert(0, folder / f'{pathlib.Path(path).stem}-0.mp4')
  slide(ffmpeg, overview(replay, found), 8, parts[0])
  whole, order = folder / f'{pathlib.Path(path).stem}.mp4', folder / 'order.txt'
  order.write_text(''.join(f"file '{p.name}'\n" for p in parts), encoding='utf-8')
  subprocess.run([ffmpeg, '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', str(order), '-c', 'copy', '-movflags', '+faststart', str(whole)], check=True, **HIDDEN)
  for file in (order, *parts):
    file.unlink()
  shutil.rmtree(dolphin / 'User/Dump', ignore_errors=True)
  return whole, found
