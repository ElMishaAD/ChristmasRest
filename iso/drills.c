// The exercises. Each one looks at the fighters every frame and says what happened in the last attempt.

// Fighter data, by its place in the game's own structure
#define AT(f, offset, type) (*(type *)((f) + (offset)))
#define STATE(f) AT(f, 0x10, int)
#define FACING(f) AT(f, 0x2C, float)
#define SPEED(f) AT(f, 0x80, Vec)
#define POS(f) AT(f, 0xB0, Vec)
#define AIRBORNE(f) AT(f, 0xE0, int)
#define STICK(f) (&AT(f, 0x620, float))
#define PRESSED(f) AT(f, 0x668, u32)
#define SINCE_SHIELD(f) AT(f, 0x67F, u8)  // frames since L, R or Z, the game's own count: it cancels lag when under 7
#define ANIMATION(f) AT(f, 0x894, float)  // frame of the current animation
#define PERCENT(f) AT(f, 0x1830, float)
#define HITLAG(f) AT(f, 0x195C, float)
#define JUMPS_USED(f) AT(f, 0x1968, u8)
#define LEDGE_SAFE(f) AT(f, 0x1990, int)  // frames of intangibility left
#define SHIELD(f) AT(f, 0x1998, float)
#define ATTACK(f) AT(f, 0x206C, u16)  // goes up with every attack
#define LANDED(f) AT(f, 0x208C, int)  // the last move that hit, one of the moves below
#define IN_HITLAG(f) (AT(f, 0x221A, u8) & 0x20)
#define IN_HITSTUN(f) (AT(f, 0x221C, u8) & 2)
enum { S_WAIT = 14, S_TURN = 18, S_DASH = 20, S_RUN = 21, S_JUMPSQUAT = 24, S_JUMP = 25, S_JUMP_B = 26, S_FALL = 29, S_TUMBLE = 38, S_SQUAT = 39,
       S_LANDING = 42, S_LANDING_SPECIAL = 43, S_AERIAL = 65, S_AERIAL_END = 69, S_AERIAL_LANDING = 70, S_AERIAL_LANDING_END = 74,
       S_DAMAGE = 75, S_DAMAGE_END = 91, S_GUARD_ON = 178, S_GUARD = 179, S_GUARD_OFF = 180, S_GUARD_STUN = 181, S_GUARD_REFLECT = 182,
       S_DOWN = 183, S_DOWN_END = 198, S_TECH = 199, S_TECH_F = 200, S_TECH_B = 201, S_TECH_WALL_END = 204,
       S_GRAB = 212, S_GRABBING = 216, S_GRABBED = 223, S_GRABBED_END = 228, S_ESCAPED = 229, S_ROLL_F = 233, S_ROLL_B = 234, S_SPOTDODGE = 235, S_AIRDODGE = 236,
       S_DROP = 244, S_LEDGE = 252, S_LEDGE_WAIT = 253, S_LEDGE_END = 263 };
static int between(int x, int a, int b) { return x >= a && x <= b; }
static float distance(float a, float b) { return a > b ? a - b : b - a; }

typedef struct {
  const char *name[2], *help[2];
  s8 rival, stage;  // -1: the chosen one
  s8 ai;            // the AI plays the rival
  void (*reset)(void), (*before)(void), (*after)(void);
  const char *options[4][2];
  // Exercises of one character
  u8 who;                    // character + 1; 0: everybody
  u8 first, then, least;     // moves, and the damage the second one must do
  u8 percents[4];            // instead of options
} Drill;
enum { ANY, JAB = 2, DASH = 6, FTILT, UTILT, DTILT, FSMASH, USMASH, DSMASH, NAIR, FAIR, BAIR, UAIR, DAIR, NEUTRAL_B, SIDE_B, UP_B, DOWN_B,
       FTHROW = 53, BTHROW, UTHROW, DTHROW, CARGO_UP = 59, PUMMEL = 52, GRAB = 255 };  // the game's own numbers, except the last one
static const Drill DRILLS[88];

struct { u32 magic; int tries, good, streak, best, result, frames; } score = {0x53434F52};
static char message[48];
static int message_color, redraw;
static char *me, *foe;               // the two fighters
static int was, foe_was, in_state, foe_in_state;  // state in the previous frame, and frames in the current one
static int clock, option, restart_in, hide;
static int n[8];                     // what each exercise remembers of the current attempt; zero when it starts

#define SAY(color, ...) (sprintf(message, __VA_ARGS__), message_color = (color), redraw = 1)
static void count(int good) {
  score.tries++;
  score.result = good ? 1 : 2;
  score.streak = good ? score.streak + 1 : 0;
  score.good += good;
  if (score.streak > score.best) score.best = score.streak;
  if (score.best > mail.best[drill]) mail.best[drill] = score.best;
}
#define GOOD(...) (SAY(GREEN, __VA_ARGS__), count(1))
#define BAD(...) (SAY(RED, __VA_ARGS__), count(0))
static void forget(void) { for (int i = 0; i < COUNT(n); i++) n[i] = 0; }

static char *fighter(int slot) {
  char *gobj = Player_GetEntity(slot);
  return gobj ? AT(gobj, 0x2C, char *) : 0;
}

// The second controller is ours in every exercise without an AI

static Pad *pad;
static int dummy_port(int ai) { return ai || port != 1 ? 1 : 0; }
static void hold(u32 buttons, float x, float y) {
  pad->pressed |= buttons & ~pad->last;
  pad->held |= buttons;
  pad->nml[0] = x;
  pad->nml[1] = y;
}
static void release(void) {
  static u32 last;
  last = pad->held;
  *pad = (Pad){.last = last};
}

// Moving fighters around

static int movable(char *f) {
  int s = STATE(f);
  // Interrupting the entrance (322 to 324) would leave the fighter flat: it grows during it
  return !IN_HITLAG(f) && s >= S_WAIT && !between(s, 322, 324) && !between(s, S_GRAB, S_ESCAPED) && !between(s, 239, 243);
}
static void place(int slot, float x, float y, float facing, int percent) {
  void *gobj = Player_GetEntity(slot);
  char *f = fighter(slot);
  Vec to = {x, y, 0}, still = {0, 0, 0};
  ftCommon_SetAirborne(f);
  ftCo_Fall_Enter(gobj);
  POS(f) = AT(f, 0xBC, Vec) = to;
  SPEED(f) = AT(f, 0x74, Vec) = AT(f, 0x8C, Vec) = AT(f, 0x98, Vec) = still;
  AT(f, 0xEC, float) = 0;
  FACING(f) = facing;
  JUMPS_USED(f) = 1;
  SHIELD(f) = 60;
  mpColl_SetAllPositions(f + 0x6F0, &to);
  ftLib_SetPercent(gobj, percent);
  Player_SetHUDDamage(slot, percent);
}
static void face_off(float apart, int percent) {
  place(0, -apart / 2, 1, 1, 0);
  place(1, apart / 2, 1, -1, percent);
}

static void draw_drill(void) {
  if (!text) return;
  const Drill *d = &DRILLS[drill];
  DevText_Erase(text);
  PRINT(message_color, 1, 0, "%s", message[0] ? message : d->help[!!mail.spanish]);
  PRINT(GOLD, 1, 1, T("%d of %d   Streak %d   Best %d", "%d de %d   Racha %d   Mejor %d"), score.good, score.tries, score.streak, score.best);
  PRINT(GREY, 1, 2, "%s", T("D-pad: down menu, left again", "Cruceta: abajo menu, izq. repetir"));
  if (d->options[0][0]) PRINT(WHITE, 1, 3, T("Up: %s", "Arriba: %s"), d->options[option][!!mail.spanish]);
  else if (d->percents[1]) PRINT(WHITE, 1, 3, T("Up: %d damage", "Arriba: %d de dano"), d->percents[option]);
}
static int has_option(int i) { return i < 4 && (DRILLS[drill].options[i][0] || (i && DRILLS[drill].percents[i])); }

static void drill_start(void) {
  score.tries = score.good = score.streak = score.best = score.result = score.frames = 0;
  message[0] = message_color = option = clock = 0;
  was = foe_was = in_state = foe_in_state = restart_in = 0;
  forget();
  panel(20, 24, 46, has_option(1) ? 4 : 3);
  draw_drill();
}

