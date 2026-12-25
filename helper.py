"""Optional helper: when the ChristmasRest ISO is opened from Slippi's game list, opens it again with the program connected.

It waits in the background from when Windows starts, only if the player turned it on. It never looks inside Dolphin: it asks
Windows which program has our ISO open, so other games, online ones included, are left alone.
Only the standard library here, to keep it small.
"""
import contextlib
import ctypes
import json
import os
import pathlib
import subprocess
import sys
import time
import winreg
from ctypes import wintypes

DATA = pathlib.Path(os.environ.get('LOCALAPPDATA') or pathlib.Path.home()) / 'ChristmasRest'
SETTINGS = DATA / 'settings.json'
RUN = r'Software\Microsoft\Windows\CurrentVersion\Run'  # what Windows starts with this user
NAME = 'ChristmasRest'
PROGRAM_OPEN, HELPER_OPEN = 'ChristmasRestProgram', 'ChristmasRestHelper'

kernel = ctypes.WinDLL('kernel32', use_last_error=True)
kernel.CreateMutexW.restype = kernel.OpenProcess.restype = kernel.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
kernel.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
kernel.OpenMutexW.restype = wintypes.HANDLE
kernel.OpenMutexW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
kernel.CloseHandle.argtypes = [wintypes.HANDLE]
kernel.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]


class _Process(ctypes.Structure):  # PROCESSENTRY32W
  _fields_ = [('size', wintypes.DWORD), ('usage', wintypes.DWORD), ('pid', wintypes.DWORD), ('heap', ctypes.c_void_p),
              ('module', wintypes.DWORD), ('threads', wintypes.DWORD), ('parent', wintypes.DWORD), ('priority', wintypes.LONG),
              ('flags', wintypes.DWORD), ('name', wintypes.WCHAR * 260)]


class _User(ctypes.Structure):  # RM_PROCESS_INFO
  _fields_ = [('pid', wintypes.DWORD), ('started', wintypes.FILETIME), ('app', wintypes.WCHAR * 256), ('service', wintypes.WCHAR * 64),
              ('kind', wintypes.DWORD), ('status', wintypes.DWORD), ('session', wintypes.DWORD), ('restartable', wintypes.BOOL)]


kernel.Process32FirstW.argtypes = kernel.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_Process)]


def dolphins():
  """Process ids of every open Dolphin."""
  snapshot, entry, found = kernel.CreateToolhelp32Snapshot(2, 0), _Process(size=ctypes.sizeof(_Process)), set()
  more = kernel.Process32FirstW(snapshot, ctypes.byref(entry))
  while more:
    if 'dolphin' in entry.name.lower():
      found.add(entry.pid)
    more = kernel.Process32NextW(snapshot, ctypes.byref(entry))
  kernel.CloseHandle(snapshot)
  return found


def users(file):
  """Process ids of the programs that have `file` open, from Windows' Restart Manager."""
  manager, session, key = ctypes.WinDLL('rstrtmgr'), wintypes.DWORD(), ctypes.create_unicode_buffer(33)
  if manager.RmStartSession(ctypes.byref(session), 0, key):
    return set()
  try:
    files = (wintypes.LPCWSTR * 1)(str(file))
    needed, count, reason, found = wintypes.UINT(), wintypes.UINT(16), wintypes.DWORD(), (_User * 16)()
    if (manager.RmRegisterResources(session, 1, files, 0, None, 0, None)
        or manager.RmGetList(session, ctypes.byref(needed), ctypes.byref(count), found, ctypes.byref(reason))):
      return set()
    return {found[i].pid for i in range(count.value)}
  finally:
    manager.RmEndSession(session)


def claim(name):
  """Marks this program as open until it ends. False if it already was."""
  handle = kernel.CreateMutexW(None, False, name)
  if ctypes.get_last_error() != 183:  # ERROR_ALREADY_EXISTS
    return True
  kernel.CloseHandle(handle)
  return False


def is_open(name):
  handle = kernel.OpenMutexW(0x100000, False, name)
  if handle:
    kernel.CloseHandle(handle)
  return bool(handle)


def command(*args):
  source = [] if getattr(sys, 'frozen', False) else [str(pathlib.Path(__file__).with_name('christmasrest.py'))]
  return [sys.executable, *source, *args]


def registered():
  with contextlib.suppress(OSError), winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN) as key:
    return winreg.QueryValueEx(key, NAME)[0]


def turn(on):
  """Off: the helper that is running sees it and ends."""
  if on:
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN) as key:
      winreg.SetValueEx(key, NAME, 0, winreg.REG_SZ, subprocess.list2cmdline(command('--watch')))
    subprocess.Popen(command('--watch'), close_fds=True)
  elif registered():
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN, 0, winreg.KEY_SET_VALUE) as key:
      winreg.DeleteValue(key, NAME)


def close(pid):
  """Ends a Dolphin and waits for it. Exit code 0, or the Slippi Launcher says it crashed."""
  handle = kernel.OpenProcess(0x100001, False, pid)
  if not handle:
    return False
  done = kernel.TerminateProcess(handle, 0) and kernel.WaitForSingleObject(handle, 5000) == 0
  kernel.CloseHandle(handle)
  return done


def our_iso():
  with contextlib.suppress(OSError, ValueError):
    return json.loads(SETTINGS.read_text(encoding='utf-8')).get('ours')


def watch(wait=1):
  mine = subprocess.list2cmdline(command('--watch'))
  for _ in range(5):  # after an update, the previous one needs a moment to end
    if claim(HELPER_OPEN):
      break
    time.sleep(wait)
  else:
    return
  iso = our_iso()
  left_alone = users(iso) if iso else set()  # games that were already open when this started
  seen = None  # the game found last time
  while registered() == mine:
    playing, open_now = set(), dolphins()
    if is_open(PROGRAM_OPEN):
      left_alone |= open_now  # the program's own; when it closes, do not open it again
    elif open_now - left_alone:
      iso = our_iso()
      playing = open_now & users(iso) if iso else set()
    # Seen twice, because the game list also opens the ISO for a moment. With another Dolphin open the program could not start.
    if playing and playing == seen and playing == open_now and not playing & left_alone:
      if close(*playing):
        subprocess.Popen(command(), close_fds=True)
        time.sleep(10 * wait)  # until the program says it is open
      playing = set()
    seen = playing
    time.sleep(wait)
