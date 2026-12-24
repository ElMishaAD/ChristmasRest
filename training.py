"""Builds the Training Mode - Community Edition ISO from the player's own Melee ISO.

Nothing of it is included here: its official release is downloaded, checked and run on the player's PC.
"""
import os
import pathlib
import subprocess
import zipfile

from slippi_ai import models

URL = 'https://github.com/AlexanderHarrison/TrainingMode-CommunityEdition/releases/download/CE-v1.4/TM-CE.zip'
SHA256 = 'd56c97f9b176fb8de3adf3e36f00ecb22f8bb76750c0fc4a75a964970e307e6e'
SIZE = 508972


def iso_path(folder):
  return pathlib.Path(folder) / 'TM-CE v1.4.iso'


def build(melee_iso, folder):
  target = iso_path(folder)
  if target.exists():
    return target
  tools = pathlib.Path(folder) / 'TM-CE'
  part = models.download_file(URL, tools / 'TM-CE.zip', SHA256, SIZE)
  with zipfile.ZipFile(part) as z:
    for name in ('xdelta3.exe', 'patch.xdelta'):
      (tools / name).write_bytes(z.read(f'TM-CE/{name}'))
  part.unlink()
  unfinished = target.with_suffix('.part')
  try:
    result = subprocess.run([str(tools / 'xdelta3.exe'), '-f', '-d', '-s', melee_iso, str(tools / 'patch.xdelta'),
                             str(unfinished)], capture_output=True, text=True, errors='replace',
                            creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:
      raise RuntimeError(result.stderr.strip() or 'xdelta3 failed')
    os.replace(unfinished, target)
  finally:
    unfinished.unlink(missing_ok=True)
  return target


def play(dolphin_path, iso):
  exe = next(p for p in pathlib.Path(dolphin_path).glob('*.exe') if 'dolphin' in p.name.lower())
  return subprocess.Popen([str(exe), '-e', str(iso)], cwd=dolphin_path)