static void drill_before(void) {
  const Drill *d = &DRILLS[drill];
  me = fighter(0), foe = fighter(1);
  Pad *mine = &HSD_PadGameStatus[port];
  pad = &HSD_PadGameStatus[dummy_port(d->ai)];
  if (!d->ai) release();
  if (!me || !foe) return;
  static u32 last;  // our own: we take the D-pad away from the game, so the pad's own "pressed" would repeat
  u32 pressed = mine->held & ~last;
  last = mine->held;
  if (pressed & DOWN) {
    gm_801A4B60();
    return;
  }
  if (pressed & UP && has_option(1)) {
    option = has_option(option + 1) ? option + 1 : 0;
    restart_in = 1;
    redraw = 1;
  }
  if (pressed & LEFT) restart_in = 1;
  mine->pressed &= ~(UP | LEFT | RIGHT);  // no taunts
  mine->held &= ~(UP | LEFT | RIGHT);
  if (clock == 0) restart_in = 1;
  clock++;
  if (restart_in && d->reset) {
    if (restart_in > 1) restart_in--;
    else if (movable(me) && movable(foe)) {
      restart_in = 0;
      forget();
      d->reset();
      in_state = foe_in_state = 0;
      was = STATE(me), foe_was = STATE(foe);
    }
  }
  if (d->before) d->before();
}

static void drill_after(void) {
  const Drill *d = &DRILLS[drill];
  if (!me || !foe || !clock) return;
  in_state = STATE(me) == was ? in_state + 1 : 1;
  foe_in_state = STATE(foe) == foe_was ? foe_in_state + 1 : 1;
  d->after();
  was = STATE(me), foe_was = STATE(foe);
  if (redraw) redraw = 0, draw_drill();
}
static int entered(int state) { return STATE(me) == state && was != state; }

// ---- Technique

static void lcancel_after(void) {  // n0: airborne frames in the aerial, n1: waiting to see a late press
  int s = STATE(me), since = SINCE_SHIELD(me), aerial = between(s, S_AERIAL, S_AERIAL_END);
  if (n[1]) {
    n[1]++;
    if (since < n[1] - 1) BAD(T("LATE: %d after landing", "TARDE: %d despues de caer"), score.frames = n[1] - 1 - since), n[1] = 0;
    else if (n[1] > 15 || aerial) BAD("%s", T("YOU DID NOT PRESS L, R or Z", "NO HAS PULSADO L, R ni Z")), n[1] = 0;
  }
  if (between(s, S_AERIAL_LANDING, S_AERIAL_LANDING_END) && between(was, S_AERIAL, S_AERIAL_END)) {
    score.frames = since;
    if (since < 7) GOOD(T("GOOD: %d frames before landing", "BIEN: %d fotogramas antes del suelo"), since);
    else if (since <= n[0]) BAD(T("EARLY: %d before. The limit is 6", "PRONTO: %d antes. El maximo es 6"), since);
    else n[1] = 1;
  }
  n[0] = aerial ? n[0] + 1 : 0;
}

static void middle(void) { face_off(40, 0); }

static void shorthop_after(void) {  // n0: frames the button was held
  if (STATE(me) == S_JUMPSQUAT) n[0] = in_state;
  if (was == S_JUMPSQUAT && between(STATE(me), S_JUMP, S_JUMP_B)) {
    if (AT(me, 0x2340, int)) GOOD(T("SHORT HOP (%d frames to let go)", "SALTO CORTO (tienes %d fotogramas)"), n[0]);
    else BAD(T("FULL HOP: let go within %d frames", "SALTO LARGO: suelta antes de %d fotog."), n[0]);
  }
}

static void wavedash_after(void) {  // n0: airborne frames, n1: airdodge frame, n2: early press, n4: watching the slide
  static float from;
  int s = STATE(me);
  if (entered(S_JUMPSQUAT)) forget(), from = POS(me).x;
  if (s == S_JUMPSQUAT && SINCE_SHIELD(me) == 0) n[2] = in_state;
  if (was == S_JUMPSQUAT && s != S_JUMPSQUAT) n[0] = 1;
  else if (n[0]) n[0]++;
  if (!n[0]) return;
  if (s == S_AIRDODGE && !n[1]) n[1] = n[0];
  // The dodge may start and land within the same frame
  if (s == S_LANDING_SPECIAL && was != s) {
    if (!n[1]) n[1] = n[0];
    n[4] = 1;
  }
  if (n[4] && s != S_LANDING_SPECIAL) {
    int slide = (int)distance(POS(me).x, from);
    if (n[1] <= 1) GOOD(T("PERFECT. Slide: %d", "PERFECTO. Deslizas: %d"), slide);
    else if (n[1] <= 3) GOOD(T("GOOD: %d frames late. Slide: %d", "BIEN: %d fotog. tarde. Deslizas: %d"), n[1] - 1, slide);
    else BAD(T("LATE by %d frames. Slide: %d", "TARDE por %d fotogramas. Deslizas: %d"), n[1] - 1, slide);
    n[0] = 0;
  } else if (n[1] && n[0] > n[1] + 25) BAD("%s", T("TOO HIGH: aim lower, press sooner", "MUY ALTO: apunta mas abajo y antes")), n[0] = 0;
  else if (!n[1] && n[2] && n[0] > 12) BAD("%s", T("EARLY: L or R before leaving the ground", "PRONTO: L o R antes de despegar")), n[0] = 0;
  else if (n[0] > 40) n[0] = 0;
}

static void to_ledge(void) {
  int side = option == 1 ? -1 : 1;
  place(0, side * (STAGES[seen_stage].edge + 4), 6, -side, 0);
  place(1, -side * 30, 1, side, 0);
}
static void ledgedash_after(void) {  // n7: held the ledge, n0: left it, n1: landed, n2: frames since it became vulnerable
  int s = STATE(me);
  if (between(s, S_LEDGE, S_LEDGE_WAIT)) {
    int full = n[6] > LEDGE_SAFE(me) ? n[6] : LEDGE_SAFE(me);
    forget(), n[7] = 1;
    if (s == S_LEDGE_WAIT) LEDGE_SAFE(me) = n[6] = full;  // its time starts when you let go, so there is no hurry
  } else if (n[7] && !n[0]) n[0] = 1;
  if (!n[0]) return;
  n[0]++;
  n[2] = LEDGE_SAFE(me) > 0 ? 0 : n[2] + 1;
  if (between(s, S_LEDGE + 2, S_LEDGE_END)) {
    if (in_state == 1) SAY(GOLD, "%s", T("Let go of the ledge instead", "Sueltate del borde en vez de subir"));
    n[0] = n[7] = 0, restart_in = 90;
  } else if (n[1] && s != S_LANDING_SPECIAL && s != S_LANDING) {
    if (LEDGE_SAFE(me) > 0) GOOD(T("SAFE: %d frames to act (GALINT)", "SEGURO: %d fotog. para actuar (GALINT)"), score.frames = LEDGE_SAFE(me));
    else BAD(T("VULNERABLE for %d frames", "VULNERABLE %d fotogramas"), score.frames = n[2]);
    n[0] = n[7] = 0, restart_in = 50;
  } else if (s == S_LANDING_SPECIAL || s == S_LANDING) n[1] = 1;
  else if (POS(me).y < -45 || n[0] > 150) {
    if (POS(me).y < -45) BAD("%s", T("YOU FELL", "TE HAS CAIDO"));
    n[0] = n[7] = 0, restart_in = 1;
  }
}

static void stall_after(void) {  // n0: seen a ledge, n1: vulnerable frames since then, n6: a whole ledge grab's safety
  int s = STATE(me);
  if (entered(S_LEDGE)) {
    if (n[0]) {
      if (!n[1]) GOOD("%s", T("SAFE: never vulnerable", "SEGURO: nunca vulnerable"));
      else BAD(T("VULNERABLE for %d frames", "VULNERABLE %d fotogramas"), score.frames = n[1]);
    }
    n[0] = 1, n[1] = 0;
  } else if (n[0] && s != S_LEDGE && LEDGE_SAFE(me) <= 0) n[1]++;
  if (between(s, S_LEDGE, S_LEDGE_WAIT) && LEDGE_SAFE(me) > n[6]) n[6] = LEDGE_SAFE(me);
  if (s == S_LEDGE_WAIT && in_state > 20) LEDGE_SAFE(me) = n[6], n[1] = 0;  // resting: a fresh start when you let go
  if (!AIRBORNE(me) && !between(s, S_LEDGE, S_LEDGE_END)) n[0] = 0, restart_in = restart_in ? restart_in : 40;
  if (POS(me).y < -50) BAD("%s", T("YOU FELL", "TE HAS CAIDO")), n[0] = 0, restart_in = 1;
}

