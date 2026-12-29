# ChristmasRest

Your own Melee, with a new menu inside the game: **play against strong AIs, train, and find out why you lose**.

**This is a beta (0.9.0)**: it has only been tested on one PC and with a virtual controller. If something fails, please open an issue.

*[En español más abajo](#en-español)*

- **AI Training**: 261 published AIs for 19 characters, from beginner to far above most people, with their level (ELO) and your wins and losses
  against each one. Each AI is downloaded the first time you choose it (20 to 200 MB).
  - The list starts with an **easy, a medium, a hard and an impossible** one, trained against your character when there is one. We chose the limits, by ELO,
    and some characters lack a level. The last one of a character without a strong AI is Faynt, which has no ELO. "See all" shows the rest.
  - **Like a player**: AIs that learned under the name of 23 known players, such as Zain, Cody, Jmook, aMSa or Trif.
  - **Faynt** plays all 26 characters, including Bowser, Kirby, Mewtwo, Zelda, Pichu, Game and Watch and Roy, which have no other AI.
    It reacts instantly, which no person can. There are five of them, from one that learned only from ranked games to one that then trained
    against itself.
  - **Reyn** is a Faynt that obeys an order: shoot lasers, grab, stay on the platforms... Fox, Falco, Marth and Mario.
- **Training**: 22 exercises for everybody and one to four of each character (its combos, Marth's tipper, Peach's float cancel...). They tell you what
  went wrong and by how many frames.
  - Technique: L-cancel, short hop, wavedash, ledgedash (GALINT), ledge stall, shield drop, powershield, multishine.
  - Defense: SDI, tech, escape grabs, out of shield.
  - Offense: combos, shield pressure, tech chase, reaction, flying target.
  - Free lab: save the position, record the rival and make it repeat what you recorded.
  - Against an AI: edgeguard, recover, first hit, landing.
- **Replay coach**: reads your Slippi replays, or your games against the AI, and tells you what to practice first.
  - **Video of my mistakes**: choose one of your last games and it records the moments that cost you the most, stops at each one and explains what
    happened, what to do, and what master players do from there. It opens with a chart of your chances of winning during the whole game. The video is
    saved in `Documents/ChristmasRest/clips` and stays on your PC.
  - **Your level**: whether what you choose to do looks more like a platinum, a diamond or a master, and where you look least like a master.
  - **Combos**: which of the hits you took were guaranteed and which ones you had time to avoid, and where to hold the stick (DI) to end up further away.
    It does not know if your rival would have followed you, and it does not measure the DI of throws.
  - **My progress**: a chart for each week of your L-cancels, techs, damage per opening, stocks lost helpless and your ELO against the AI.
  - **Practice plan**: takes what you do worst in your own games and sends you to the exercise for it, with the streak to reach.
  - **Your ELO**: worked out from your matches against the AIs, with its margin. You also see it in the list of AIs, to choose a rival of your level.
- The menu changes with the date: Christmas, New Year, Valentine's, summer and Halloween.

## Use it

You need [Slippi](https://slippi.gg) and **your own** unmodified Melee NTSC 1.02 ISO. No game files are included here, and please don't ask for them.

1. Download the zip from Releases and extract all of it.
2. Open `ChristmasRest.exe`. It finds Slippi and your ISO by itself; if not, choose them. Press "Open the game".
3. That is all: the next time it opens the game directly. Everything else is in the game's menu.

The first time it makes the ChristmasRest ISO from yours (about 1.4 GB, a few seconds on an SSD). Your controller is port 1, with the settings you
already have in Slippi. In an exercise, the D-pad goes back to the menu (down), starts again (left) and changes the option (up). Against an AI,
L+R+A+Start leaves the match.

Keep the small ChristmasRest window open while you play. The AIs are several times bigger than the whole memory of a GameCube, so they run on your
PC, not inside the game: that window is what connects both. It closes with the game.

Windows may warn you because the program is not signed. If you prefer, run it from the source code below.

**Without the program:** the ChristmasRest ISO is saved next to your Melee ISO, so it also appears in Slippi Dolphin's game list and you can open it
from there. Versus and the exercises that need no AI work like that. The AIs, the replay coach and saving your best streaks need the program:
open `ChristmasRest.exe` instead, or turn on the helper.

**The helper (optional, off by default):** the program asks once if you want it, and you can change it in its window. It starts with Windows and waits
in the background (about 21 MB of memory). When you open ChristmasRest from Slippi's list, it closes that window and opens the game again with the
program connected. It never looks inside Dolphin: it only asks Windows which program has the ChristmasRest ISO open, so other games are left alone.
Turn it off before you move or delete the ChristmasRest folder.

**To update:** extract the new version in a new folder and open it once. Your records and settings stay, the helper changes to the new one by itself, and
then you can delete the old folder.

**Never use bots in Slippi Ranked or Unranked.** Games here are local only: they run in a temporary copy of Dolphin without your Slippi login.
Your ISO, your Slippi settings and your replays are never changed. The program only adds `GALE01r3.ini` to Slippi's `User/GameSettings` folder: it is
the name you see in the list.

The ChristmasRest ISO makes Slippi Dolphin use its offline profile, which does not load the online codes. Do not share that ISO: it contains the
game. Everyone builds their own with this program.

## Limits

- Tested on one PC: Windows 10, i7-12700KF, Slippi Dolphin 3.7.0, with a virtual controller. The AI runs on the processor and must answer 60 times a
  second. The menu tells you if your PC is too slow for it.
- Faynt and Reyn (the ones that end in `d0`) answer on the next frame. The other AIs wait 18 to 24 frames, like a person. Use them for the characters that have no other
  AI, or as a challenge, but do not take what beats them as what beats people. Nobody has published their ELO, so the menu shows none.
- "Like Zain" means that the AI's author trained it with that player's games and name, and later against other AIs. We have not measured how much it
  resembles the player, and none of them has anything to do with this program. Players who asked not to be in any AI, such as Hungrybox and Mang0,
  are not here and will not be.
- ELO is the rating published by the AI's author. It is not a Slippi rank. Yours is worked out from your last 50 finished matches against AIs that
  have one, on that same scale: it says nothing about how you would do against people. With few matches the range is wide, and that is real.
- The advice of the coach compares you with the rivals in the same replays, using simple thresholds. It is a hint, not a verdict, and neither it nor
  the exercises have been reviewed by strong players yet. Corrections are welcome. 1v1 only; games under 30 seconds are skipped.
- The videos of your mistakes need [ffmpeg](https://ffmpeg.org) (`winget install ffmpeg`) and the replay player of the Slippi Launcher: open any
  replay there once. It takes about 12 seconds per mistake.
- The network behind those videos was trained by us with 30,491 ranked games. On games it had never seen, it told who would take the next stock 71% of
  the time (nobody can know for sure: percents and stocks alone give 69%), its percentages were right within 3 points, and what a master player did
  next was among its three options 91% of the time. But players of platinum and master rank get about the same number of mistakes per minute, because
  they play against people like them: use the video to see what cost you a stock, not to measure your level. The reasons come from fixed rules and can
  be wrong.
- Your level comes from the same network, which knows what each rank tends to do next. Given one game of a platinum and one of a master it had never
  seen, it told which was which 81% of the time; platinum and diamond are hard to tell apart (59%). It has no data below platinum, it does not look at
  your technique, and it learned only from people playing against their own rank.
- Your progress comes from your last 200 replays against people and your last 200 against the AI, with all your characters together. Weeks with few
  games are left out. The ELO of each week is kept only from version 0.9 on.
- The program goes online only to get the list of AIs, the AIs you choose, and to ask GitHub if there is a newer version. It never downloads that
  version by itself: it shows you a button.

## Run or build from source

Python 3.13 and git:

```
pip install -r requirements.txt
python christmasrest.py
python test_coach.py
python test_ai.py
python test_game.py
python test_helper.py
python test_melee_iso.py
python test_mistakes.py
pyinstaller ChristmasRest.spec
```

The part that runs inside Melee is `iso/christmasrest.c` and `iso/drills.c`. To change it: `pip install ziglang==0.17.1`, then `python iso/compile.py`.
`game.py` answers what the game's menu asks for.

The replay coach also works alone: `python coach.py [replays or folders] [--player ABCD#123] [--port 1] [--last 200] [--characters 2] [--lang en]`

## En español

Tu propio Melee con un menú nuevo dentro del juego: **juega contra IAs muy fuertes, entrena y descubre por qué pierdes**.

**Esto es una beta (0.9.0)**: si algo falla, abre un issue y cuéntalo.

- **AI Training**: 261 IAs publicadas para 19 personajes, de principiante a muy por encima de casi cualquiera, con su nivel (ELO) y tus victorias y
  derrotas contra cada una. Cada IA se descarga la primera vez que la eliges (de 20 a 200 MB).
  - La lista empieza por una **fácil, una media, una difícil y una imposible**, entrenadas contra tu personaje cuando las hay. Los límites los hemos
    puesto nosotros según el ELO, y a algunos personajes les falta algún nivel. Si un personaje no tiene una IA muy fuerte, la última es Faynt, que no
    tiene ELO. El resto está en "Ver las N IAs".
  - **Como un jugador**: IAs que aprendieron con el nombre de 23 jugadores conocidos, como Zain, Cody, Jmook, aMSa o Trif. No hemos medido cuánto se
    parecen a ellos, y ninguno tiene relación con este programa. Quien pidió no estar en ninguna IA, como Hungrybox o Mang0, no está ni estará.
  - **Faynt** juega con los 26 personajes, también con Bowser, Kirby, Mewtwo, Zelda, Pichu, Game and Watch y Roy, que no tienen otra IA.
    Reacciona al instante, algo que ninguna persona puede hacer; las demás esperan de 18 a 24 fotogramas. Hay cinco, desde una que solo aprendió de
    partidas de ranked hasta otra que después entrenó contra sí misma.
  - **Reyn** es un Faynt que obedece una orden: disparar láseres, agarrar, quedarse en las plataformas... Con Fox, Falco, Marth y Mario.
- **Training**: 22 ejercicios para todos y de uno a cuatro propios de cada personaje (sus combos, la punta de Marth, el float cancel de Peach...). Te dicen
  en qué has fallado y por cuántos fotogramas.
  - Técnica: L-cancel, salto corto, wavedash, ledgedash (GALINT), ledge stall, shield drop, powershield, multishine.
  - Defensa: SDI, tech, salir de agarres, salir del escudo.
  - Ataque: combos, presión al escudo, tech chase, reacción, blanco volador.
  - Laboratorio: guarda la posición, graba al rival y haz que repita lo grabado.
  - Contra una IA: edgeguard, volver al escenario, primer golpe, aterrizar.
- **Coach de replays**: lee tus replays de Slippi, o tus partidas contra la IA, y te dice qué practicar primero.
  - **Vídeo de mis fallos**: elige una de tus últimas partidas y graba los momentos que más te costaron, se para en cada uno y te explica qué pasó, qué
    hacer y qué hacen desde ahí los jugadores máster. Empieza con una gráfica de tus opciones de ganar durante toda la partida. El vídeo se guarda en `Documentos/ChristmasRest/clips` y no sale de tu PC.
    Necesita [ffmpeg](https://ffmpeg.org) (`winget install ffmpeg`) y haber abierto alguna vez un replay desde el Slippi Launcher.
  - **Tu nivel**: si lo que decides hacer se parece más a un platino, un diamante o un máster, y dónde te pareces menos a un máster.
  - **Combos**: qué golpes de los que te dieron eran asegurados y cuáles te dio tiempo a evitar, y hacia dónde mover el stick (DI) para acabar más lejos.
    No sabe si tu rival te habría seguido, y no mide la DI de los lanzamientos.
  - **Mi progreso**: una gráfica por semanas de tus L-cancels, tus techs, tu daño por entrada, las vidas que pierdes indefenso y tu ELO contra la IA.
    Sale de tus últimos 200 replays contra gente y los últimos 200 contra la IA, con todos tus personajes juntos. El ELO solo se guarda desde la 0.9.
  - **Plan de práctica**: coge lo que peor haces en tus partidas y te lleva al ejercicio que lo trabaja, con la racha que tienes que alcanzar.
  - **Tu ELO**: sale de tus partidas contra las IAs, con su margen. También lo ves en la lista de IAs, para elegir un rival de tu nivel.
- El menú cambia con la fecha: Navidad, Año Nuevo, San Valentín, verano y Halloween.

Necesitas [Slippi](https://slippi.gg) y **tu propia** ISO de Melee NTSC 1.02 sin modificar. Aquí no hay ningún archivo del juego.

1. Descarga el zip de Releases y descomprímelo entero.
2. Abre `ChristmasRest.exe`. Busca solo Slippi y tu ISO; si no los encuentra, elígelos. Pulsa "Abrir el juego".
3. Ya está: la próxima vez abre el juego directamente. Todo lo demás está en el menú del juego.

La primera vez crea la ISO de ChristmasRest a partir de la tuya (1,4 GB, unos segundos en un SSD). Tu mando es el puerto 1, con los controles que ya
tienes en Slippi. En un ejercicio, la cruceta vuelve al menú (abajo), empieza otra vez (izquierda) y cambia la opción (arriba). Contra una IA,
L+R+A+Start sale del combate.

Deja abierta la ventanita de ChristmasRest mientras juegas. Las IAs ocupan varias veces la memoria entera de una GameCube, así que funcionan en tu PC y
no dentro del juego: esa ventana es la que los conecta. Se cierra con el juego.

**Sin el programa:** la ISO de ChristmasRest se guarda junto a tu ISO de Melee, así que también sale en la lista de juegos de Slippi Dolphin y puedes
abrirla desde ahí. Así funcionan el combate normal y los ejercicios que no usan IA. Las IAs, el coach de replays y guardar tus mejores rachas necesitan
el programa: en ese caso abre `ChristmasRest.exe` o activa el ayudante.

**El ayudante (opcional, desactivado por defecto):** el programa te pregunta una vez si lo quieres, y puedes cambiarlo en su ventana. Arranca con Windows
y espera en segundo plano (unos 21 MB de memoria). Cuando abres ChristmasRest desde la lista de Slippi, cierra esa ventana y vuelve a abrir el juego con
el programa conectado. Nunca mira dentro de Dolphin: solo pregunta a Windows qué programa tiene abierta la ISO de ChristmasRest, así que no toca otros
juegos. Desactívalo antes de mover o borrar la carpeta de ChristmasRest.

**Para actualizar:** extrae la versión nueva en una carpeta nueva y ábrela una vez. Tus récords y ajustes se quedan, el ayudante pasa solo a la nueva y
después puedes borrar la carpeta vieja.

**Nunca uses bots en Ranked ni Unranked de Slippi.** Aquí las partidas son solo locales, en una copia temporal de Dolphin sin tu cuenta de Slippi.
No cambia tu ISO, ni tu configuración de Slippi, ni tus replays. Solo añade `GALE01r3.ini` a la carpeta `User/GameSettings` de Slippi: es el nombre
que ves en la lista.

La ISO de ChristmasRest hace que Slippi Dolphin use su perfil sin conexión, que no carga los códigos online. No la compartas: contiene el juego.
Cada persona crea la suya con este programa.

El programa solo se conecta para ver la lista de IAs, bajar las que elijas y preguntar a GitHub si hay una versión nueva. No la baja solo: te enseña un botón.

Solo se ha probado en un PC (Windows 10, i7-12700KF) y con un mando virtual. Windows puede avisarte porque el programa no está firmado. Los consejos y
los ejercicios son una pista, no un veredicto, y todavía no los ha revisado ningún jugador fuerte. La red de los vídeos la hemos entrenado nosotros con 30.491
partidas ranked. En partidas que nunca había visto acierta quién quita la siguiente vida el 71 % de las veces (solo con los porcentajes y las vidas ya se
acierta el 69 %). Sirve para ver qué te costó una vida, no para medir tu nivel: a platinos y másters les encuentra casi los mismos fallos por minuto.

Tu nivel sale de la misma red, que sabe qué suele hacer después cada rango. Con una partida de un platino y otra de un máster que nunca había visto,
acierta cuál es cuál el 81 % de las veces; platino y diamante apenas los distingue (59 %). No tiene datos por debajo de platino, no mira tu técnica y solo
aprendió de gente que jugaba contra su mismo rango.

## Credits

This program is a front door to other people's work:

- **The AIs are phillip, by [vladfi1](https://github.com/vladfi1/slippi-ai)**, who trained and published them. We did not train them. His own
  launcher has more options, such as using your graphics card: get it from [his releases](https://github.com/vladfi1/slippi-ai/releases/latest).
- **Faynt and Reyn are by [Frisson Labs](https://huggingface.co/frisson-labs)** (MIT license). We only converted them to the format this program
  uses, and checked on 700 to 2,100 frames of real games that they decide the same as the originals. The two 75M ones are compressed to 8 bits to
  be fast enough: they decide the same on 99.9% of the frames.
- The ISO reads Slippi's recording codes, and the ones that make Fountain of Dreams lighter, from your own Slippi installation; they are by [Project Slippi](https://github.com/project-slippi), Achilles, Myougi and Dan Salvato, and are
  not included. What we know about how Melee works inside comes from the [Melee decompilation](https://github.com/doldecomp/melee).
- In-game training was UnclePunch's idea, and [Training Mode - Community Edition](https://github.com/AlexanderHarrison/TrainingMode-CommunityEdition)
  is the complete tool for that. None of their code is used here.
- The network that judges your games learned from the ranked replays that [erickfm](https://huggingface.co/datasets/erickfm/melee-ranked-replays)
  collected. We trained this one.
- [libmelee](https://github.com/vladfi1/libmelee), [peppi-py](https://github.com/hohav/peppi-py) and [Project Slippi](https://github.com/project-slippi).

Not affiliated with any of them or with Nintendo. MIT license; the libraries inside the program keep their own, see `THIRD_PARTY_LICENSES.txt`.
