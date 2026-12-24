// ChristmasRest: our own mode inside Melee. It takes the place of the game's unused debug mode.
#include "melee.h"

// The program writes this into the ISO before it opens it; characters are positions in CHARACTERS
volatile struct { u32 magic[2]; int character, rival, ai, spanish; } setup = {{0x43524953, 0x45545550}};
#define T(english, spanish_text) (setup.spanish ? spanish_text : english)

// Same order as CHARACTERS in ai.py
static const struct { s8 kind; const char *name; } CHARACTERS[] = {
  {2, "Fox"}, {20, "Falco"}, {9, "Marth"}, {19, "Sheik"}, {15, "Jigglypuff"}, {12, "Peach"}, {0, "C. Falcon"}, {14, "Ice Climbers"},
  {13, "Pikachu"}, {17, "Yoshi"}, {16, "Samus"}, {7, "Luigi"}, {22, "Dr. Mario"}, {25, "Ganondorf"}, {8, "Mario"}, {1, "Donkey Kong"},
  {6, "Link"}, {21, "Young Link"}, {11, "Ness"}, {5, "Bowser"}, {4, "Kirby"}, {10, "Mewtwo"}, {18, "Zelda"}, {24, "Pichu"},
  {3, "Game & Watch"}, {23, "Roy"}};
static const struct { u16 kind; const char *name; } STAGES[] = {
  {0x20, "Final Destination"}, {0x1F, "Battlefield"}, {0x1C, "Dream Land"}, {0x08, "Yoshi's Story"}, {0x02, "Fountain"}, {0x03, "Pokemon Stadium"}};
#define COUNT(a) ((int)(sizeof(a) / sizeof(a[0])))
enum { ROW_TRAIN, ROW_AI, ROW_CHARACTER, ROW_RIVAL, ROW_STAGE, ROW_VS, ROW_MELEE, ROWS };

static int row, character, rival, stage;
static DevText *text;
static u8 letters[2 * 44 * 14];
static Match match;

static void panel(int x, int y, int w, int h) {
  text = DevText_Create(20, x, y, w, h, letters);
  if (!text) return;
  DevText_Show(DevText_GetGObj(), text);
  DevText_HideCursor(text);
  DevText_SetScale(text, 11, 18);
  DevText_SetBGColor(text, (Color){0x12, 0x3A, 0x28, 0xD0});
  static const Color colors[] = {{255, 255, 255, 255}, {120, 255, 150, 255}, {255, 110, 110, 255}, {255, 220, 110, 255}};
  for (int i = 0; i < 4; i++) {
    DevText_StoreColorIndex(text, i);
    DevText_SetTextColor(text, colors[i]);
  }
}
enum { WHITE, GREEN, RED, GOLD };
#define PRINT(color, x, y, ...) (DevText_StoreColorIndex(text, color), DevText_SetCursorXY(text, x, y), DevText_Printf(text, __VA_ARGS__))

static u32 pressed(int *port) {
  for (int i = 0; i < (setup.ai ? 1 : 4); i++)  // the AI holds port 2: it must not move the menu
    if (!HSD_PadCopyStatus[i].err && HSD_PadCopyStatus[i].pressed) {
      *port = i;
      return HSD_PadCopyStatus[i].pressed;
    }
  return 0;
}

// Menu

static int port, choice, leaving;