static void to_platform(void) {
  place(0, -38, 30, 1, 0);
  place(1, 30, 1, -1, 0);
}
static void shielddrop_after(void) {  // n0: shielding
  int s = STATE(me);
  if (between(s, S_GUARD_ON, S_GUARD)) n[0] = in_state;
  else if (n[0]) {
    int y = (int)(STICK(me)[1] * 100);
    if (s == S_DROP) GOOD(T("DROPPED (stick at %d)", "BAJAS (palanca en %d)"), y), restart_in = 40;
    else if (s == S_SPOTDODGE) BAD(T("SPOTDODGE: too low or too fast (%d)", "ESQUIVE: muy abajo o muy rapido (%d)"), y);
    else if (between(s, S_ROLL_F, S_ROLL_B)) BAD("%s", T("ROLL: too far to the side", "RODASTE: demasiado hacia un lado"));
    else if (s == S_JUMPSQUAT) BAD("%s", T("JUMP: you pushed up", "SALTO: empujaste hacia arriba"));
    n[0] = 0;
  }
  if (!AIRBORNE(me) && POS(me).y < 15 && !restart_in) restart_in = 60;
}

static void far_apart(void) { face_off(70, 0); }
static void powershield_before(void) {  // n0: time to the next shot
  if (STATE(foe) == S_WAIT && --n[0] < 0) {
    hold(BTN_B, 0, 0);
    n[0] = option == 1 ? 45 : 30 + HSD_Randi(60);
  }
  if (distance(POS(me).x, POS(foe).x) < 25 || POS(me).y < -20) restart_in = restart_in ? restart_in : 1;
  SHIELD(me) = 60;
}
static void powershield_after(void) {  // n1, n4: both percents before, n2: frames shielding, n3: shot on its way
  int s = STATE(me), mine = (int)PERCENT(me), its = (int)PERCENT(foe);
  if (foe_in_state == 1 && STATE(foe) == 342) n[3] = 1;
  if (n[3]) n[3]++;
  if (n[3] > 90) n[3] = 0;
  // Only a reflected laser can hurt the one who shot it
  if (n[3] && its > n[4]) GOOD("%s", T("POWERSHIELD: reflected", "POWERSHIELD: reflejado")), n[3] = 0;
  else if (n[3] && entered(S_GUARD_STUN)) BAD(T("EARLY by %d frames", "PRONTO por %d fotogramas"), score.frames = n[2] > 2 ? n[2] - 2 : 1), n[3] = 0;
  else if (n[3] && mine > n[1]) BAD("%s", T("HIT: too late, or no shield", "TE DA: tarde, o sin escudo")), n[3] = 0;
  n[1] = mine, n[4] = its;
  n[2] = between(s, S_GUARD_ON, S_GUARD) || s == S_GUARD_REFLECT ? n[2] + 1 : 0;
}

enum { SHINE = 360, SHINE_END = 369 };
static void multishine_after(void) {  // n0: in a chain, n1: frames airborne, n2: how late the jump was
  int s = STATE(me), shining = between(s, SHINE, SHINE_END), before = between(was, SHINE, SHINE_END);
  if (character != FOX && character != FALCO) {
    if (clock == 2) SAY(RED, "%s", T("Choose Fox or Falco for this one", "Elige a Fox o Falco para este"));
    return;
  }
  if (shining) n[3] = before && n[3] ? n[3] + 1 : 1;
  if (s == S_JUMPSQUAT && before) n[0] = 1, n[1] = 0, n[2] = n[3];
  if (was == S_JUMPSQUAT && s != S_JUMPSQUAT && n[0]) n[1] = 1;
  else if (n[1]) n[1]++;
  if (shining && !before && n[0] && n[1]) {
    int late = n[1] - 1;
    if (late <= 1) GOOD(T("SHINE. Jumped on frame %d, shine %d late", "SHINE. Salto en el fotog. %d, %d tarde"), n[2], late);
    else BAD(T("SHINE %d frames late", "SHINE %d fotogramas tarde"), late);
    n[0] = n[1] = 0;
  }
  if (n[1] > 30) n[0] = n[1] = 0;
}

// ---- Defense

static void next_to(void) {
  static const int PERCENTS[] = {60, 100, 140, 20};
  place(0, -59, 1, -1, PERCENTS[option]);  // near one end, so the hit sends you along the stage
  place(1, -70, 1, 1, 0);
}
static void smash_before(void) {  // n6: time to the next down smash
  if (restart_in || STATE(foe) != S_WAIT) return;
  if (++n[6] > 50 + (clock & 31)) hold(BTN_A, 0, -1), n[6] = 0, restart_in = 170;
}
static void sdi_after(void) {  // n0: in hitlag, n1: moves counted
  static Vec last;
  static float x, y;
  if (IN_HITLAG(me) && between(STATE(me), S_DAMAGE, S_DAMAGE_END)) {
    if (!n[0]) n[0] = 1, n[1] = 0, x = y = 0;
    else {
      float dx = POS(me).x - last.x, dy = POS(me).y - last.y;
      if (distance(dx, 0) + distance(dy, 0) > 2.5f) n[1]++, x += dx, y += dy;
    }
  } else if (n[0]) {
    n[0] = 0;
    if (n[1]) GOOD(T("SDI x%d: moved %d, %d", "SDI x%d: te mueves %d, %d"), score.frames = n[1], (int)x, (int)y);
    else BAD("%s", T("NO SDI: tap the stick during the freeze", "SIN SDI: golpea la palanca al recibir"));
  }
  last = POS(me);
}
static void tech_after(void) {  // n0: flying from a hit
  int s = STATE(me);
  if (between(s, S_DAMAGE, S_DAMAGE_END) || s == S_TUMBLE) n[0]++;
  else if (n[0]) {
    if (between(s, S_TECH, S_TECH_WALL_END)) GOOD("%s", s == S_TECH ? T("TECH in place", "TECH en el sitio") : s <= S_TECH_B ? T("TECH roll", "TECH rodando") : T("TECH on the wall", "TECH en la pared"));
    else if (between(s, S_DOWN, S_DOWN_END)) {
      int since = SINCE_SHIELD(me);
      if (since < 60 && since < n[0]) BAD(T("MISSED: pressed %d before. Limit 20", "FALLO: pulsaste %d antes. Maximo 20"), since);
      else BAD("%s", T("MISSED: press L or R before the ground", "FALLO: pulsa L o R antes del suelo"));
    }
    n[0] = 0;
  }
}

static void grab_before(void) {
  if (restart_in) return;
  if (STATE(foe) == S_WAIT && !between(STATE(me), S_GRABBED, S_GRABBED_END) && ++n[6] > 40) hold(BTN_Z, 0, 0), n[6] = 0, restart_in = 400;
}
static void mash_after(void) {  // n0: frames grabbed, n1: inputs
  static u32 stick;
  int s = STATE(me);
  if (between(s, S_GRABBED, S_GRABBED_END)) {
    n[0]++;
    u32 now = HSD_PadGameStatus[port].held & 0xF0000;
    if (now & ~stick) n[1]++;
    stick = now;
    for (u32 b = PRESSED(me) & 0xF60; b; b &= b - 1) n[1]++;
  } else if (n[0] > 5) {
    int fast = n[0] < 60 + (int)PERCENT(me);
    if (fast) GOOD(T("OUT in %d frames, %d inputs", "FUERA en %d fotog., %d pulsaciones"), n[0], n[1]);
    else BAD(T("SLOW: %d frames, %d inputs", "LENTO: %d fotog., %d pulsaciones"), n[0], n[1]);
    n[0] = n[1] = 0, restart_in = 60;
  }
}

static void oos_after(void) {  // n0: out of shield stun for this many frames
  int s = STATE(me);
  SHIELD(me) = 60;
  if (was == S_GUARD_STUN && s != S_GUARD_STUN) n[0] = 1;
  else if (n[0]) n[0]++;
  if (!n[0]) return;
  if (!between(s, S_GUARD_ON, S_GUARD_STUN)) {
    if (n[0] <= 4) GOOD(T("OUT %d frames after the hit", "SALES %d fotogramas tras el golpe"), n[0] - 1);
    else BAD(T("SLOW: %d frames after the hit", "LENTO: %d fotogramas tras el golpe"), n[0] - 1);
    n[0] = 0;
  } else if (n[0] > 60) BAD("%s", T("You stayed in shield", "Te has quedado en el escudo")), n[0] = 0;
}

// ---- Offense

