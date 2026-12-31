#pragma once
#include "types.h"

#define INSIDE(block, what) ((block) + (u32)__builtin_offsetof(inside, what))

enum {
  INSIDE_MAGIC = 0x50414D84,
  INSIDE_ROOM = 512 << 10,
  INSIDE_RING = 1 << 20,
  INSIDE_SETTINGS = 512
};

enum { MAP_W = 640, MAP_H = 384, MAP_RATE = 15 };
enum { ONE_BYTES = 5, OWN_SCREEN_BYTES = 71, SCREEN_BYTES = 119, NO_SOCKET = -1 };

enum {
  LIB_EVENT = 0x1D88,
  LIB_ASKS = 0x7594,
  LIB_ANSWERS = 0x78E0,
  LIB_SETUP_CALLER = 0x8080,
  LIB_ADD_STREAM = 0xBEF0,
  LIB_KEY_NEW = 0xC248,
  LIB_SEND_COMMAND = 0xE470,
  LIB_SETUP_FROM = 0x1622C,
  LIB_KEY_OLD = 0x18580,
  LIB_RELEASE = 0x1C5E4,
  LIB_LIST_TYPE = 0x1C614,
  LIB_LIST_NEW = 0x1C6D0,
  LIB_LIST_COUNT = 0x1C720,
  LIB_LIST_ADD = 0x1C768,
  LIB_DATA_NEW = 0x1C79C,
  LIB_DATA_BYTES = 0x1C840,
  LIB_DATA_AT = 0x1C868,
  LIB_DICT_TYPE = 0x1CA5C,
  LIB_DICT_NEW = 0x1CA60,
  LIB_DICT_GET = 0x1CAD4,
  LIB_DICT_SET = 0x1CAF8,
  LIB_TEXT_NEW = 0x1CCA4,
  LIB_TEXT_LENGTH = 0x1CD68,
  LIB_LIST_TYPED = 0x25D54,
  LIB_DICT_NUMBER = 0x26118,
  LIB_DICT_TYPED = 0x26160,
  LIB_DICT_SET_NUMBER = 0x2762C,
  LIB_AES_RUN = 0x2A864,
  LIB_AES_END = 0x2AA70,
  LIB_AES_BEGIN = 0x2ADD0,
  LIB_CHACHA_BEGIN = 0x2C264,
  LIB_CHACHA_ALSO = 0x2C878,
  LIB_CHACHA_RUN = 0x2C920,
  LIB_CHACHA_END = 0x2CAF0,
  LIB_LISTEN = 0x543E4,
  LIB_BUTTON = 0x72F44,
  LIB_COPY = 0x74540,
  LIB_REQUEST_UI = 0x74D38,
  LIB_SETUP = 0x74E2C,
  LIB_STOP = 0x774C8,
  LIB_SESSION = 0x7956C,
  LIB_START = 0x7A0A0,
  LIB_ASKED = 0x7F410,
  LIB_LIST_VALUES = 0x82E68,
  LIB_DICT_KEYS = 0x82E90,
  LIB_DICT_VALUES = 0x82EA8,
  LIB_OWN_SCREEN = 0x9F458,
  LIB_YES = 0xA1630,
  LIB_CLIENT = 0xA2838,
  LIB_LEFT = 0xA2FFC
};

enum { HOOK_INFO, HOOK_SESSION, HOOK_SETUP, HOOK_REPORT, HOOK_READER, HOOK_BUTTON, HOOK_AGAIN, HOOK_TAP, HOOK_CAMERA, HOOKS };

enum {
  DO_CREATE_THREAD,
  DO_WAIT,
  DO_CLOSE,
  DO_TICKS,
  DO_READ,
  DO_WRITE,
  DO_SLEEP,
  DO_CREATE_MUTEX,
  DO_LAST_ERROR,
  DO_ACCEPT,
  DO_RECV,
  DO_CLOSE_SOCKET,
  DO_IOCTL,
  DO_SELECT,
  DOES
};

enum {
  AGAIN_NO,
  AGAIN_ASKED,
  AGAIN_ENDING,
  AGAIN_PAUSE,
  AGAIN_COVERED,
  AGAIN_BEGUN,
  AGAIN_REFUSED,
  AGAIN_GONE
};

enum { AGAIN_ASKED_MS = 1000 };
enum { ICON_SIDE = 120, ICON_ROOM = 8192, CAMERA_STEPS = 4 };
enum { CLIENT_SESSION = 4, CLIENT_SETTINGS = 0x3C, CLIENT_ENDED = 0x50, CLIENT_STATE = 0x68, CLIENT_RUNS = 2 };

typedef struct { u32 infos, came, ended; } inside_counters;
typedef struct { u32 call, with, hold; } camera_step;

typedef struct {
  u32 magic, input, lib;
  volatile u32 pinch, on, key_wanted, placed;
  volatile u32 area[2], size[2], scale[2];
  volatile inside_counters is;
  volatile u32 put, start, settings_bytes;
  u8 *room, *ring;
  u8 settings[INSIDE_SETTINGS];

  u32 thunk[HOOKS][4];
  u32 does[DOES];
  u8 screen[SCREEN_BYTES + 1];
  char id[40], url[96];
  char initial_url[12], enabled_features[16], alt_screen[12], view_areas[12], initial_view_area[16];
  char safe_area[12], origin_x[16], origin_y[16], show_ui[8];
  wchar_t app[20];

  volatile u32 client_session;
  u32 fingers, second, last[2];
  struct { u8 number, down; u16 x, y; } report[2];
  u32 session, thread, port, sealed;
  volatile u32 again, again_at, again_client, full_session;
  volatile u32 tapping, taps, tried, answered, works;
  volatile u32 listener, conn;
  u32 aes[16], chacha[72], head[32];
  u8 key[32], iv[16], nonce[8];
  camera_step step[CAMERA_STEPS + 1];
  char image_data[12], prerendered[12], label[8];
  u32 icon_bytes;
  u8 icon[ICON_ROOM];
} inside;

void inside_begin(void);
void inside_info(void);
void inside_session(void);
void inside_setup(void);
void inside_report(void);
u32 inside_reader(inside *p);
void inside_button(void);
u32 inside_again(inside *p);
void inside_tap(void);
u32 inside_camera(inside *p);
void inside_end(void);
