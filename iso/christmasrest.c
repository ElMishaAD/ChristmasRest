// ChristmasRest: our own mode inside Melee. It takes the place of the game's unused debug mode.
#include "melee.h"

// The program on the PC and the game talk through this. The program finds it by its first two words.
enum { LINES = 12, WIDTH = 46, DRILLS_MAX = 100, OWN = 200 };
volatile struct {
  u32 magic[2];
  int spanish, character, rival;          // the program writes these into the ISO before it opens it
  u32 beat;                               // it goes up while the program is there
  int ask, mine, theirs, item, port;      // what the game wants; ask_id goes up last
  u32 ask_id, answer_id;                  // answered when both are the same
  int state, total;
  int update;                             // there is a newer version of the program
  char line[WIDTH], rows[LINES][WIDTH];
  int best[DRILLS_MAX];                   // best streak of each exercise; the program keeps it between days
  int plan[LINES];                        // the exercise in each row of the practice plan, or -1; OWN is the worst of the character's
} mail = {{0x43524953, 0x4D41494C}};
enum { ASK_NOTHING, ASK_MODELS, ASK_LOAD, ASK_COACH, ASK_CLIPS };
enum { DONE, WORKING, FAILED };
#define T(english, spanish_text) (mail.spanish ? spanish_text : english)

// Same order as CHARACTERS in ai.py
static const struct { s8 kind; const char *name; } CHARACTERS[] = {
  {2, "Fox"}, {20, "Falco"}, {9, "Marth"}, {19, "Sheik"}, {15, "Jigglypuff"}, {12, "Peach"}, {0, "C. Falcon"}, {14, "Ice Climbers"},
  {13, "Pikachu"}, {17, "Yoshi"}, {16, "Samus"}, {7, "Luigi"}, {22, "Dr. Mario"}, {25, "Ganondorf"}, {8, "Mario"}, {1, "Donkey Kong"},
  {6, "Link"}, {21, "Young Link"}, {11, "Ness"}, {5, "Bowser"}, {4, "Kirby"}, {10, "Mewtwo"}, {18, "Zelda"}, {24, "Pichu"},
  {3, "Game and Watch"}, {23, "Roy"}};
enum { FOX, FALCO, MARTH, SHEIK, PUFF, PEACH, FALCON, CLIMBERS, PIKACHU,
       YOSHI, SAMUS, LUIGI, DOC, GANON, MARIO, DK, LINK,
       YLINK, NESS, BOWSER, KIRBY, MEWTWO, ZELDA, PICHU, GAW, ROY };
static const struct { u16 kind; float edge; const char *name; } STAGES[] = {
  {0x20, 85.57f, "Final Destination"}, {0x1F, 68.4f, "Battlefield"}, {0x1C, 77.27f, "Dream Land"}, {0x08, 56.0f, "Yoshi's Story"},
  {0x02, 63.35f, "Fountain"}, {0x03, 87.75f, "Pokemon Stadium"}};
enum { FD, BATTLEFIELD };
#define COUNT(a) ((int)(sizeof(a) / sizeof(a[0])))

static int character, rival, stage, port, drill;
static int seen_stage;  // the one being played
static Match match;

// Text

enum { WHITE, GREEN, RED, GOLD, GREY };
static DevText *text;
static u8 letters[2 * 48 * 20];
static int theme, year;  // chosen by the console's clock, which Dolphin sets to the PC's
// from and to are month * 100 + day; it takes the first one that fits
static const struct { int from, to; Color back; u8 title, flake; char flakes[3]; const char *hello[2]; } THEMES[] = {
  {1231, 1231, {0x2A, 0x16, 0x46, 0xD0}, GOLD, GOLD, "+x", {"Happy New Year", "Feliz Nochevieja"}},
  {101, 101, {0x2A, 0x16, 0x46, 0xD0}, GOLD, GOLD, "+x", {"Happy %d", "Feliz %d"}},
  {1201, 1231, {0x12, 0x3A, 0x28, 0xD0}, RED, WHITE, "+.", {"Merry Christmas", "Feliz Navidad"}},
  {101, 106, {0x12, 0x3A, 0x28, 0xD0}, RED, WHITE, "+.", {"Happy holidays", "Felices fiestas"}},
  {210, 215, {0x4A, 0x14, 0x30, 0xD0}, WHITE, RED, "vo", {"Happy Valentines", "Feliz San Valentin"}},
  {621, 831, {0x0C, 0x3C, 0x5A, 0xD0}, GOLD, GOLD, "o.", {"Happy summer", "Feliz verano"}},
  {1015, 1102, {0x2C, 0x14, 0x08, 0xD0}, GOLD, GREY, "vx", {"Happy Halloween", "Feliz Halloween"}},
  {0, 9999, {0x14, 0x1E, 0x32, 0xD0}, WHITE, 0, "", {"", ""}}};