static void combo_reset(void) {
  static const int PERCENTS[] = {0, 30, 60, 90};
  face_off(20, n[1] = PERCENTS[option]);
}
static void combo_before(void) {  // n5, n6: where it holds the stick after each hit
  if (IN_HITSTUN(foe) || IN_HITLAG(foe)) hold(0, n[5] - 1, n[6] - 1);
  else if (between(STATE(foe), S_FALL, S_TUMBLE) && n[0]) hold(BTN_X, 0, 0);  // and it jumps away as soon as it can
}
static void combo_after(void) {  // n0: hits, n1: percent, n2: percent at the start, n3: frames free
  int percent = (int)PERCENT(foe), stuck = IN_HITSTUN(foe) || IN_HITLAG(foe) || between(STATE(foe), S_GRABBED, S_GRABBED_END) || between(STATE(foe), 239, 243);
  if (percent > n[1]) {
    if (!n[0] || n[3]) n[0] = 1, n[2] = n[1];
    else if (clock - in_state != n[7]) n[0]++;  // one move that hits many times is one hit
    n[7] = clock - in_state;
    n[5] = HSD_Randi(3), n[6] = HSD_Randi(3), n[3] = 0;
    SAY(GOLD, T("Hits: %d, damage %d", "Golpes: %d, dano %d"), n[0], percent - n[2]);
  }
  n[1] = percent;
  if (!n[0]) return;
  if (stuck) return;
  if (++n[3] == 1) n[4] = 1;
  if (n[4] && n[3] >= 1) {
    if (n[0] >= 2) GOOD(T("COMBO: %d hits, damage %d", "COMBO: %d golpes, dano %d"), score.frames = n[0], percent - n[2]);
    else BAD("%s", T("ONE HIT: it got away", "UN GOLPE: se ha escapado"));
    n[4] = n[0] = 0, restart_in = 100;
  }
}

static int busy(char *f) {  // cannot start a new action yet
  int s = STATE(f);
  if (IN_HITLAG(f) || IN_HITSTUN(f)) return 1;
  return !(between(s, S_WAIT, S_FALL + 5) || between(s, S_SQUAT, S_LANDING - 1) || between(s, S_GUARD_ON, S_GUARD_OFF));
}
static void in_shield(void) { face_off(24, 0); }
static void pressure_before(void) {  // n6: frames its shield has been free
  int grab = option == 1 && n[6] > 1 && distance(POS(me).x, POS(foe).x) < 16 && !AIRBORNE(me);
  if (grab) hold(BTN_L | BTN_A, 0, 0), n[6] = 0;
  else hold(BTN_L, 0, 0), pad->nml[5] = pad->nml[4] = 1;
  SHIELD(foe) = 60;
}
static void pressure_after(void) {  // n0: hit its shield, n1: my free frame, n2: its free frame
  if (STATE(foe) == S_GUARD_STUN && foe_in_state == 1) n[0] = 1, n[1] = n[2] = 0;
  if (!n[0]) return;
  n[0]++;
  n[6] = STATE(foe) == S_GUARD ? n[6] + 1 : 0;
  if (!n[2] && STATE(foe) != S_GUARD_STUN) n[2] = n[0];
  if (!n[1] && !busy(me)) n[1] = n[0];
  if (n[1] && n[2]) {
    int ahead = n[2] - n[1];
    if (ahead >= -4) GOOD(T("ON SHIELD: %+d frames", "EN ESCUDO: %+d fotogramas"), score.frames = ahead);
    else BAD(T("UNSAFE: %+d frames", "INSEGURO: %+d fotogramas"), score.frames = ahead);
    n[0] = 0;
  }
}

static void techchase_reset(void) {
  place(0, -14, 1, 1, 0);
  place(1, 8, 22, -1, 60);
  ftCo_DamageFall_Enter(Player_GetEntity(1));
  n[5] = option ? option - 1 : HSD_Randi(3);  // 0 in place, 1 towards you, 2 away; the rest of the time it misses
  n[6] = option == 0 && HSD_Randi(4) == 0;
}
static void techchase_before(void) {
  int s = STATE(foe);
  float side = n[5] == 1 ? -1 : n[5] == 2 ? 1 : 0;
  if (POS(foe).x <= POS(me).x) side = -side;
  if (s == S_TUMBLE && !n[6]) hold(SPEED(foe).y < 0 && POS(foe).y < 12 && !(pad->last & BTN_L) ? BTN_L : 0, side, 0);
  if (s == S_DOWN + 1 || s == S_DOWN + 9) if (n[7]++ > 15) hold(side ? 0 : BTN_A, side, 0);
}
static void techchase_after(void) {  // n0: on the ground, n1: percent
  int s = STATE(foe), percent = (int)PERCENT(foe);
  if (s == S_TUMBLE) n[1] = percent;
  if (between(s, S_DOWN, S_TECH_WALL_END)) n[0]++;
  if (!n[0]) return;
  if (percent > n[1] || between(s, S_GRABBED, S_GRABBED_END)) GOOD(T("CAUGHT after %d frames", "PILLADO a los %d fotogramas"), score.frames = n[0]), n[0] = 0, restart_in = 90;
  else if (s == S_WAIT) BAD("%s", T("IT GOT UP: you were late", "SE HA LEVANTADO: llegas tarde")), n[0] = 0, restart_in = 50;
}

static void reaction_reset(void) {
  middle();
  n[0] = 90 + HSD_Randi(200);
}
static void reaction_before(void) {  // n0: time left, n1: frames since it moved
  if (n[0] && !--n[0]) n[1] = 1;
  if (n[1] && n[1] < 4) hold(BTN_X, 0, 0);
}
static void reaction_after(void) {
  int press = !!(PRESSED(me) & (BTN_A | BTN_B | BTN_X | BTN_Y | BTN_Z | BTN_L | BTN_R));
  if (press && n[0] && n[0] < 85) BAD("%s", T("TOO SOON: wait until it jumps", "MUY PRONTO: espera a que salte")), restart_in = 60, n[0] = 0;
  if (!n[1]) return;
  if (press) {
    int f = n[1] - 1;
    if (f <= 20) GOOD(T("%d frames (%d ms)", "%d fotogramas (%d ms)"), score.frames = f, f * 1000 / 60);
    else BAD(T("SLOW: %d frames (%d ms)", "LENTO: %d fotogramas (%d ms)"), score.frames = f, f * 1000 / 60);
    n[1] = 0, restart_in = 60;
  } else if (++n[1] > 90) BAD("%s", T("Press A when it jumps", "Pulsa A cuando salte")), n[1] = 0, restart_in = 1;
}

static void target_reset(void) {
  float edge = STAGES[seen_stage].edge - 25;
  place(1, HSD_Randi((int)(2 * edge)) - edge, 45 + HSD_Randi(35), HSD_Randi(2) ? 1 : -1, 0);
  if (clock < 5) place(0, 0, 1, 1, 0);
}
static void target_after(void) {
  if (n[0]) return;
  if (PERCENT(foe) > 0) GOOD(T("HIT it %d above the ground", "LE DAS a %d de altura"), score.frames = POS(foe).y > 0 ? (int)POS(foe).y : 0), n[0] = 1, restart_in = 45;
  else if (!AIRBORNE(foe) && !restart_in) BAD("%s", T("IT LANDED: hit it in the air", "HA CAIDO: dale en el aire")), n[0] = 1, restart_in = 20;
}

// ---- Lab

enum { TAPE = 60 * 20 };
static struct { u32 held; float x, y, cx, cy, l, r; } tape[TAPE];
static int recorded, tape_at;
static struct { Vec at; float facing; int percent; } saved[2];
static void lab_reset(void) {
  if (!saved[0].facing) middle();
  else for (int i = 0; i < 2; i++) place(i, saved[i].at.x, saved[i].at.y + 0.5f, saved[i].facing, saved[i].percent);
  tape_at = 0;
}
enum { STANDS, YOU_MOVE_IT, REPLAYS };
static void lab_before(void) {
  Pad *mine = &HSD_PadGameStatus[port];
  if (HSD_PadCopyStatus[port].pressed & RIGHT) {
    for (int i = 0; i < 2; i++) {
      char *f = i ? foe : me;
      saved[i].at = POS(f), saved[i].facing = FACING(f), saved[i].percent = (int)PERCENT(f);
    }
    SAY(GREEN, "%s", T("Position saved", "Posicion guardada"));
  }
  if (option == YOU_MOVE_IT) {
    if (tape_at == 0) recorded = 0;
    u32 last = pad->last;
    *pad = *mine;
    pad->last = last;
    pad->pressed = pad->held & ~last;
    *mine = (Pad){0};
    if (recorded < TAPE) {
      tape[recorded].held = pad->held;
      for (int k = 0; k < 6; k++) (&tape[recorded].x)[k] = pad->nml[k];
      recorded++;
    }
    tape_at++;
  } else if (option == REPLAYS && recorded) {
    if (tape_at >= recorded) {
      restart_in = 1;  // and again from the same place
      return;
    }
    int at = tape_at++;
    hold(tape[at].held, 0, 0);
    for (int k = 0; k < 6; k++) pad->nml[k] = (&tape[at].x)[k];
  }
}
static void lab_after(void) {
  if (clock % 6) return;  // easier to read, and drawing text is slow
  SAY(WHITE, "%d f%d  %d,%d / %d f%d  %d,%d (%d)", STATE(me), in_state, (int)POS(me).x, (int)POS(me).y, STATE(foe), foe_in_state,
      (int)POS(foe).x, (int)POS(foe).y, (int)PERCENT(foe));
}