static void draw_menu(void) {
  if (!text) return;
  DevText_Erase(text);
  PRINT(RED, 11, 0, "C H R I S T M A S R E S T");
#define ROW(n, format, ...) PRINT(row == (n) ? GOLD : WHITE, 2, 2 + (n) + ((n) > ROW_AI) + ((n) > ROW_STAGE), format, row == (n) ? '>' : ' ', ##__VA_ARGS__)
  ROW(ROW_TRAIN, T("%c Practice L-cancels", "%c Entrenar L-cancel"));
  if (setup.ai) ROW(ROW_AI, T("%c Play against the AI", "%c Jugar contra la IA"));
  else ROW(ROW_AI, T("%c AI: press Play in the program", "%c IA: pulsa Jugar en el programa"));
  ROW(ROW_CHARACTER, T("%c Character  < %s >", "%c Personaje  < %s >"), CHARACTERS[character].name);
  if (setup.ai) ROW(ROW_RIVAL, T("%c Rival        %s (AI)", "%c Rival        %s (IA)"), CHARACTERS[rival].name);
  else ROW(ROW_RIVAL, "%c Rival      < %s >", CHARACTERS[rival].name);
  ROW(ROW_STAGE, T("%c Stage      < %s >", "%c Escenario  < %s >"), STAGES[stage].name);
  if (!setup.ai) {
    ROW(ROW_VS, T("%c Versus", "%c Combate (VS)"));
    ROW(ROW_MELEE, T("%c Melee menu", "%c Menu de Melee"));
  }
  PRINT(GREEN, 2, 12, T("A: choose    Left/right: change", "A: elegir    Izquierda/derecha: cambiar"));
}

static void menu_enter(void *unused) {
  leaving = 0;
  panel(78, 100, 44, 14);
  draw_menu();
}

static void menu_frame(void) {
  if (leaving) {  // Zelda starts as Sheik if A is still held when the match loads
    if (!(HSD_PadCopyStatus[port].held & BTN_A)) gm_801A4B60();
    return;
  }
  u32 p = pressed(&port);
  int move = !!(p & (DOWN | STICK_DOWN)) - !!(p & (UP | STICK_UP));
  int side = !!(p & (RIGHT | STICK_RIGHT)) - !!(p & (LEFT | STICK_LEFT));
  int rows = setup.ai ? ROW_VS : ROWS;  // the AI only knows our own matches
  if (move) row = (row + move + rows) % rows;
  int *who = row == ROW_CHARACTER ? &character : row == ROW_RIVAL && !setup.ai ? &rival : 0;
  if (side && who) *who = (*who + side + COUNT(CHARACTERS)) % COUNT(CHARACTERS);
  if (side && row == ROW_STAGE) stage = (stage + side + COUNT(STAGES)) % COUNT(STAGES);
  int chosen = row == ROW_CHARACTER || row == ROW_RIVAL || row == ROW_STAGE ? (setup.ai ? ROW_AI : ROW_TRAIN) : row;
  if (p & (BTN_A | BTN_START) && (chosen != ROW_AI || setup.ai)) {
    choice = chosen;
    lbAudioAx_80024030(1);
    leaving = 1;
  } else if (move || side) {
    lbAudioAx_80024030(2);
    draw_menu();
  }
}

static Mode *vs, melee_vs;
static State ai_states[2];

static void menu_exit(State *state) {
  *vs = melee_vs;
  if (choice == ROW_AI) {
    vs->load = vs->unload = 0;
    vs->states = ai_states;
    gm_ChangeGameModeAfterCurrentScene(MODE_VS);
  }
  if (choice == ROW_VS) gm_ChangeGameModeAfterCurrentScene(MODE_VS);
  if (choice == ROW_MELEE) gm_ChangeGameModeAfterCurrentScene(MODE_MENU);
}

// L-cancel exercise. fp+0x67F is the game's own count of frames since the last L, R or Z: it cancels when it is under 7.

enum { NONE, GOOD, EARLY, LATE, NEVER };
struct { u32 magic; int tries, good, streak, best, result, frames; } lcancel = {0x43524C43};
static int last_state, air, waiting;

static void score(int result, int frames) {
  lcancel.result = result;
  lcancel.frames = frames;
  lcancel.tries++;
  lcancel.streak = result == GOOD ? lcancel.streak + 1 : 0;
  lcancel.good += result == GOOD;
  if (lcancel.streak > lcancel.best) lcancel.best = lcancel.streak;
}