static void find_theme(void) {
  CalendarTime now;
  OSTicksToCalendarTime(OSGetTime(), &now);
  int day = (now.month + 1) * 100 + now.day;
  year = now.year;
  for (theme = 0; day < THEMES[theme].from || day > THEMES[theme].to;) theme++;
}

#define PRINT(color, x, y, ...) (DevText_StoreColorIndex(text, color), DevText_SetCursorXY(text, x, y), DevText_Printf(text, __VA_ARGS__))

static void panel(int x, int y, int w, int h) {
  text = DevText_Create(20, x, y, w, h, letters);
  if (!text) return;
  DevText_Show(DevText_GetGObj(), text);
  DevText_HideCursor(text);
  DevText_SetScale(text, 11, 18);
  DevText_SetBGColor(text, THEMES[theme].back);
  static const Color colors[] = {{255, 255, 255, 255}, {120, 255, 150, 255}, {255, 110, 110, 255}, {255, 220, 110, 255}, {150, 175, 160, 255}};
  for (int i = 0; i < COUNT(colors); i++) {
    DevText_StoreColorIndex(text, i);
    DevText_SetTextColor(text, colors[i]);
  }
}

#include "drills.c"

// Talking to the program

static int silent;  // frames since the program last showed up
static u32 last_beat;

static int program_open(void) {
  if (mail.beat != last_beat) last_beat = mail.beat, silent = 0;
  else if (silent < 1000) silent++;
  return last_beat && silent < 180;
}

static void ask(int what, int item) {
  mail.ask = what;
  mail.mine = character;
  mail.theirs = rival;
  mail.item = item;
  mail.port = port + 1;
  mail.state = WORKING;
  mail.ask_id = mail.ask_id + 1;
}
static int whole;  // show every AI, or only one for each difficulty and the ones that play like somebody
static void ask_models(int first) { ask(ASK_MODELS, whole << 16 | first); }
static int answered(void) { return mail.answer_id == mail.ask_id; }

// Menu

enum { MAIN, MODELS, TRAINING, COACH };
enum { START_NOTHING, START_AI, START_DRILL, START_VERSUS, START_MELEE };
static int page, cursor, top, choice, leaving, loading, was_open;
static int spot[4];  // where the cursor was in each page
static int pick;     // the game to see again, or the exercise of the plan
static int source;   // what the coach shows
static const char *const SOURCES[][2] = {{"Slippi", "Slippi"}, {"against the AI", "contra la IA"}, {"video of my mistakes", "video de mis fallos"},
                                          {"my progress", "mi progreso"}, {"practice plan", "plan de practica"}};
enum { VIDEO = 2, PLAN = 4 };
static int models;   // how many the program has for these characters

static u32 pressed(void) {
  for (int i = 0; i < 4; i++) {
    Pad *p = &HSD_PadCopyStatus[i];
    if (i == 1 && was_open) continue;  // the program holds this port for the AI
    if (!p->err && (p->pressed || p->repeat)) {
      port = i;
      return p->pressed | (p->repeat & (UP | DOWN | LEFT | RIGHT | STICK_UP | STICK_DOWN | STICK_LEFT | STICK_RIGHT));
    }
  }
  return 0;
}

static void row(int y, int selected, const char *name, const char *value, int choosable) {
  PRINT(selected ? GOLD : WHITE, 1, y, choosable ? "%c %-12s < %s >" : "%c %-12s %s", selected ? '>' : ' ', name, value);
}
static int line_color(void) { return mail.state == FAILED ? RED : GREEN; }

static int clock;  // moves what falls

// The menu lists the exercises of the chosen character first, and then everybody's
static int listed(void) {
  int all = 0;
  for (int i = 0; i < COUNT(DRILLS); i++) all += !DRILLS[i].who || DRILLS[i].who == character + 1;
  return all;
}
static int nth(int row) {
  for (int mine = 1; mine >= 0; mine--)
    for (int i = 0; i < COUNT(DRILLS); i++)
      if (DRILLS[i].who == (mine ? character + 1 : 0) && row-- == 0) return i;
  return 0;
}

