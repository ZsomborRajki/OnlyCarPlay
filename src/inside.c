#include "dipo.h"
#include "inside.h"

#pragma clang diagnostic ignored "-Wdeprecated-non-prototype"

#define PLACE(name) (p->lib + LIB_##name)
#define KEY(name) (p->lib + KEY_##name)
#define LIB(name, ...) (((u32 (*)())PLACE(name))(__VA_ARGS__))
#define DO(name, ...) (((u32 (*)())p->does[DO_##name])(__VA_ARGS__))
#define WORD(at) (*(volatile u32 *)(at))
#define FIONBIO 0x8004667Eu
#define BARRIER() __asm__ volatile("dmb ish" ::: "memory")

#define HOOK(name) \
  static u32 name##_body(inside *p, u32 *r); \
  __attribute__((naked)) void name(void) \
  { \
    __asm__("push {r0-r11, lr}\n mov r4, sp\n bic r5, r4, #7\n mov sp, r5\n mov r1, r4\n mov r0, r12\n" \
            "bl " #name "_body\n mov sp, r4\n mov r12, r0\n cbz r0, 1f\n pop {r0-r11, lr}\n bx r12\n" \
            "1: pop {r0-r11, pc}\n"); \
  } \
  __attribute__((used)) static u32 name##_body(inside *p, u32 *r)

enum {
  KEY_TYPE = 0x7E14C,
  KEY_HID_DESCRIPTOR = 0x7E384,
  KEY_UUID = 0x7E39C,
  KEY_HID_DEVICES = 0x7E44C,
  KEY_DISPLAYS = 0x7E460,
  KEY_STREAMS = 0x7E8F8,
  KEY_FEATURES = 0x7EC34,
  KEY_PARAMS = 0x7F38C,
  KEY_OEM_ICON_VISIBLE = 0x7F474,
  KEY_OEM_ICON_LABEL = 0x7F48C,
  KEY_OEM_ICONS = 0x7F4A4,
  KEY_EXTENDED_FEATURES = 0x7F5CC,
  KEY_STREAM_CONNECTION_ID = 0x7FC48,
  KEY_URL = 0x80BFC,
  KEY_FORCE_KEY_FRAME = 0x811AC,
  KEY_DATA_PORT = 0x81A98,
  KEY_HEIGHT_PIXELS = 0x81FF4,
  KEY_WIDTH_PIXELS = 0x8200C,
  KEY_HEIGHT_PHYSICAL = 0x82020,
  KEY_WIDTH_PHYSICAL = 0x82038,
  KEY_MAX_FPS = 0x82050
};

enum { CLIENT_SCREEN = 0x30, SCREEN_REPORT = 0x3C, SCREEN_SESSION = 0x40 };
enum { SHOWN_OWNER = 0x1C, SHOWN_WORD = 0x58 };
enum { SESSION_REQUEST_UI = 0x3C, SESSION_SETUP = 0x48, SESSION_FAMILY = 0x94, SESSION_KEY = 0x11C, SESSION_PAIRED = 0x310 };
enum { INPUT_THREAD = 8, THREAD_TOUCHES = 0x100 };
enum { KEPT_LR = 12, KEPT_STACK = 13 };
enum { FINGERS_UNKNOWN, FINGERS_ONE, FINGERS_TWO };
enum { SEALED_AES = 1, SEALED_CHACHA };
enum { PICTURE, SETTINGS };

enum {
  MAP_STREAM = 111,
  REPORT_EVENT = 2,
  UTF8 = 0x08000100,
  THIS_PROCESS = 0x42,
  READER_STACK = 32768,
  RECEIVE_BUFFER = -176 * 1024,
  OLD_MS = 150
};

enum { NO_MEANING = 4, PHONE_AWAITED = 2, SETTINGS_SIZES = 0x60, FULL_MM = 153, STOCK_MM = 86 };
enum { ALREADY_THERE = 183, NOT_YET = 258 };
enum { ENDS_MS = 25000, PAUSE_MS = 3500, COVERED_MS = 30000, CAMERA_MS = 4000, TAP_MS = 30000 };

typedef struct { u32 finger, time, down, x, y; } touch;

#pragma code_seg(".text$in_a")
__attribute__((naked, used)) void inside_begin(void) { __asm__("bx lr"); }
#pragma code_seg(".text$in_z")
__attribute__((naked, used)) void inside_end(void) { __asm__("bx lr"); }
#pragma code_seg(".text$in_m")