// ---- Against the AI

static int gone(char *f) { return STATE(f) < 12; }
static void edgeguard_reset(void) {
  float edge = STAGES[seen_stage].edge, side = HSD_Randi(2) ? 1 : -1;
  n[3] = side * (edge + 28 + HSD_Randi(25)), n[4] = 20 - HSD_Randi(45);
  place(0, side * (edge - 30), 1, side, 0);
}
static void edgeguard_before(void) {  // n2: frames waiting, n3, n4: where
  // The AI acts on what it saw up to 24 frames ago: a shield from when it was on the stage would be an airdodge out here, and its death
  if (restart_in || n[0] || n[2] >= 24) return;
  if (!movable(foe)) n[2] = 24;  // you hit it already
  else n[2]++, release(), place(1, n[3], n[4], n[3] > 0 ? -1 : 1, 70);
}
static void edgeguard_after(void) {  // n0: over, n1: frames back on the stage
  if (n[0]) return;
  if (gone(foe)) GOOD("%s", T("IT DIED: good edgeguard", "HA MUERTO: buen edgeguard")), n[0] = 1, restart_in = 200;
  else if (gone(me)) BAD("%s", T("YOU DIED", "HAS MUERTO")), n[0] = 1, restart_in = 200;
  n[1] = !AIRBORNE(foe) && !between(STATE(foe), S_LEDGE, S_LEDGE_END) && !IN_HITSTUN(foe) ? n[1] + 1 : 0;
  if (n[1] > 30) BAD("%s", T("IT CAME BACK", "HA VUELTO")), n[0] = 1, restart_in = 40;
}
static void recover_reset(void) {
  float edge = STAGES[seen_stage].edge, side = HSD_Randi(2) ? 1 : -1;
  place(0, side * (edge + 28 + HSD_Randi(25)), 20 - HSD_Randi(45), -side, 70);
  place(1, side * (edge - 30), 1, side, 0);
}
static void recover_after(void) {
  if (n[0]) return;
  if (gone(me)) BAD("%s", T("YOU DIED", "HAS MUERTO")), n[0] = 1, restart_in = 200;
  else if (gone(foe)) GOOD("%s", T("YOU KILLED IT", "LO HAS MATADO")), n[0] = 1, restart_in = 200;
  n[1] = !AIRBORNE(me) && !between(STATE(me), S_LEDGE, S_LEDGE_END) && !IN_HITSTUN(me) ? n[1] + 1 : 0;
  if (n[1] > 30) GOOD("%s", T("YOU ARE BACK", "HAS VUELTO")), n[0] = 1, restart_in = 40;
}
static void neutral_reset(void) { face_off(80, 0); }
static void neutral_after(void) {
  if (n[0]) return;
  int mine = PERCENT(foe) > 0 || between(STATE(foe), S_GRABBED, S_GRABBED_END), its = PERCENT(me) > 0 || between(STATE(me), S_GRABBED, S_GRABBED_END);
  if (mine && its) SAY(GOLD, "%s", T("TRADE", "A LA VEZ"));
  else if (mine) GOOD(T("YOU HIT FIRST, in %d seconds", "GOLPEAS PRIMERO, en %d segundos"), n[1] / 60);
  else if (its) BAD("%s", T("IT HIT FIRST", "GOLPEA PRIMERO"));
  else if (gone(me)) BAD("%s", T("YOU DIED", "HAS MUERTO"));
  n[1]++;
  if (mine || its || gone(me)) n[0] = 1, restart_in = 60;
}
static void juggle_reset(void) {
  place(0, 0, 60, 1, 60);
  place(1, 12, 1, -1, 0);
}
static void juggle_after(void) {  // n1: frames on the ground and free
  if (n[0]) return;
  if (PERCENT(me) > 60.5f) BAD("%s", T("HIT before you landed", "TE DA antes de caer")), n[0] = 1, restart_in = 70;
  n[1] = !busy(me) && !AIRBORNE(me) ? n[1] + 1 : 0;
  if (!n[0] && n[1] > 20) GOOD("%s", T("LANDED SAFELY", "CAES A SALVO")), n[0] = 1, restart_in = 40;
}

// ---- Exercises of one character

static int caught(char *f) { return between(STATE(f), S_GRABBED, S_GRABBED_END + 4); }
static void chain_reset(void) {
  const Drill *d = &DRILLS[drill];
  plStale_ResetStaleMoveTableForPlayer(0);  // the damage must not depend on how many times you tried
  face_off(20, d->percents[option]);
  n[0] = !d->first, n[1] = d->percents[option];
}
static void chain_after(void) {  // n0: the first one landed, n1: percent, n2: percent before the second, n3: frames free, n4, n7: their attacks
  const Drill *d = &DRILLS[drill];
  int percent = (int)PERCENT(foe), s = STATE(foe), grabbed = caught(foe) && !between(foe_was, S_GRABBED, S_GRABBED_END + 4);
  int stuck = IN_HITSTUN(foe) || IN_HITLAG(foe) || caught(foe) || between(s, 239, 243) || s == S_DOWN || s == S_DOWN + 2 || s == S_DOWN + 8 || s == S_DOWN + 10;
  if (restart_in) return;
  if (percent > n[1] || grabbed) {
    int move = grabbed ? GRAB : LANDED(me);
    n[5] = HSD_Randi(3), n[6] = HSD_Randi(3);
    if (n[0] && move == d->then && ATTACK(me) != n[4]) {
      if (n[7] != ATTACK(me)) n[7] = ATTACK(me), n[2] = n[1];
      int damage = percent - n[2];
      if (n[3]) BAD(T("LATE: it was free for %d frames", "TARDE: llevaba %d fotogramas libre"), score.frames = n[3]), restart_in = 60;
      else if (damage >= d->least) GOOD(T("GOOD: %d damage", "BIEN: %d de dano"), score.frames = damage), restart_in = 90;
    } else if (move == d->first) {
      n[0] = 1, n[4] = ATTACK(me);
      SAY(GOLD, "%s", T("Now the second one", "Ahora el segundo"));
    } else if (!n[0] && !grabbed && move != PUMMEL) SAY(GOLD, "%s", T("That was another move", "Ese era otro golpe")), restart_in = 60;
    n[3] = 0;
  }
  n[1] = percent;
  if (restart_in) return;
  if (n[7] && ATTACK(me) != n[7]) BAD(T("WEAK HIT: %d damage. It can do %d", "GOLPE FLOJO: %d de dano. Puede hacer %d"), score.frames = percent - n[2], d->least), restart_in = 60;
  else if (n[0] && d->first && !stuck && ++n[3] > 12) BAD("%s", T("IT GOT AWAY", "SE HA ESCAPADO")), restart_in = 40;
}

static void punish_reset(void) { face_off(5, 0); }
static void punish_before(void) {  // n6: time to its next down tilt, which leaves you close enough to answer
  if (restart_in || STATE(foe) != S_WAIT) return;
  if (++n[6] > 50 + (clock & 31)) hold(BTN_A, 0, -.5f), n[6] = 0, restart_in = 170;
}
static void punish_after(void) {  // n0: frames since its hit on your shield ended, n1: percent, n2: frames it has been free
  int percent = (int)PERCENT(foe);
  SHIELD(me) = 60;
  if (was == S_GUARD_STUN && STATE(me) != S_GUARD_STUN) n[0] = 1, n[2] = 0;
  else if (n[0]) n[0]++;
  if (n[0] && percent > n[1]) {
    if (LANDED(me) != DRILLS[drill].then) BAD("%s", T("That was another move", "Ese era otro golpe"));
    else if (n[2]) BAD(T("LATE: it was free for %d frames", "TARDE: llevaba %d fotogramas libre"), score.frames = n[2]);
    else GOOD(T("PUNISHED in %d frames", "CASTIGADO en %d fotogramas"), score.frames = n[0] - 1);
    n[0] = 0;
  } else if (n[0] && STATE(foe) == S_WAIT && ++n[2] > 20) BAD("%s", T("TOO LATE: it could act again", "TARDE: ya podia moverse")), n[0] = 0;
  n[1] = percent;
}