static int planned(int row) {
  if (mail.plan[row] < OWN) return mail.plan[row];
  int worst = 0;
  for (int i = 0; i < COUNT(DRILLS); i++)
    if (DRILLS[i].who == mail.mine + 1 && (!DRILLS[worst].who || mail.best[i] < mail.best[worst])) worst = i;
  return worst;
}
static void draw_plan(void) {
  for (int i = 0; i < LINES && i < mail.total; i++) {
    if (mail.plan[i] < 0) {
      PRINT(WHITE, 1, 4 + i, "%s", (char *)mail.rows[i]);
      continue;
    }
    int at = planned(i), goal = 5;
    while (goal <= mail.best[at]) goal *= 2;
    PRINT(i == pick ? GOLD : GREEN, 1, 4 + i, "%c %-24s", i == pick ? '>' : ' ', DRILLS[at].name[!!mail.spanish]);
    PRINT(i == pick ? GOLD : GREEN, 28, 4 + i, T("streak %d/%d", "racha %d/%d"), mail.best[at], goal);
  }
}

static void draw_missing(int y) {
  PRINT(RED, 2, y, "%s", T("Open ChristmasRest on your PC", "Abre ChristmasRest en tu PC"));
  PRINT(GREY, 2, y + 2, "%s", T("In its window you can make it open by itself", "En su ventana puedes hacer que se abra solo"));
}