static u32 text(inside *p, const char *s)
{
  return LIB(TEXT_NEW, 0, s, UTF8);
}

static u32 dictionary(inside *p)
{
  return LIB(DICT_NEW, 0, 0, PLACE(DICT_KEYS), PLACE(DICT_VALUES));
}

static u32 list(inside *p)
{
  return LIB(LIST_NEW, 0, 0, PLACE(LIST_VALUES));
}

static u32 list_in(inside *p, u32 dict, u32 key)
{
  return LIB(DICT_TYPED, dict, key, LIB(LIST_TYPE), 0);
}

static u32 dictionary_in(inside *p, u32 from, u32 i)
{
  return LIB(LIST_TYPED, from, i, LIB(DICT_TYPE), 0);
}

static void set(inside *p, u32 dict, u32 key, u32 value)
{
  if (key && value) LIB(DICT_SET, dict, key, value);
  LIB(RELEASE, value);
}

static void add(inside *p, u32 to, u32 value)
{
  if (value) LIB(LIST_ADD, to, value);
  LIB(RELEASE, value);
}

static void set_number(inside *p, u32 dict, u32 key, u32 value)
{
  if (key) LIB(DICT_SET_NUMBER, dict, key, value, 0);
}

static void name_number(inside *p, u32 dict, const char *name, u32 value)
{
  u32 key = text(p, name);
  set_number(p, dict, key, value);
  LIB(RELEASE, key);
}

static void name_value(inside *p, u32 dict, const char *name, u32 value)
{
  u32 key = text(p, name);
  set(p, dict, key, value);
  LIB(RELEASE, key);
}

static u32 area(inside *p, u32 x, u32 y, u32 w, u32 h)
{
  u32 is = dictionary(p);
  name_number(p, is, p->origin_x, x);
  name_number(p, is, p->origin_y, y);
  set_number(p, is, KEY(WIDTH_PIXELS), w);
  set_number(p, is, KEY(HEIGHT_PIXELS), h);
  return is;
}

static void features(inside *p, u32 dict, u32 key)
{
  if (!key || LIB(DICT_GET, dict, key)) return;
  u32 both = list(p);
  add(p, both, text(p, p->alt_screen));
  add(p, both, text(p, p->view_areas));
  set(p, dict, key, both);
}

static void second_screen(inside *p, u32 answer)
{
  u32 screens = list_in(p, answer, KEY(DISPLAYS)), screen, whole, areas;
  if (!screens) return;
  screen = dictionary(p);
  areas = list(p);
  whole = area(p, 0, 0, MAP_W, MAP_H);
  name_value(p, whole, p->safe_area, area(p, 96, 16, 448, 352));
  add(p, areas, whole);
  set_number(p, screen, KEY(TYPE), MAP_STREAM);
  set_number(p, screen, KEY(FEATURES), 0);
  set_number(p, screen, KEY(MAX_FPS), MAP_RATE);
  set_number(p, screen, KEY(WIDTH_PIXELS), MAP_W);
  set_number(p, screen, KEY(HEIGHT_PIXELS), MAP_H);
  set_number(p, screen, KEY(WIDTH_PHYSICAL), 115);
  set_number(p, screen, KEY(HEIGHT_PHYSICAL), 69);
  set(p, screen, KEY(UUID), text(p, p->id));
  name_value(p, screen, p->initial_url, text(p, p->url));
  name_value(p, screen, p->view_areas, areas);
  name_number(p, screen, p->initial_view_area, 0);
  add(p, screens, screen);
  features(p, answer, KEY(EXTENDED_FEATURES));
  p->is.infos++;
}

static void camera_icon(inside *p, u32 answer)
{
  u32 icons = list(p), icon = dictionary(p), yes = WORD(PLACE(YES));
  name_value(p, icon, p->image_data, LIB(DATA_NEW, 0, p->icon, p->icon_bytes));
  set_number(p, icon, KEY(WIDTH_PIXELS), ICON_SIDE);
  set_number(p, icon, KEY(HEIGHT_PIXELS), ICON_SIDE);
  name_value(p, icon, p->prerendered, yes);
  add(p, icons, icon);
  set(p, answer, KEY(OEM_ICONS), icons);
  set(p, answer, KEY(OEM_ICON_LABEL), text(p, p->label));
  set(p, answer, KEY(OEM_ICON_VISIBLE), yes);
}

