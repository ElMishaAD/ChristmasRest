"""Compiles christmasrest.c into christmasrest.bin, the part of ChristmasRest that runs inside Melee: pip install ziglang==0.17.1"""
import pathlib, subprocess, sys
HERE = pathlib.Path(__file__).parent
OUT = HERE.parent / 'build/iso'
sys.path.insert(0, str(HERE.parent))
from melee_iso import BASE

zig = [sys.executable, '-m', 'ziglang']
OUT.mkdir(parents=True, exist_ok=True)
(OUT / 'link.ld').write_text((HERE / 'symbols.ld').read_text() + f'''
ENTRY(christmasrest_boot)
SECTIONS {{ . = 0x{BASE:x}; .all : {{ KEEP(*(.entry)) *(.text*) *(.rodata*) *(.data*) *(.sdata*) *(.sbss*) *(.bss*) *(COMMON) . = ALIGN(32); }}
  /DISCARD/ : {{ *(.comment) *(.note*) *(.eh_frame*) }} }}
''')
subprocess.run([*zig, 'cc', '-target', 'powerpc-freestanding-eabihf', '-mcpu=750', '-O2', '-Wall', '-ffreestanding', '-fno-pic',
                '-fno-sanitize=all', '-fno-stack-protector', '-fno-unwind-tables', '-fno-asynchronous-unwind-tables',
                '-c', str(HERE / 'christmasrest.c'), '-o', str(OUT / 'cr.o')], check=True)
subprocess.run([*zig, 'ld.lld', '-T', str(OUT / 'link.ld'), str(OUT / 'cr.o'), '-o', str(OUT / 'cr.elf'), '-Map', str(OUT / 'cr.map')], check=True)
subprocess.run([*zig, 'objcopy', '-O', 'binary', str(OUT / 'cr.elf'), str(HERE / 'christmasrest.bin')], check=True)
print((HERE / 'christmasrest.bin').stat().st_size, 'bytes')