static void draw_menu(void) {
  if (!text) return;
  DevText_Erase(text);
  if (page == MAIN && THEMES[theme].flakes[0])  // the lists use the same signs
    for (int i = 0; i < 26; i++)  // behind the text; each one falls at its own pace
      PRINT(i & 1 ? GREY : THEMES[theme].flake, (i * 29 + clock / 40 * (i & 1)) % 47, (i * 7 + clock / (12 + i % 3 * 6)) % 20, "%c", THEMES[theme].flakes[i & 1]);
  PRINT(THEMES[theme].title, 12, 0, "C H R I S T M A S R E S T");
  const char *back = T("B: back", "B: volver");
  if (page == MAIN) {
    row(3, cursor == 0, "AI Training", "", 0);
    row(5, cursor == 1, "Training", "", 0);
    row(7, cursor == 2, T("Replay coach", "Coach replays"), "", 0);
    row(9, cursor == 3, T("Versus", "Combate (VS)"), "", 0);
    row(11, cursor == 4, T("Melee menu", "Menu de Melee"), "", 0);
    static const char *const HELP[][2] = {
      {"Fight an AI of the level you choose", "Lucha contra una IA del nivel que elijas"},
      {"Exercises that tell you what went wrong", "Ejercicios que te dicen en que fallas"},
      {"Why you lose, from your own Slippi games", "Por que pierdes, segun tus partidas de Slippi"},
      {"Local matches, as always", "Combates locales, como siempre"},
      {"Everything else in the game", "Todo lo demas del juego"}};
    PRINT(GOLD, 2, 13, THEMES[theme].hello[!!mail.spanish], year);
    PRINT(GREEN, 2, 15, "%s", HELP[cursor][!!mail.spanish]);
    if (mail.update) PRINT(GOLD, 2, 19, "%s", T("New version! See the ChristmasRest window", "Version nueva: mira la ventana del programa"));
    if (!was_open && (cursor == 0 || cursor == 2)) PRINT(RED, 2, 17, "%s", T("Needs the ChristmasRest program open", "Necesita el programa ChristmasRest abierto"));
  } else if (page == MODELS) {
    row(2, cursor == 0, T("You", "Tu"), CHARACTERS[character].name, 1);
    row(3, cursor == 1, T("AI", "IA"), CHARACTERS[rival].name, 1);
    row(4, cursor == 2, T("Stage", "Escenario"), STAGES[stage].name, 1);
    PRINT(GREY, 2, 6, "%s", T("  Easiest first           ELO   W-L", "  De facil a dificil      ELO   G-P"));
    if (!was_open) draw_missing(8);
    else if (answered() || loading) {
      for (int i = 0; i < 10 && top + i < mail.total; i++) {
        int here = cursor == 3 + top + i;
        PRINT(here ? GOLD : WHITE, 1, 7 + i, "%c %s", here ? '>' : ' ', (char *)mail.rows[i]);
      }
    }
    PRINT(line_color(), 2, 18, "%s", (char *)mail.line);
    PRINT(GREY, 2, 19, "%s   %s", T("A: play", "A: jugar"), back);
  } else if (page == TRAINING) {
    row(2, cursor == 0, T("You", "Tu"), CHARACTERS[character].name, 1);
    row(3, cursor == 1, T("Rival", "Rival"), CHARACTERS[rival].name, 1);
    row(4, cursor == 2, T("Stage", "Escenario"), STAGES[stage].name, 1);
    for (int i = 0; i < 11 && top + i < listed(); i++) {
      int at = nth(top + i);
      const Drill *d = &DRILLS[at];
      int here = cursor == 3 + top + i;
      PRINT(here ? GOLD : d->who ? GREEN : WHITE, 1, 6 + i, "%c %-24s", here ? '>' : ' ', d->name[!!mail.spanish]);
      if (mail.best[at]) PRINT(GREEN, 30, 6 + i, T("best %d", "mejor %d"), mail.best[at]);
    }
    if (cursor > 2) {
      const Drill *d = &DRILLS[nth(cursor - 3)];
      if (d->ai && mail.line[0]) PRINT(line_color(), 2, 18, "%s", (char *)mail.line);
      else PRINT(GREEN, 2, 18, "%s", d->help[!!mail.spanish]);
      if (d->ai && !was_open) PRINT(RED, 2, 19, "%s", T("Needs the ChristmasRest program open", "Necesita el programa ChristmasRest abierto"));
      else PRINT(GREY, 2, 19, "%s", back);
    }
  } else {
    row(2, cursor == 0, T("Games", "Partidas"), SOURCES[source][!!mail.spanish], 1);
    if (!was_open) draw_missing(4);
    else if (source == PLAN) {
      if (loading || (answered() && (mail.ask == ASK_LOAD || mail.state == DONE))) draw_plan();
    } else if (source == VIDEO) {
      if (mail.ask == ASK_CLIPS || (answered() && mail.state == DONE))
        for (int i = 0; i < LINES && i < mail.total; i++) PRINT(i == pick ? GOLD : WHITE, 1, 4 + i, "%c %s", i == pick ? '>' : ' ', (char *)mail.rows[i]);
    } else if (answered() && mail.state == DONE)
      for (int i = 0; i < LINES; i++) PRINT(mail.rows[i][0] == ' ' ? WHITE : GOLD, 1, 4 + i, "%s", (char *)mail.rows[i]);
    PRINT(line_color(), 2, 18, "%s", (char *)mail.line);
    if (source == VIDEO) PRINT(GREY, 2, 19, "%s   %s", T("A: make the video", "A: hacer el video"), back);
    else if (source == PLAN) PRINT(GREY, 2, 19, "%s   %s", T("A: practice it", "A: practicarlo"), back);
    else PRINT(GREY, 2, 19, T("Up/down: read    %s", "Arriba/abajo: leer    %s"), back);
  }
}

static int rows_in_page(void) {
  if (page == MAIN) return 5;
  if (page == MODELS) {
    if (answered() && mail.state == DONE) models = mail.total;
    return 3 + (was_open ? models : 0);
  }
  return 3 + listed();
}

static void open_page(int next) {
  spot[page] = cursor;
  page = next;
  cursor = spot[page];
  top = 0;
  mail.line[0] = 0;
  if (page == MODELS) cursor = cursor > 2 ? 3 : cursor, ask_models(0);
  if (page == TRAINING && cursor > 13) top = cursor - 13;
  if (page == COACH) cursor = pick = source = 0, ask(ASK_COACH, 0);
}

static void menu_enter(void *unused) {
  leaving = loading = 0;
  mail.ask = ASK_NOTHING;
  find_theme();
  panel(56, 60, 48, 20);
  if (page == MODELS) ask_models(top);
  if (page == COACH) ask(ASK_COACH, source << 16);
  draw_menu();
}

static void leave(int with) {
  choice = with;
  lbAudioAx_80024030(1);
  leaving = 1;
}

static void start_drill(int which, int open) {
  drill = which;
  if (!DRILLS[drill].ai) leave(START_DRILL);
  else if (open) lbAudioAx_80024030(1), ask(ASK_LOAD, -1), loading = START_DRILL;
}