static int is_own_screen(inside *p, u32 data)
{
  const volatile u8 *is = (const volatile u8 *)LIB(DATA_AT, data), *own = (const volatile u8 *)PLACE(OWN_SCREEN);
  u32 same = 0;
  if (LIB(DATA_BYTES, data) != OWN_SCREEN_BYTES) return 0;
  while (same < OWN_SCREEN_BYTES && is[same] == own[same]) same++;
  return same == OWN_SCREEN_BYTES;
}

static int describe_fingers(inside *p, u32 answer)
{
  u32 devices = list_in(p, answer, KEY(HID_DEVICES));
  for (u32 i = 0, n = LIB(LIST_COUNT, devices); i < n; i++) {
    u32 device = dictionary_in(p, devices, i), ours;
    if (!is_own_screen(p, LIB(DICT_GET, device, KEY(HID_DESCRIPTOR)))) continue;
    ours = LIB(DATA_NEW, 0, p->screen, SCREEN_BYTES);
    set(p, device, KEY(HID_DESCRIPTOR), ours);
    return ours && LIB(DICT_GET, device, KEY(HID_DESCRIPTOR)) == ours;
  }
  return 0;
}

static void two_fingers(inside *p, u32 session, u32 answer)
{
  u32 client = WORD(PLACE(CLIENT)), screen = client ? WORD(client + CLIENT_SCREEN) : 0, ours = (u32)p->thunk[HOOK_REPORT];
  if (!screen || !session || session != p->client_session || WORD(screen + SCREEN_SESSION) != session ||
      p->fingers == FINGERS_ONE) return;
  u32 now = WORD(screen + SCREEN_REPORT), wanted = p->pinch || p->fingers == FINGERS_TWO;
  p->fingers = wanted && (now == PLACE(EVENT) || now == ours) && describe_fingers(p, answer) ? FINGERS_TWO : FINGERS_ONE;
  BARRIER();
  if (p->fingers == FINGERS_TWO) WORD(screen + SCREEN_REPORT) = ours;
}

HOOK(inside_info)
{
  enum { ANSWER = 1, FROM = 8, CONNECTION = 89, CALLER = 94 };
  const u32 *kept = r + KEPT_STACK + 0x58 / 4;
  if (r[1] == PLACE(ASKED) && kept[FROM] == PLACE(ASKS)) {
    if (kept[CALLER] == PLACE(ANSWERS)) two_fingers(p, WORD(kept[CONNECTION] + 8), kept[ANSWER]);
    if (p->on) second_screen(p, kept[ANSWER]);
    if (p->step[0].call) camera_icon(p, kept[ANSWER]);
  }
  return PLACE(COPY);
}

static int look(inside *p, u32 at, void *to, u32 n)
{
  u32 got;
  return DO(READ, THIS_PROCESS, at, to, n, &got);
}

static int second_finger(inside *p, touch *is)
{
  enum { PASSED, FIRST = 2, END, KEPT_BYTES = 64 * sizeof(touch) };
  u32 input, thread, touches[4], n;
  touch last[4], *t;
  if (!look(p, p->input, &input, 4) || !look(p, input + INPUT_THREAD, &thread, 4) ||
      !look(p, thread + THREAD_TOUCHES, touches, sizeof touches)) return 0;
  n = touches[END] - touches[FIRST];
  if (n > KEPT_BYTES) return 0;
  if (n > sizeof last) n = sizeof last;
  if (!look(p, touches[END] - n, last, n)) return 0;
  for (t = last + n / sizeof *t; t-- > last;) {
    if (t->finger == touches[PASSED] || (p->second && t->finger != p->second)) continue;
    *is = *t;
    return (u8)t->down && (u16)(DO(TICKS) - t->time) < OLD_MS;
  }
  return 0;
}

static int in_picture(inside *p, const touch *t)
{
  u32 placed = p->placed;
  BARRIER();
  u32 x = t->x - p->area[0], y = t->y - p->area[1], inside_it = x <= p->size[0] && y <= p->size[1];
  u32 to_x = x * p->scale[0] >> 16, to_y = y * p->scale[1] >> 16;
  BARRIER();
  if (!placed || !p->placed || !inside_it) return 0;
  p->second = t->finger;
  p->last[0] = to_x;
  p->last[1] = to_y;
  return 1;
}

