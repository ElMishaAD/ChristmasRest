# pyinstaller ChristmasRest.spec  ->  dist/ChristmasRest/ChristmasRest.exe
from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs

a = Analysis(
    ['christmasrest.py'],
    datas=collect_data_files('melee') + [('iso/christmasrest.bin', 'iso'), ('mistakes.npz', '.'), ('players.json', '.')],
    binaries=collect_dynamic_libs('onnxruntime'),
    excludes=['jax', 'jaxlib', 'tensorflow', 'tensorflow_probability', 'wandb', 'pandas', 'IPython', 'matplotlib',
              'PySide6'],
)
exe = EXE(PYZ(a.pure), a.scripts, [], exclude_binaries=True, name='ChristmasRest', console=False)
COLLECT(exe, a.binaries, a.datas, name='ChristmasRest')