static void draw_lcancel(void) {
  if (!text) return;
  DevText_Erase(text);
  switch (lcancel.result) {
    case NONE: PRINT(WHITE, 1, 0, "%s", T("Do an aerial, press L, R or Z to land", "Haz un aereo y pulsa L, R o Z al caer")); break;
    case GOOD: PRINT(GREEN, 1, 0, T("GOOD: %d frames before landing", "BIEN: %d fotogramas antes del suelo"), lcancel.frames); break;
    case EARLY: PRINT(RED, 1, 0, T("EARLY: %d before. The limit is 6", "PRONTO: %d antes. El maximo es 6"), lcancel.frames); break;
    case LATE: PRINT(RED, 1, 0, T("LATE: %d after landing", "TARDE: %d despues de caer"), lcancel.frames); break;
    case NEVER: PRINT(RED, 1, 0, "%s", T("YOU DID NOT PRESS L, R or Z", "NO HAS PULSADO L, R ni Z")); break;
  }
  PRINT(GOLD, 1, 1, T("%d of %d   Streak %d   Best %d", "%d de %d   Racha %d   Mejor %d"), lcancel.good, lcancel.tries, lcancel.streak, lcancel.best);
  PRINT(WHITE, 1, 2, "%s", T("D-pad down: back to the menu", "Cruceta abajo: volver al menu"));
}

static void lcancel_start(void) {
  lcancel.tries = lcancel.good = lcancel.streak = lcancel.best = lcancel.result = lcancel.frames = 0;
  last_state = air = waiting = 0;
  panel(100, 30, 40, 3);
  draw_lcancel();
}

static void lcancel_frame(void) {
  char *gobj = Player_GetEntity(0);
  if (HSD_PadCopyStatus[port].pressed & DOWN) {
    gm_801A4B60();
    return;
  }
  if (!gobj) return;
  char *fp = *(char **)(gobj + 0x2C);
  int state = *(int *)(fp + 0x10), since = *(u8 *)(fp + 0x67F);
  int aerial = state >= AERIAL_FIRST && state <= AERIAL_LAST;
  int tries = lcancel.tries;
  if (waiting) {  // landed without canceling: did the press come just after?
    waiting++;
    if (since < waiting - 1) score(LATE, waiting - 1 - since), waiting = 0;
    else if (waiting > 15 || aerial) score(NEVER, 0), waiting = 0;
  }
  if (state >= LANDING_FIRST && state <= LANDING_LAST && last_state >= AERIAL_FIRST && last_state <= AERIAL_LAST) {
    if (since < 7) score(GOOD, since);
    else if (since <= air) score(EARLY, since);
    else waiting = 1;
  }
  air = aerial ? air + 1 : 0;
  last_state = state;
  if (tries != lcancel.tries) draw_lcancel();
}

static void match_enter(State *state) {
  int ai = choice == ROW_AI;  // the AI runs on the PC and holds the controller in port 2
  gm_SetupRulesDefaults(&match.rules);
  match.rules.stage = STAGES[stage].kind;
  match.rules.items = -1;
  match.rules.flags[0] &= 0x1C;  // training: no timer and no stocks, it lasts until you leave
  if (ai) {
    match.rules.flags[0] |= 0x22;  // stock match with a timer
    match.rules.flags[2] |= 0x80;
    match.rules.time = 8 * 60;
  } else {
    match.rules.match_start = lcancel_start;
    match.rules.frame_end = lcancel_frame;
  }
  gm_SetupAllPlayerDefaults(match.players);
  for (int i = 0; i < 2; i++) {
    match.players[i].kind = CHARACTERS[i ? rival : character].kind;
    match.players[i].slot = ai ? 0 : i;  // 0 human, 1 CPU
    match.players[i].stocks = 4;
    match.players[i].color = i && rival == character;
  }
  match.players[0].port = port + 1;
  match.players[1].port = ai ? 2 : 0;
  match.players[1].cpu_kind = 0;  // stands still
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
  character = setup.character;
  rival = setup.rival;
  row = setup.ai ? ROW_AI : ROW_TRAIN;
  for (Mode *m = gm_GetAllGameModes(); m->kind != 0x2D; m++) {
    if (m->kind == MODE_DEBUG) *m = (Mode){0, MODE_DEBUG, 0, 0, 0, states};
    if (m->kind == MODE_VS) vs = m, melee_vs = *m;
  }
  for (Scene *s = gm_GetAllGameScenes(); s->kind != 0x2D; s++)
    if (s->kind == SCENE_DEBUG) s->frame = menu_frame, s->enter = menu_enter, s->exit = 0;
  gm_801A4510();
}