HOOK(inside_report)
{
  const u8 *one = (const u8 *)r[3];
  u32 *bytes = r + KEPT_STACK, session = r[KEPT_STACK + 1], down, both = 0;
  touch t;
  if (r[1] != REPORT_EVENT || r[2] || *bytes != ONE_BYTES || session != p->client_session || p->fingers != FINGERS_TWO)
    return PLACE(EVENT);
  down = one[0] & 1;
  if (down && second_finger(p, &t)) both = in_picture(p, &t);
  else p->second = 0;
  p->report[0].number = 0;
  p->report[0].down = down;
  p->report[0].x = one[1] | one[2] << 8;
  p->report[0].y = one[3] | one[4] << 8;
  p->report[1].number = 1;
  p->report[1].down = both;
  p->report[1].x = p->last[0];
  p->report[1].y = p->last[1];
  r[3] = (u32)p->report;
  *bytes = sizeof p->report;
  return PLACE(EVENT);
}

HOOK(inside_session)
{
  LIB(SESSION, r[0], r[1], r[2], r[3]);
  p->client_session = r[1];
  p->fingers = FINGERS_UNKNOWN;
  p->second = 0;
  if (p->room && WORD(r[1] + SESSION_SETUP) == PLACE(SETUP)) WORD(r[1] + SESSION_SETUP) = (u32)p->thunk[HOOK_SETUP];
  if (p->step[0].call && WORD(r[1] + SESSION_REQUEST_UI) == PLACE(REQUEST_UI)) WORD(r[1] + SESSION_REQUEST_UI) = (u32)p->thunk[HOOK_TAP];
  return 0;
}

static void say(inside *p, u32 what, const char *url)
{
  u32 command = dictionary(p), about = dictionary(p);
  set(p, command, KEY(TYPE), what);
  set(p, about, KEY(UUID), text(p, p->id));
  if (url) set(p, about, KEY(URL), text(p, url));
  set(p, command, KEY(PARAMS), about);
  LIB(SEND_COMMAND, p->session, command, 0, 0);
  LIB(RELEASE, command);
}

static int receive(inside *p, void *to, u32 n)
{
  for (u8 *at = to; n;) {
    int got = DO(RECV, p->conn, at, n, 0);
    if (got <= 0) return 0;
    at += got;
    n -= got;
  }
  return 1;
}

static int next(inside *p)
{
  for (;;) {
    u32 sockets[2] = { 1, p->conn }, time[2] = { 0, 200000 };
    if (p->key_wanted) {
      p->key_wanted = 0;
      say(p, KEY(FORCE_KEY_FRAME), 0);
    }
    if (DO(SELECT, 0, sockets, 0, 0, time)) return receive(p, p->head, sizeof p->head);
  }
}

static int unseal(inside *p, u32 *bytes)
{
  u32 n = *bytes - 16, done;
  int error = 0;
  if (p->sealed == SEALED_AES) return !LIB(AES_RUN, p->aes, p->room, *bytes, p->room);
  if (*bytes < 16) return 0;
  LIB(CHACHA_BEGIN, p->chacha, p->key, p->nonce);
  LIB(CHACHA_ALSO, p->chacha, p->head, sizeof p->head);
  done = LIB(CHACHA_RUN, p->chacha, p->room, n, p->room);
  done += LIB(CHACHA_END, p->chacha, p->room + done, p->room + n, &error);
  for (int i = 0; i < 8 && !++p->nonce[i]; i++) ;
  *bytes = n;
  return !error && done == n;
}

static void into_ring(inside *p, u32 at, const u32 *from, u32 n)
{
  for (; (int)n > 0; n -= 4, at += 4) WORD(p->ring + (at & (INSIDE_RING - 1))) = *from++;
}

static void keep(inside *p, u32 n)
{
  p->settings_bytes = 0;
  BARRIER();
  for (u32 i = 0; i < n; i++) p->settings[i] = p->room[i];
  BARRIER();
  p->settings_bytes = n;
}

static int close_socket(inside *p, volatile u32 *from)
{
  u32 is = __atomic_exchange_n(from, (u32)NO_SOCKET, __ATOMIC_ACQ_REL);
  if (is != (u32)NO_SOCKET) DO(CLOSE_SOCKET, is);
  return is != (u32)NO_SOCKET;
}