static void menu_frame(void) {
  static u32 last_answer;
  static int last_state;
  static char last_line;
  if (leaving) {  // Zelda starts as Sheik if A is still held when the match loads
    if (!(HSD_PadCopyStatus[port].held & BTN_A)) gm_801A4B60();
    return;
  }
  int open = program_open(), changed = open != was_open;
  if (++clock % 6 == 0 && page == MAIN && THEMES[theme].flakes[0]) changed = 1;
  if (open && !was_open) {
    was_open = 1;
    if (page == MODELS) ask_models(top);
    if (page == COACH) ask(ASK_COACH, source << 16);
  }
  was_open = open;
  char sum = 0;  // the program changed its message
  for (int i = 0; i < WIDTH; i++) sum = sum * 31 + mail.line[i];
  if (mail.answer_id != last_answer || mail.state != last_state || sum != last_line) changed = 1;
  last_answer = mail.answer_id, last_state = mail.state, last_line = sum;

  u32 p = pressed();
  int move = !!(p & (DOWN | STICK_DOWN)) - !!(p & (UP | STICK_UP));
  int side = !!(p & (RIGHT | STICK_RIGHT)) - !!(p & (LEFT | STICK_LEFT));
  if (loading) {
    if (p & BTN_B) loading = 0, mail.ask = ASK_NOTHING, page == COACH ? ask(ASK_COACH, source << 16) : ask_models(top), lbAudioAx_80024030(0);
    else if (!open) loading = 0;
    else if (answered() && mail.state == DONE) leave(loading), loading = 0;
    else if (answered() && mail.state == FAILED) loading = 0;
    else if (!changed) return;
    draw_menu();
    return;
  }
  if (p & BTN_B && page != MAIN) {
    lbAudioAx_80024030(0);
    mail.ask = ASK_NOTHING;
    open_page(MAIN);
    draw_menu();
    return;
  }
  if (page == COACH) {
    int first = mail.item & 0xFFFF;
    if (source == PLAN && !side) {
      int ready = answered() && (mail.ask == ASK_LOAD || mail.state == DONE) && mail.total > 0;
      if (move && ready)
        do pick = (pick + move + mail.total) % mail.total;
        while (mail.plan[pick] < 0);
      if (p & BTN_A && ready) {
        if (mail.plan[pick] < 0) pick = 0;  // the first row always has one
        character = mail.character = mail.mine;
        start_drill(planned(pick), open), changed = 1;
      }
    } else if (source == VIDEO && !side) {
      int games = answered() && (mail.ask == ASK_CLIPS || mail.state == DONE) ? mail.total : 0;
      if (move && games) pick = (pick + move + games) % games;
      if (p & BTN_A && games && open) lbAudioAx_80024030(1), ask(ASK_CLIPS, 2 << 16 | pick), changed = 1;
    } else if (side) pick = 0, source = (source + side + COUNT(SOURCES)) % COUNT(SOURCES), ask(ASK_COACH, source << 16);
    else if (move && answered() && mail.state == DONE) {
      int next = first + move * (LINES - 2);
      if (next < 0) next = 0;
      if (next < mail.total && next != first) ask(ASK_COACH, source << 16 | next);
    }
    if (move || side) lbAudioAx_80024030(2);
    if (move || side || changed) draw_menu();
    return;
  }
  int rows = rows_in_page();
  if (cursor >= rows) cursor = rows - 1;
  if (move) cursor = (cursor + move + rows) % rows;
  int window = page == MODELS ? 10 : 11, first = top;
  if (cursor - 3 < top) top = cursor > 3 ? cursor - 3 : 0;
  if (cursor - 3 >= top + window) top = cursor - 2 - window;
  if (page != MAIN && side) {
    int *who = cursor == 0 ? &character : cursor == 1 ? &rival : 0;
    if (who) *who = (*who + side + COUNT(CHARACTERS)) % COUNT(CHARACTERS), mail.character = character, mail.rival = rival, mail.line[0] = 0;
    if (cursor == 2) stage = (stage + side + COUNT(STAGES)) % COUNT(STAGES);
    if (page == MODELS && who) top = models = 0, ask_models(0);
  }
  if (page == MODELS && top != first) ask_models(top);
  if (p & (BTN_A | BTN_START)) {
    if (page == MAIN) {
      if (cursor < 3) lbAudioAx_80024030(1), open_page(1 + cursor);
      else leave(cursor == 3 ? START_VERSUS : START_MELEE);
    } else if (cursor > 2 && page == MODELS) {
      if (open && answered() && mail.state == DONE) {
        lbAudioAx_80024030(1);
        if (mail.rows[cursor - 3 - top][0] == '(') whole = !whole, cursor = 3, top = 0, ask_models(0);
        else ask(ASK_LOAD, whole << 16 | (cursor - 3)), loading = START_AI;
      }
    } else if (cursor > 2) {
      start_drill(nth(cursor - 3), open);
    }
    changed = 1;
  } else if (move || side) lbAudioAx_80024030(2);
  if (changed || move || side) draw_menu();
}

