// The few game functions and data layouts ChristmasRest uses (Melee NTSC 1.02). Addresses come from the symbol map.
typedef unsigned char u8; typedef signed char s8; typedef unsigned short u16; typedef short s16; typedef unsigned int u32;
typedef struct { u8 r, g, b, a; } Color;
typedef struct DevText DevText;
typedef struct Mode { u8 preloaded, kind; void (*load)(void), (*unload)(void), (*init)(void); struct State *states; } Mode;
typedef struct Scene { u8 kind; void (*frame)(void), (*enter)(void *), (*exit)(void *); void *unused; } Scene;
typedef struct State { u8 id, preload; u16 flags; void (*enter)(struct State *), (*exit)(struct State *);
                       u8 scene; void *enter_data, *exit_data; } State;
typedef struct { u32 held, last, pressed, repeat, release; int count; s8 x, y, cx, cy; u8 l, r, a, b; float nml[8]; u8 dir; s8 err; } Pad;
typedef struct { u8 flags[6], x6, x7, teams, x9, xA; s8 items, sd; u8 xD; u16 stage; u32 time; u8 pad[0x24];
                 void (*unpause)(int), (*pause)(int); int (*pauser)(void);
                 void (*match_start)(void), (*frame_start)(void), (*frame_end)(void), (*match_end)(u8); u8 pad2[0xC]; } Rules;
typedef struct { s8 kind; u8 slot; s8 stocks; u8 color, port, pad[7], flags, pad2, cpu_kind, cpu_level; u16 damage[4]; float ratios[3]; } Player;
typedef struct { Rules rules; Player players[6]; } Match;
_Static_assert(sizeof(Pad) == 0x44 && sizeof(Rules) == 0x60 && sizeof(Player) == 0x24 && sizeof(State) == 0x18, "layout");

enum { MODE_MENU = 1, MODE_VS = 2, MODE_DEBUG = 6, SCENE_VS = 2, SCENE_DEBUG = 7 };
enum { LEFT = 1, RIGHT = 2, DOWN = 4, UP = 8, BTN_Z = 0x10, BTN_R = 0x20, BTN_L = 0x40, BTN_A = 0x100, BTN_B = 0x200, BTN_X = 0x400, BTN_Y = 0x800, BTN_START = 0x1000,
       STICK_UP = 0x10000, STICK_DOWN = 0x20000, STICK_LEFT = 0x40000, STICK_RIGHT = 0x80000 };
enum { AERIAL_FIRST = 65, AERIAL_LAST = 69, LANDING_FIRST = 70, LANDING_LAST = 74 };

typedef struct { float x, y, z; } Vec;
typedef struct { int second, minute, hour, day, month, year, weekday, yearday, ms, us; } CalendarTime;  // month starts at 0

extern Pad HSD_PadCopyStatus[4];  // read by menus
extern Pad HSD_PadGameStatus[4];  // read by the fighters
extern u8 gmVsMelee_VsExitInfo[];
void gm_801A4510(void);  // the game's main loop
void gm_801A4B60(void);  // ends the current scene
Mode *gm_GetAllGameModes(void);
Scene *gm_GetAllGameScenes(void);
void gm_ChangeGameModeAfterCurrentScene(int mode);
void gm_SetupRulesDefaults(Rules *);
void gm_SetupAllPlayerDefaults(Player *);
void gm_LoadAnnouncer(void);
void *Player_GetEntity(int slot);
void *Player_GetEntityAtIndex(int slot, int which);  // 1: the other Ice Climber
void plStale_ResetStaleMoveTableForPlayer(int slot);
void lbAudioAx_80024030(int sound);  // 0 back, 1 accept, 2 move
void *DevText_GetGObj(void);
DevText *DevText_Create(int id, int x, int y, int w, int h, void *buffer);
void DevText_Show(void *gobj, DevText *);
long long OSGetTime(void);
void OSTicksToCalendarTime(long long ticks, CalendarTime *);
void DevText_HideCursor(DevText *);
void DevText_SetScale(DevText *, float, float);
void DevText_SetBGColor(DevText *, Color);
void DevText_SetTextColor(DevText *, Color);
void DevText_StoreColorIndex(DevText *, int);
void DevText_SetCursorXY(DevText *, int, int);
void DevText_Erase(DevText *);
void DevText_Printf(DevText *, const char *, ...);
int sprintf(char *, const char *, ...);
int HSD_Randi(int max);
void ftCo_Fall_Enter(void *gobj);
void ftCo_DamageFall_Enter(void *gobj);  // tumble
void ftCommon_SetAirborne(void *fighter);
void ftLib_SetPercent(void *gobj, int);
void Player_SetHUDDamage(int slot, int);
void mpColl_SetAllPositions(void *coll, Vec *);