u32 inside_reader(inside *p)
{
  u32 no = 0, shown = 0;
  DO(IOCTL, p->listener, FIONBIO, &no);
  p->conn = DO(ACCEPT, p->listener, 0, 0);
  if (!close_socket(p, &p->listener)) close_socket(p, &p->conn);
  if (p->conn == (u32)NO_SOCKET) return 0;
  DO(IOCTL, p->conn, FIONBIO, &no);
  p->start = p->put;
  p->is.came++;
  while (next(p)) {
    u32 record[2] = { p->head[0], (u8)p->head[1] }, at = p->put;
    if (record[0] > INSIDE_ROOM - 4 || !receive(p, p->room, record[0])) break;
    if (record[1] == PICTURE) {
      if (!unseal(p, record)) break;
      if (!shown++) say(p, text(p, p->show_ui), p->url);
    } else if (record[1] == SETTINGS && record[0] - 1 < INSIDE_SETTINGS) keep(p, record[0]);
    else continue;
    into_ring(p, at, record, sizeof record);
    into_ring(p, at + sizeof record, (const u32 *)p->room, record[0]);
    BARRIER();
    p->put = at + sizeof record + ((record[0] + 3) & ~3u);
  }
  close_socket(p, &p->conn);
  p->is.ended++;
  return 0;
}

static int still_reading(inside *p)
{
  if (!p->thread) return 0;
  close_socket(p, &p->listener);
  close_socket(p, &p->conn);
  if (DO(WAIT, p->thread, 2000)) return 1;
  DO(CLOSE, p->thread);
  p->thread = 0;
  return 0;
}

static int open_stream(inside *p, u32 session, u32 stream)
{
  u64 id = ((u64 (*)())PLACE(DICT_NUMBER))(stream, KEY(STREAM_CONNECTION_ID), 0);
  if (!id || still_reading(p)) return 0;
  if (p->sealed == SEALED_AES) LIB(AES_END, p->aes);
  p->sealed = 0;
  if (WORD(session + SESSION_PAIRED)) {
    for (int i = 0; i < 8; i++) p->nonce[i] = 0;
    if (LIB(KEY_NEW, session, (u32)id, (u32)(id >> 32), 0, 0, sizeof p->key, p->key)) return 0;
    p->sealed = SEALED_CHACHA;
  } else {
    LIB(KEY_OLD, session + SESSION_KEY, 16, (u32)id, (u32)(id >> 32), p->key, p->iv);
    if (LIB(AES_BEGIN, p->aes, p->key, p->iv)) return 0;
    p->sealed = SEALED_AES;
  }
  p->conn = p->listener = NO_SOCKET;
  p->key_wanted = 0;
  p->session = session;
  if (LIB(LISTEN, *(volatile u16 *)(session + SESSION_FAMILY), 1, 6, 0, &p->port, RECEIVE_BUFFER, &p->listener)) return 0;
  p->thread = DO(CREATE_THREAD, 0, READER_STACK, p->thunk[HOOK_READER], p, 0, 0);
  if (p->thread) return 1;
  close_socket(p, &p->listener);
  return 0;
}

HOOK(inside_setup)
{
  enum { REQUEST = 9, CALLER = 8, ANSWER = 13 };
  const u32 *kept = r + KEPT_STACK + 0x8C / 4;
  u32 answer = kept[ANSWER], streams;
  if (r[KEPT_LR] != PLACE(SETUP_FROM) || kept[CALLER] != PLACE(SETUP_CALLER) || !p->on || !answer) return PLACE(SETUP);
  streams = list_in(p, r[REQUEST], KEY(STREAMS));
  if (!streams) {
    u32 key = text(p, p->enabled_features);
    features(p, answer, key);
    LIB(RELEASE, key);
  }
  for (u32 i = 0, n = LIB(LIST_COUNT, streams); i < n; i++) {
    u32 stream = dictionary_in(p, streams, i), port;
    if (LIB(DICT_NUMBER, stream, KEY(TYPE), 0) != MAP_STREAM || !open_stream(p, r[0], stream)) continue;
    port = dictionary(p);
    set_number(p, port, KEY(TYPE), MAP_STREAM);
    set_number(p, port, KEY(DATA_PORT), p->port);
    LIB(ADD_STREAM, answer, port);
    LIB(RELEASE, port);
  }
  return PLACE(SETUP);
}

static u32 value(inside *p, u32 at, u32 otherwise)
{
  u32 is;
  return look(p, at, &is, sizeof is) ? is : otherwise;
}

static int is_covered(inside *p)
{
  u32 said = value(p, DIPO_STATUS, SAID_OTHER);
  return said != SAID_MEDIA && said != SAID_CARPLAY && said != SAID_OTHER;
}

