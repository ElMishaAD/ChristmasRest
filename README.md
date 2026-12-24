# Melee Replay Coach

Reads your Slippi replays and tells you **why you lose and what to practice first**. For Super Smash Bros. Melee.

*[En español más abajo](#en-español)*

```
PRACTICE THIS FIRST
  1. L-cancel: you land 4%, your rivals 90%. Press L, R or Z in the last 7 frames before you touch the ground.
     Most of your misses: only pressed as the aerial started.
  2. Recovery: 3 of your 20 stocks were lost falling helpless after an airdodge.
  3. Punishes: you deal 11% per opening, your rivals 30%. You get in; work on what comes after the first hit.
```

## Use it

Download the zip from Releases, extract it and double-click `MeleeReplayCoach.exe`. It reads your 200 newest replays from `Documents/Slippi` and works
out who you are from the connect code that shows up the most. You can also drag a replay or a folder onto it.

- No Melee ISO needed. Everything runs on your PC: it never connects to the internet or changes your replays.
- In English or Spanish, depending on your Windows language.
- Windows may warn you because the program is not signed. If you prefer, run it from the source code below.

From a terminal:

```
MeleeReplayCoach.exe [replays or folders] [--player ABCD#123] [--port 1] [--last 200] [--characters 2] [--lang en]
```

## What it looks at

- **L-cancels**, and whether you press too early, too late, never, or only when the aerial comes out
- **Punishes**: openings, damage per opening, openings per kill, and what you were doing when you got hit
- **Deaths**: last hit, direction, and stocks lost falling helpless after an airdodge
- **Techs, getups and ledge options**

## Limits

- Advice compares you with the rivals in the same replays, using simple thresholds. It is a hint, not a verdict, and it
  has not been reviewed by strong players yet. Corrections are welcome.
- 1v1 only, and games under 30 seconds are skipped. Nana is ignored. A Zelda/Sheik player counts as whoever started.
- An opening ends after 45 frames back in control, the same rule Slippi uses, but numbers may differ a bit from Slippi's.
- Tested on Windows 10 with replays from Slippi 3.19 and 3.20.

## Run or build from source

Python 3.13:

```
pip install -r requirements.txt
python coach.py
python test_coach.py
pyinstaller --onefile --console --name MeleeReplayCoach coach.py
```

## En español

Lee tus replays de Slippi y te dice **por qué pierdes y qué practicar primero**.

Descarga el zip de Releases, descomprímelo y haz doble clic en `MeleeReplayCoach.exe`. Lee tus 200 replays más recientes de `Documentos/Slippi` y sabe quién
eres por el código de Slippi que más se repite. También puedes arrastrarle un replay o una carpeta.

- No necesita la ISO de Melee. Todo ocurre en tu PC: no se conecta a internet ni modifica tus replays.
- Sale en español si tu Windows está en español; si no, usa `--lang es`.
- Windows puede avisarte porque el programa no está firmado.
- Los consejos te comparan con los rivales de esos replays. Son una pista, no un veredicto, y todavía no los ha revisado
  ningún jugador fuerte. Se agradecen correcciones.

## Credits

Replays are read with [peppi-py](https://github.com/hohav/peppi-py). Not affiliated with Nintendo or Project Slippi.
MIT license; the libraries inside the .exe keep their own, see `THIRD_PARTY_LICENSES.txt`.