static void floatcancel_after(void) {  // n0: airborne frames
  int s = STATE(me);
  n[0] = AIRBORNE(me) ? n[0] + 1 : 0;
  if (between(was, 344, 348) && s == S_LANDING) GOOD("%s", T("FLOAT CANCEL: no landing lag", "FLOAT CANCEL: caes sin retardo"));
  else if (between(was, S_AERIAL, S_AERIAL_END) && between(s, S_LANDING, S_AERIAL_LANDING_END)) BAD("%s", T("Attack BEFORE you let go of the float", "Ataca ANTES de soltar el float"));
  else if (between(was, 341, 343) && s == S_LANDING) SAY(GOLD, "%s", T("Attack while you float", "Ataca mientras flotas"));
}

static void djc_after(void) {  // n0: frames since the second jump, n1: when the aerial started
  int s = STATE(me);
  if (between(s, S_JUMP + 2, S_JUMP + 3) && !between(was, S_JUMP + 2, S_JUMP + 3)) n[0] = 1, n[1] = 0;
  else if (n[0]) n[0]++;
  if (!n[0]) return;
  if (!n[1] && between(s, S_AERIAL, S_AERIAL_END)) n[1] = n[0] - 1;
  if (!AIRBORNE(me)) {
    if (!n[1]) SAY(GOLD, "%s", T("Attack as soon as you jump again", "Ataca nada mas saltar otra vez"));
    else if (n[1] <= 6) GOOD(T("CANCELLED on frame %d, landed on %d", "CANCELADO en el fotog. %d, caes en el %d"), n[1], score.frames = n[0] - 1);
    else BAD(T("LATE: attacked on frame %d. Limit 6", "TARDE: atacas en el fotog. %d. Maximo 6"), score.frames = n[1]);
    n[0] = 0;
  }
}

enum { JAB3 = 46, RAPID = 47 };
static void close_to(void) { face_off(14, 0); }
static void gentleman_after(void) {  // n0: in the third jab
  int s = STATE(me);
  // The rapid jab comes out if A went up or down four times; while a hit freezes you it does not count
  if (entered(RAPID)) BAD(T("RAPID JAB: %d ups and downs of A. Limit 3", "RAFAGA: %d cambios de A. Maximo 3"), score.frames = AT(me, 0x1A54, int)), n[0] = 0, restart_in = 90;
  else if (s == JAB3) n[0] = 1;
  else if (n[0]) GOOD("%s", "GENTLEMAN"), n[0] = 0, restart_in = 60;
}

enum { LASER_HEIGHT = 5 };  // measured in the game against Fox
static void laser_after(void) {  // n0: shots in this jump, n1: animation frame, n2: height of the last one, n3: in the air, n4: short hop
  int s = STATE(me), fox = character == FOX, frame = (int)ANIMATION(me), fires = fox ? 5 : 8;
  if (was == S_JUMPSQUAT && s != S_JUMPSQUAT) forget(), n[3] = 1, n[4] = AT(me, 0x2340, int);
  if (!n[3]) return;
  if (s == 345 && was == 345 && n[1] < fires && frame >= fires) n[0]++, n[2] = (int)POS(me).y;
  n[1] = frame;
  if (AIRBORNE(me)) return;
  n[3] = 0;
  if (!n[0]) SAY(GOLD, "%s", T("No laser came out: shoot sooner", "No ha salido el laser: dispara antes"));
  else if (!n[4]) BAD("%s", T("FULL HOP: let go of jump sooner", "SALTO LARGO: suelta antes el salto"));
  else if (fox && n[0] < 2) BAD("%s", T("ONE LASER: shoot as soon as you jump", "UN LASER: dispara nada mas saltar"));
  else if (fox) GOOD("%s", T("DOUBLE LASER", "LASER DOBLE"));
  else if (n[2] <= LASER_HEIGHT) GOOD(T("LOW LASER, at height %d", "LASER BAJO, a %d de altura"), score.frames = n[2]);
  else BAD(T("TOO HIGH: %d. It goes over them above %d", "MUY ALTO: %d. Con mas de %d pasa por encima"), score.frames = n[2], LASER_HEIGHT);
}

enum { MISSILE_FIRES = 15 };
static void missile_after(void) {  // n0: frames in the missile
  int s = STATE(me);
  if (between(s, 351, 352)) {
    n[0]++;
    return;
  }
  if (!n[0]) return;
  int late = n[0] - MISSILE_FIRES;
  if (s != S_LANDING) SAY(GOLD, "%s", T("Fire it closer to the ground", "Disparalo mas cerca del suelo"));
  else if (late < 0) BAD(T("TOO SOON: landed %d frames before it fired", "PRONTO: caes %d fotogramas antes de salir"), score.frames = -late);
  else if (late <= 8) GOOD(T("CANCELLED: landed %d frames after firing", "CANCELADO: caes %d fotog. tras disparar"), score.frames = late);
  else BAD(T("LATE: landed %d frames after firing", "TARDE: caes %d fotogramas tras disparar"), score.frames = late);
  n[0] = 0;
}

static char *nana(void) {
  char *gobj = Player_GetEntityAtIndex(0, 1);
  return gobj ? AT(gobj, 0x2C, char *) : 0;
}
static int acting(int s) { return between(s, 44, 69) || between(s, S_GRAB, S_GRAB + 10) || s > 340; }
static void desync_after(void) {  // n0: frames doing different things, n1: already said
  char *other = nana();
  if (!other) return;
  int a = STATE(me), b = STATE(other);
  if (acting(a) && acting(b) && a != b) {
    if (++n[0] == 10) GOOD("%s", T("DESYNCED: each one does its own thing", "DESINCRONIZADOS: cada uno a lo suyo"));
  } else if (!acting(a) && !acting(b)) n[0] = 0;
}

static void wobble_reset(void) { face_off(16, 40); }
static void wobble_before(void) {  // it tries to get out
  if (between(STATE(foe), S_GRABBED, S_GRABBED_END) && clock % 12 < 6) hold(0, clock % 24 < 12 ? 1 : -1, 0);
}
static void wobble_after(void) {  // n0: hits while it is held, n1: percent, n2: frames since it was held
  int percent = (int)PERCENT(foe), held = between(STATE(foe), S_GRABBED, S_GRABBED_END);
  if (held && percent > n[1]) SAY(GOLD, T("%d of 10 hits", "%d de 10 golpes"), ++n[0]);
  n[1] = percent;
  if (n[0] >= 10) GOOD("%s", T("WOBBLE: it cannot get out", "WOBBLE: ya no puede salir")), n[0] = 0, restart_in = 40;
  else if (!held && n[0] && !restart_in) BAD(T("IT GOT OUT after %d hits", "SE HA SOLTADO tras %d golpes"), score.frames = n[0]), n[0] = 0, restart_in = 60;
}

#define BOTH(x) {x, x}
#define CHAIN(who, en, es, first, then, least, rival, name, ...) \
  {{en, es}, {"Against " name ". It must not get free", "Contra " name ". Que no quede libre"}, rival, -1, 0, chain_reset, combo_before, chain_after, {}, who + 1, first, then, least, {__VA_ARGS__}}
#define SWEET(who, en, es, help, ayuda, then, least) \
  {{en, es}, {help, ayuda}, -1, -1, 0, chain_reset, 0, chain_after, {}, who + 1, ANY, then, least, {0, 40, 80, 120}}
#define PUNISH(who, en, es, then) \
  {{en, es}, {"Block Fox, then punish him at once", "Cubrete de Fox y castigalo enseguida"}, FOX, FD, 0, punish_reset, punish_before, punish_after, {}, who + 1, ANY, then, 0, {}}