static int phone_waits(inside *p)
{
  return value(p, DIPO_CLIENT, 0) == p->again_client && value(p, DIPO_SESSION, 0) == PHONE_AWAITED && !value(p, DIPO_AWAY, 1) &&
         !WORD(PLACE(CLIENT)) && !value(p, p->again_client + CLIENT_STATE, 1);
}

static void fit_size(inside *p)
{
  u32 app = DO(CREATE_MUTEX, 0, 0, p->app), alone = app && DO(LAST_ERROR) != ALREADY_THERE, done, is[4];
  u32 sizes = value(p, p->again_client + CLIENT_SETTINGS, 0) + SETTINGS_SIZES;
  if (app) DO(CLOSE, app);
  if (!alone || !look(p, sizes, is, sizeof is) || is[1] != FULL_H || is[3] != FULL_MM) return;
  is[1] = STOCK_H;
  is[3] = STOCK_MM;
  DO(WRITE, THIS_PROCESS, sizes, is, sizeof is, &done);
}

u32 inside_again(inside *p)
{
  DO(WAIT, value(p, p->again_client + CLIENT_ENDED, 0), ENDS_MS);
  p->again = AGAIN_PAUSE;
  DO(SLEEP, PAUSE_MS);
  if (is_covered(p)) p->again = AGAIN_COVERED;
  for (u32 t = DO(TICKS); is_covered(p) && DO(TICKS) - t < COVERED_MS;) DO(SLEEP, 100);
  if (!phone_waits(p)) return p->again = AGAIN_GONE;
  fit_size(p);
  p->again = AGAIN_BEGUN;
  return LIB(START, p->again_client);
}

HOOK(inside_button)
{
  u32 client = r[0], said, thread;
  if (p->again != AGAIN_ASKED || r[1] != NO_MEANING || r[2] || DO(TICKS) - p->again_at >= AGAIN_ASKED_MS) return PLACE(BUTTON);
  said = value(p, DIPO_STATUS, SAID_CAMERA);
  p->again_client = client;
  p->again = (said == SAID_MEDIA || said == SAID_OTHER) && WORD(PLACE(CLIENT)) == client && value(p, client + CLIENT_STATE, 0) == CLIENT_RUNS &&
             DO(WAIT, value(p, client + CLIENT_ENDED, 0), 0) == NOT_YET ? AGAIN_ENDING : AGAIN_REFUSED;
  if (p->again == AGAIN_REFUSED) return PLACE(BUTTON);
  thread = DO(CREATE_THREAD, 0, READER_STACK, p->thunk[HOOK_AGAIN], p, 0, 0);
  if (!thread) {
    p->again = AGAIN_REFUSED;
    return PLACE(BUTTON);
  }
  DO(CLOSE, thread);
  r[0] = LIB(STOP, client);
  return 0;
}

static u32 shown(inside *p, u32 what)
{
  return value(p, value(p, DIPO_SCREEN, 0) + what, SAID_OTHER);
}

u32 inside_camera(inside *p)
{
  u32 mine = p->tapping, first = p->works, i = first;
  do {
    const camera_step *step = p->step + i;
    u32 (*call)() = (u32 (*)())step->call, t;
    if (shown(p, SHOWN_OWNER) != OWNER_PHONE) break;
    p->tried = step->with;
    p->answered = call(step->with);
    if (step->hold) {
      DO(SLEEP, step->hold);
      call(0);
    }
    for (t = DO(TICKS); shown(p, SHOWN_OWNER) == OWNER_PHONE && DO(TICKS) - t < CAMERA_MS;) DO(SLEEP, 50);
    if (shown(p, SHOWN_OWNER) != OWNER_PHONE && shown(p, SHOWN_WORD) == SAID_CAMERA) p->works = i;
    else if (!step->hold) call(0);
    if (!p->step[++i].call) i = 0;
  } while (i != first && DO(TICKS) - mine < TAP_MS);
  p->tried = 0;
  BARRIER();
  if (p->tapping == mine) p->tapping = 0;
  return 0;
}

HOOK(inside_tap)
{
  u32 now = DO(TICKS) | 1, was = p->tapping;
  p->taps++;
  if (LIB(TEXT_LENGTH, r[1])) return PLACE(REQUEST_UI);
  if (was && now - was < TAP_MS) return 0;
  p->tapping = now;
  u32 thread = DO(CREATE_THREAD, 0, 0, p->thunk[HOOK_CAMERA], p, 0, 0);
  if (thread) DO(CLOSE, thread);
  else p->tapping = 0;
  return 0;
}
