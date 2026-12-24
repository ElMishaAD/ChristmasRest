# ChristmasRest

One Windows program to get better at Super Smash Bros. Melee: **play against strong AIs, train, and find out why you lose**.

*[En español más abajo](#en-español)*

- **Play against an AI**: 261 published AIs for 19 characters, from beginner to far above most people. Pick who you play, who the AI plays,
  and how strong it is. Each one is downloaded the first time you use it (20 to 200 MB).
- **Train**: opens Melee with the ChristmasRest menu inside the game. For now it has one exercise, L-cancels: after each landing it tells you
  if you pressed early, late or right, and by how many frames.
- **Analyze my replays**: reads your Slippi replays, or your games against the AI, and tells you what to practice first.

## Use it

You need [Slippi](https://slippi.gg) and **your own** unmodified Melee NTSC 1.02 ISO. No game files are included here, and please don't ask for them.

1. Download the zip from Releases and extract all of it.
2. Open `ChristmasRest.exe`. It finds Slippi and your ISO by itself; if not, choose them at the top.
3. Pick a tab. The first time, it builds the ChristmasRest ISO from yours (about 1.4 GB, a few seconds on an SSD).
4. Against the AI you are port 1, with the controller settings you already have in Slippi. In the game, choose the stage and press A on
   "Play against the AI". L+R+A+Start leaves the match.

Windows may warn you because the program is not signed. If you prefer, run it from the source code below.

**Never use bots in Slippi Ranked or Unranked.** Games here are local only: they run in a temporary copy of Dolphin without your Slippi login.
Your ISO, your Slippi settings and your replays are never changed.

The ChristmasRest ISO makes Slippi Dolphin use its offline profile, which does not load the online codes. Do not share that ISO: it contains the
game. Everyone builds their own with this program.

## Limits

- Tested on one PC: Windows 10, i7-12700KF, Slippi Dolphin 3.7.0. The AI runs on the processor and must answer 60 times a second. The program
  tells you if your PC is too slow for it.
- Nobody has published AIs for Bowser, Kirby, Mewtwo, Zelda, Pichu, Game & Watch or Roy. You can still play as them.
- "Level" is the rating published by the AI's author. It is not a Slippi rank.
- The replay advice compares you with the rivals in the same replays, using simple thresholds. It is a hint, not a verdict, and it has not been
  reviewed by strong players yet. Corrections are welcome. 1v1 only; games under 30 seconds are skipped.
- The program goes online only to get the list of AIs and the AIs you choose.

## Run or build from source

Python 3.13 and git:

```
pip install -r requirements.txt
python christmasrest.py
python test_coach.py
python test_ai.py
python test_melee_iso.py
pyinstaller ChristmasRest.spec
```

The part that runs inside Melee is `iso/christmasrest.c`. To change it: `pip install ziglang==0.17.1`, then `python iso/compile.py`.

The replay coach also works alone: `python coach.py [replays or folders] [--player ABCD#123] [--port 1] [--last 200] [--characters 2] [--lang en]`

## En español

Un programa de Windows para mejorar en Melee: **juega contra IAs muy fuertes, entrena y descubre por qué pierdes**.

- **Jugar contra la IA**: 261 IAs publicadas para 19 personajes, de principiante a muy por encima de casi cualquiera. Cada una se descarga la primera
  vez que la usas (de 20 a 200 MB).
- **Entrenar**: abre Melee con el menú de ChristmasRest dentro del juego. De momento tiene un ejercicio, el L-cancel: en cada aterrizaje te dice
  si has pulsado pronto, tarde o bien, y por cuántos fotogramas.
- **Analizar mis replays**: lee tus replays de Slippi, o tus partidas contra la IA, y te dice qué practicar primero.

Necesitas [Slippi](https://slippi.gg) y **tu propia** ISO de Melee NTSC 1.02 sin modificar. Aquí no hay ningún archivo del juego.

1. Descarga el zip de Releases y descomprímelo entero.
2. Abre `ChristmasRest.exe`. Busca solo Slippi y tu ISO; si no los encuentra, elígelos arriba.
3. Elige una pestaña. La primera vez crea la ISO de ChristmasRest a partir de la tuya (1,4 GB, unos segundos en un SSD).
4. Contra la IA eres el puerto 1, con los controles que ya tienes en Slippi. En el juego, elige escenario y pulsa A en "Jugar contra la IA".
   L+R+A+Start sale del combate.

**Nunca uses bots en Ranked ni Unranked de Slippi.** Aquí las partidas son solo locales, en una copia temporal de Dolphin sin tu cuenta de Slippi.
No cambia tu ISO, ni tu configuración de Slippi, ni tus replays.

La ISO de ChristmasRest hace que Slippi Dolphin use su perfil sin conexión, que no carga los códigos online. No la compartas: contiene el juego.
Cada persona crea la suya con este programa.

Solo se ha probado en un PC (Windows 10, i7-12700KF). Windows puede avisarte porque el programa no está firmado. Los consejos son una pista, no un
veredicto, y todavía no los ha revisado ningún jugador fuerte.

## Credits

This program is a front door to other people's work:

- **The AIs are phillip, by [vladfi1](https://github.com/vladfi1/slippi-ai)**, who trained and published them. We did not train them. His own
  launcher has more options, such as using your graphics card: get it from [his releases](https://github.com/vladfi1/slippi-ai/releases/latest).
- The ISO reads Slippi's recording codes from your own Slippi installation; they are by [Project Slippi](https://github.com/project-slippi) and are
  not included. What we know about how Melee works inside comes from the [Melee decompilation](https://github.com/doldecomp/melee).
- In-game training was UnclePunch's idea, and [Training Mode - Community Edition](https://github.com/AlexanderHarrison/TrainingMode-CommunityEdition)
  has many more exercises. None of its code is used here.
- [libmelee](https://github.com/vladfi1/libmelee), [peppi-py](https://github.com/hohav/peppi-py) and [Project Slippi](https://github.com/project-slippi).

Not affiliated with any of them or with Nintendo. MIT license; the libraries inside the program keep their own, see `THIRD_PARTY_LICENSES.txt`.