static Mode *vs, melee_vs;
static State ai_states[2];

static void menu_exit(State *state) {
  *vs = melee_vs;
  if (choice == START_AI || (choice == START_DRILL && DRILLS[drill].ai)) {
    vs->load = vs->unload = 0;
    vs->states = ai_states;
    gm_ChangeGameModeAfterCurrentScene(MODE_VS);
  }
  if (choice == START_VERSUS) gm_ChangeGameModeAfterCurrentScene(MODE_VS);
  if (choice == START_MELEE) gm_ChangeGameModeAfterCurrentScene(MODE_MENU);
}

static void match_enter(State *state) {
  const Drill *d = choice == START_DRILL ? &DRILLS[drill] : 0;
  int ai = !d || d->ai;  // the AI runs on the PC and holds the controller in port 2
  seen_stage = d && d->stage >= 0 ? d->stage : stage;
  gm_SetupRulesDefaults(&match.rules);
  match.rules.stage = STAGES[seen_stage].kind;
  match.rules.items = -1;
  match.rules.flags[0] &= 0x1C;  // training: no timer and no stocks, it lasts until you leave
  match.rules.match_start = match.rules.frame_start = match.rules.frame_end = 0;
  if (d) {
    match.rules.match_start = drill_start;
    match.rules.frame_start = drill_before;
    match.rules.frame_end = drill_after;
    if (!ai) match.rules.flags[1] |= 0x30;  // no "Ready, GO", as in some of the game's events
  } else {
    match.rules.flags[0] |= 0x22;  // stock match with a timer
    match.rules.flags[2] |= 0x80;
    match.rules.time = 8 * 60;
  }
  gm_SetupAllPlayerDefaults(match.players);
  int who[2] = {character, d && d->rival >= 0 ? d->rival : rival};
  for (int i = 0; i < 2; i++) {
    match.players[i].kind = CHARACTERS[who[i]].kind;
    match.players[i].slot = 0;  // both human: in the exercises we move the second controller
    match.players[i].stocks = 4;
    match.players[i].color = i && who[0] == who[1];
    if (!ai) match.players[i].flags &= ~0x40;  // no entrance, like the game's own training
  }
  match.players[0].port = port + 1;
  match.players[1].port = dummy_port(ai) + 1;
  gm_LoadAnnouncer();
}

static State states[] = {
  {0, 3, 0, 0, menu_exit, SCENE_DEBUG, 0, 0},
  {1, 2, 0, match_enter, 0, SCENE_VS, &match, gmVsMelee_VsExitInfo},
  {0xFF}};

static void ai_exit(State *state) { gm_ChangeGameModeAfterCurrentScene(MODE_DEBUG); }

// Slippi only records matches in state 2 of the VS mode, and the AI sees the game through that recording
static State ai_states[2] = {{2, 2, 0, match_enter, ai_exit, SCENE_VS, &match, gmVsMelee_VsExitInfo}, {0xFF}};

__attribute__((section(".entry"))) void christmasrest_boot(void) {
  character = mail.character;
  rival = mail.rival;
  for (Mode *m = gm_GetAllGameModes(); m->kind != 0x2D; m++) {
    if (m->kind == MODE_DEBUG) *m = (Mode){0, MODE_DEBUG, 0, 0, 0, states};
    if (m->kind == MODE_VS) vs = m, melee_vs = *m;
  }
  for (Scene *s = gm_GetAllGameScenes(); s->kind != 0x2D; s++)
    if (s->kind == SCENE_DEBUG) s->frame = menu_frame, s->enter = menu_enter, s->exit = 0;
  gm_801A4510();
}