static const Drill DRILLS[] = {
  {BOTH("L-cancel"), {"Do an aerial, press L, R or Z to land", "Haz un aereo y pulsa L, R o Z al caer"}, -1, -1, 0, middle, 0, lcancel_after},
  {{"Short hop", "Salto corto"}, {"Jump and let go at once", "Salta y suelta enseguida"}, -1, -1, 0, middle, 0, shorthop_after},
  {BOTH("Wavedash"), {"Jump, then L or R down and to the side", "Salta y pulsa L o R abajo y a un lado"}, -1, -1, 0, middle, 0, wavedash_after},
  {BOTH("Ledgedash"), {"Drop, jump and airdodge onto the stage", "Sueltate, salta y airdodge al escenario"}, -1, -1, 0, to_ledge, 0, ledgedash_after, {{"right ledge", "borde derecho"}, {"left ledge", "borde izquierdo"}}},
  {{"Ledge stall", "Ledge stall"}, {"Regrab the ledge without a gap", "Vuelve al borde sin ser vulnerable"}, -1, -1, 0, to_ledge, 0, stall_after, {{"right ledge", "borde derecho"}, {"left ledge", "borde izquierdo"}}},
  {BOTH("Shield drop"), {"Drop through the platform from shield", "Baja de la plataforma desde el escudo"}, -1, BATTLEFIELD, 0, to_platform, 0, shielddrop_after},
  {BOTH("Powershield"), {"Shield the laser just as it arrives", "Escudo justo cuando llega el laser"}, FALCO, FD, 0, far_apart, powershield_before, powershield_after, {{"random rhythm", "ritmo al azar"}, {"steady rhythm", "ritmo fijo"}}},
  {BOTH("Multishine"), {"Shine, jump, shine, again and again", "Shine, salto, shine, sin parar"}, -1, -1, 0, middle, 0, multishine_after},
  {BOTH("SDI"), {"Tap the stick when you are hit", "Golpea la palanca cuando te den"}, -1, FD, 0, next_to, smash_before, sdi_after, {{"60 damage", "60 de dano"}, {"100 damage", "100 de dano"}, {"140 damage", "140 de dano"}, {"20 damage", "20 de dano"}}},
  {{"Tech", "Tech"}, {"Press L or R just before the ground", "Pulsa L o R justo antes del suelo"}, -1, FD, 0, next_to, smash_before, tech_after, {{"60 damage", "60 de dano"}, {"100 damage", "100 de dano"}, {"140 damage", "140 de dano"}, {"20 damage", "20 de dano"}}},
  {{"Escape grabs", "Salir de agarres"}, {"Mash buttons and the stick", "Aporrea botones y palanca"}, -1, FD, 0, next_to, grab_before, mash_after, {{"60 damage", "60 de dano"}, {"100 damage", "100 de dano"}, {"140 damage", "140 de dano"}, {"20 damage", "20 de dano"}}},
  {{"Out of shield", "Salir del escudo"}, {"Block the hit, then act at once", "Bloquea el golpe y actua enseguida"}, -1, FD, 0, next_to, smash_before, oos_after, {{"60 damage", "60 de dano"}, {"100 damage", "100 de dano"}, {"140 damage", "140 de dano"}, {"20 damage", "20 de dano"}}},
  {BOTH("Combos"), {"Hit it again before it can move", "Vuelve a darle antes de que se mueva"}, -1, -1, 0, combo_reset, combo_before, combo_after, {{"0 damage", "0 de dano"}, {"30 damage", "30 de dano"}, {"60 damage", "60 de dano"}, {"90 damage", "90 de dano"}}},
  {{"Shield pressure", "Presion al escudo"}, {"Hit the shield and be ready first", "Golpea el escudo y queda libre antes"}, -1, -1, 0, in_shield, pressure_before, pressure_after, {{"it only blocks", "solo se cubre"}, {"it grabs if it can", "te agarra si puede"}}},
  {BOTH("Tech chase"), {"Catch it before it gets up", "Pillalo antes de que se levante"}, -1, FD, 0, techchase_reset, techchase_before, techchase_after, {{"anything", "cualquier cosa"}, {"tech in place", "tech en el sitio"}, {"tech towards you", "tech hacia ti"}, {"tech away", "tech lejos de ti"}}},
  {{"Reaction", "Reaccion"}, {"Press A as soon as it jumps", "Pulsa A en cuanto salte"}, -1, -1, 0, reaction_reset, reaction_before, reaction_after},
  {{"Flying target", "Blanco volador"}, {"Hit it before it lands", "Dale antes de que toque el suelo"}, -1, -1, 0, target_reset, 0, target_after},
  {{"Free lab", "Laboratorio"}, {"D-pad right saves the position", "Cruceta derecha guarda la posicion"}, -1, -1, 0, lab_reset, lab_before, lab_after, {{"rival stands still", "rival quieto"}, {"you move the rival (records)", "mueves al rival (graba)"}, {"rival repeats it", "el rival lo repite"}}},
  {{"AI: edgeguard", "IA: edgeguard"}, {"Do not let the AI come back", "No dejes volver a la IA"}, -1, -1, 1, edgeguard_reset, edgeguard_before, edgeguard_after},
  {{"AI: recover", "IA: volver al escenario"}, {"Get back on the stage", "Vuelve al escenario"}, -1, -1, 1, recover_reset, 0, recover_after},
  {{"AI: first hit", "IA: primer golpe"}, {"Win the first hit", "Gana el primer golpe"}, -1, -1, 1, neutral_reset, 0, neutral_after},
  {{"AI: landing", "IA: aterrizar"}, {"Land without being hit", "Cae sin que te den"}, -1, -1, 1, juggle_reset, 0, juggle_after},
  // One character's
  CHAIN(FOX, "Up throw > up air", "Lanzar arriba > up air", UTHROW, UAIR, 13, MARTH, "Marth", 40, 60, 80, 100),
  CHAIN(FOX, "Waveshine > up smash", "Waveshine > up smash", DOWN_B, USMASH, 15, MARTH, "Marth", 20, 50, 80, 100),
  CHAIN(FOX, "Dair > shine", "Dair > shine", DAIR, DOWN_B, 0, FOX, "Fox", 0, 20, 40, 60),
  {{"Double laser", "Laser doble"}, {"Two lasers in one short hop", "Dos laseres en un salto corto"}, -1, -1, 0, far_apart, 0, laser_after, .who = FOX + 1},
  CHAIN(FALCO, "Pillar: dair > shine", "Pilar: dair > shine", DAIR, DOWN_B, 0, FOX, "Fox", 0, 20, 40, 60),
  CHAIN(FALCO, "Pillar: shine > dair", "Pilar: shine > dair", DOWN_B, DAIR, 0, FOX, "Fox", 0, 20, 40, 60),
  {{"Short hop laser", "Laser en salto corto"}, {"Short hop, laser, and land", "Salto corto, laser y al suelo"}, -1, -1, 0, far_apart, 0, laser_after, .who = FALCO + 1},
  CHAIN(MARTH, "Chain grab", "Chain grab", UTHROW, GRAB, 0, FOX, "Fox", 0, 5, 10, 30),
  CHAIN(MARTH, "Up throw > up air", "Lanzar arriba > up air", UTHROW, UAIR, 0, FOX, "Fox", 40, 60, 80, 100),
  SWEET(MARTH, "Tipper", "Tipper", "Hit with the very tip of the f-smash", "Dale con la punta del f-smash", FSMASH, 20),
  CHAIN(SHEIK, "Chain grab", "Chain grab", DTHROW, GRAB, 0, SHEIK, "Sheik", 0, 20, 40, 60),
  CHAIN(SHEIK, "Down throw > fair", "Lanzar abajo > fair", DTHROW, FAIR, 0, MARTH, "Marth", 60, 70, 80, 100),
  CHAIN(PUFF, "Up throw > Rest", "Lanzar arriba > Rest", UTHROW, DOWN_B, 20, FOX, "Fox", 0, 15, 30, 40),
  CHAIN(PUFF, "Up air > Rest", "Up air > Rest", UAIR, DOWN_B, 20, FOX, "Fox", 20, 40, 60, 70),
  CHAIN(PUFF, "Down throw > fair", "Lanzar abajo > fair", DTHROW, FAIR, 0, FOX, "Fox", 40, 60, 80, 100),
  {{"Float cancel", "Float cancel"}, {"Float low, attack, then let go", "Flota bajo, ataca y luego suelta"}, -1, -1, 0, middle, 0, floatcancel_after, .who = PEACH + 1},
  CHAIN(PEACH, "Up throw > down smash", "Lanzar arriba > down smash", UTHROW, DSMASH, 0, FOX, "Fox", 0, 20, 40, 50),
  CHAIN(PEACH, "Down tilt > nair", "Down tilt > nair", DTILT, NAIR, 0, FOX, "Fox", 60, 70, 80, 100),
  CHAIN(FALCON, "Stomp > knee", "Pisoton > rodillazo", DAIR, FAIR, 18, FOX, "Fox", 55, 60, 70, 80),
  SWEET(FALCON, "Knee", "Rodillazo", "Hit with the strong part of the fair", "Dale con la parte fuerte del fair", FAIR, 18),
  {{"Gentleman", "Gentleman"}, {"Three jabs on him, each A held longer", "Tres jabs al rival, manteniendo mas la A"}, -1, -1, 0, close_to, 0, gentleman_after, .who = FALCON + 1},
  {{"Desync", "Desync"}, {"Make each climber do its own thing", "Que cada uno haga una cosa distinta"}, -1, -1, 0, middle, 0, desync_after, .who = CLIMBERS + 1},
  {{"Wobbling", "Wobbling"}, {"Grab, then hit in rhythm with both", "Agarra y golpea a ritmo con los dos"}, -1, -1, 0, wobble_reset, wobble_before, wobble_after, .who = CLIMBERS + 1},
  CHAIN(CLIMBERS, "Up throw > dair", "Lanzar arriba > dair", UTHROW, DAIR, 0, FOX, "Fox", 0, 20, 40, 60),
  CHAIN(PIKACHU, "Up throw > up smash", "Lanzar arriba > up smash", UTHROW, USMASH, 0, FOX, "Fox", 0, 20, 40, 60),
  CHAIN(PIKACHU, "Up throw > up air", "Lanzar arriba > up air", UTHROW, UAIR, 0, FOX, "Fox", 40, 60, 80, 100),
  {{"Double jump cancel", "Cancelar doble salto"}, {"Jump twice and attack at once", "Salta dos veces y ataca enseguida"}, -1, -1, 0, middle, 0, djc_after, .who = YOSHI + 1},
  CHAIN(YOSHI, "Down throw > up air", "Lanzar abajo > up air", DTHROW, UAIR, 0, FOX, "Fox", 0, 20, 40, 60),
  CHAIN(YOSHI, "Fair > nair", "Fair > nair", FAIR, NAIR, 0, FOX, "Fox", 60, 70, 80, 100),
  PUNISH(SAMUS, "Up B out of shield", "B arriba desde el escudo", UP_B),
  {{"Missile cancel", "Cancelar misil"}, {"Side B in the air just before landing", "B lateral en el aire casi al caer"}, -1, -1, 0, far_apart, 0, missile_after, .who = SAMUS + 1},
  CHAIN(SAMUS, "Up throw > up air", "Lanzar arriba > up air", UTHROW, UAIR, 0, FOX, "Fox", 0, 20, 40, 60),
  CHAIN(LUIGI, "Up throw > dair", "Lanzar arriba > dair", UTHROW, DAIR, 0, FOX, "Fox", 40, 60, 80, 100),
  CHAIN(LUIGI, "Up throw > bair", "Lanzar arriba > bair", UTHROW, BAIR, 0, FOX, "Fox", 40, 60, 80, 100),
  SWEET(LUIGI, "Strong up B", "B arriba fuerte", "Do it touching him", "Hazlo pegado al rival", UP_B, 25),
  CHAIN(DOC, "Down throw > up air", "Lanzar abajo > up air", DTHROW, UAIR, 0, MARTH, "Marth", 0, 20, 40, 60),
  CHAIN(DOC, "Up throw > fair", "Lanzar arriba > fair", UTHROW, FAIR, 0, FOX, "Fox", 75, 80, 90, 100),
  CHAIN(GANON, "Chain grab", "Chain grab", DTHROW, GRAB, 0, FOX, "Fox", 20, 40, 50, 60),
  CHAIN(GANON, "Down throw > f-tilt", "Lanzar abajo > f-tilt", DTHROW, FTILT, 0, FOX, "Fox", 40, 60, 80, 100),
  CHAIN(MARIO, "Up throw > up smash", "Lanzar arriba > up smash", UTHROW, USMASH, 0, FOX, "Fox", 0, 20, 40, 60),
  CHAIN(MARIO, "Up throw > up air", "Lanzar arriba > up air", UTHROW, UAIR, 0, FOX, "Fox", 40, 60, 80, 100),
  CHAIN(DK, "Cargo up throw > up air", "Cargar y lanzar > up air", CARGO_UP, UAIR, 0, FOX, "Fox", 0, 20, 40, 60),
  CHAIN(DK, "Cargo up throw > bair", "Cargar y lanzar > bair", CARGO_UP, BAIR, 0, FOX, "Fox", 0, 20, 40, 60),
  PUNISH(LINK, "Up B out of shield", "B arriba desde el escudo", UP_B),
  CHAIN(LINK, "Up throw > up tilt", "Lanzar arriba > up tilt", UTHROW, UTILT, 0, FOX, "Fox", 20, 30, 40, 60),
  CHAIN(LINK, "Up throw > up air", "Lanzar arriba > up air", UTHROW, UAIR, 0, FOX, "Fox", 60, 70, 80, 100),
  CHAIN(YLINK, "Up throw > up air", "Lanzar arriba > up air", UTHROW, UAIR, 0, FOX, "Fox", 75, 80, 90, 100),
  CHAIN(YLINK, "Up tilt > nair", "Up tilt > nair", UTILT, NAIR, 0, FOX, "Fox", 60, 70, 80, 100),
  {{"Double jump cancel", "Cancelar doble salto"}, {"Jump twice and attack at once", "Salta dos veces y ataca enseguida"}, -1, -1, 0, middle, 0, djc_after, .who = NESS + 1},
  CHAIN(NESS, "Up throw > up air", "Lanzar arriba > up air", UTHROW, UAIR, 0, FOX, "Fox", 0, 20, 40, 60),
  CHAIN(NESS, "Dair > fair", "Dair > fair", DAIR, FAIR, 0, FOX, "Fox", 60, 70, 80, 100),
  PUNISH(BOWSER, "Fortress out of shield", "B arriba desde el escudo", UP_B),
  CHAIN(KIRBY, "Up tilt > up tilt", "Up tilt > up tilt", UTILT, UTILT, 0, FOX, "Fox", 40, 50, 60, 80),
  CHAIN(KIRBY, "Up tilt > bair", "Up tilt > bair", UTILT, BAIR, 0, FOX, "Fox", 60, 70, 80, 100),
  {{"Double jump cancel", "Cancelar doble salto"}, {"Jump twice and attack at once", "Salta dos veces y ataca enseguida"}, -1, -1, 0, middle, 0, djc_after, .who = MEWTWO + 1},
  CHAIN(MEWTWO, "Up throw > up air", "Lanzar arriba > up air", UTHROW, UAIR, 0, FOX, "Fox", 0, 10, 20, 40),
  CHAIN(MEWTWO, "Down tilt > fair", "Down tilt > fair", DTILT, FAIR, 0, FOX, "Fox", 60, 70, 80, 100),
  SWEET(ZELDA, "Lightning kick", "Patada relampago", "Hit with the tip of the foot (fair)", "Dale con la punta del pie (fair)", FAIR, 20),
  CHAIN(ZELDA, "Up throw > fair", "Lanzar arriba > fair", UTHROW, FAIR, 0, FOX, "Fox", 20, 30, 40, 60),
  CHAIN(ZELDA, "Up throw > up B", "Lanzar arriba > B arriba", UTHROW, UP_B, 0, FOX, "Fox", 0, 20, 40, 60),
  CHAIN(PICHU, "Up throw > nair", "Lanzar arriba > nair", UTHROW, NAIR, 0, FOX, "Fox", 20, 40, 60, 80),
  CHAIN(PICHU, "Up throw > f-smash", "Lanzar arriba > f-smash", UTHROW, FSMASH, 0, FOX, "Fox", 40, 60, 80, 100),
  CHAIN(GAW, "Up throw > up air", "Lanzar arriba > up air", UTHROW, UAIR, 0, FOX, "Fox", 0, 20, 40, 60),
  CHAIN(GAW, "Down throw > up smash", "Lanzar abajo > up smash", DTHROW, USMASH, 0, FOX, "Fox", 60, 70, 80, 100),
  CHAIN(ROY, "Down tilt > f-smash", "Down tilt > f-smash", DTILT, FSMASH, 0, FOX, "Fox", 0, 10, 20, 40),
  CHAIN(ROY, "Down tilt > fair", "Down tilt > fair", DTILT, FAIR, 0, FOX, "Fox", 40, 60, 80, 100)};
_Static_assert(COUNT(DRILLS) <= DRILLS_MAX, "mail.best is too short");
