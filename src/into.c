#include "app.h"
#include "dipo.h"
#include "inside.h"
#include "into.h"

enum {
  SERVER_COPY = 0x1C,
  SERVER_SESSION = 0x24,
  MAGIC_1_5 = 0x50414D81,
  ON_1_5 = 16,
  MAGIC_1_4 = 0x50414D39,
  PLACED_1_4 = 884,
  MAILBOX_1_3 = 0x50494E43
};

static const u32 LOAD_IP = 0xE59FC000, LOAD_PC = 0xE59FF000;
static const u32 CODE_SUM = 0x0D0D5AEF;
static const into_code CODE[] = {
  { 0x10D4, 5 }, { 0x16F4, 13 }, { 0x6B38, 5 }, { 0x7570, 17 }, { 0x8070, 6 }, { 0x15C8C, 5 },
  { 0x15E88, 26 }, { 0x1604C, 8 }, { 0x161DC, 20 }, { 0x74540, 6 }, { 0x74E2C, 4 }, { 0x7956C, 8 },
  { 0x79684, 12 }, { 0x994C, 3 }, { 0x1CA60, 9 }, { 0x1CAD4, 8 }, { 0x1CAF8, 1 }, { 0x1CA5C, 1 },
  { 0x26160, 9 }, { 0x26118, 10 }, { 0x2762C, 12 }, { 0x1C6D0, 9 }, { 0x1C768, 1 }, { 0x1C720, 9 },
  { 0x1C614, 1 }, { 0x25D54, 11 }, { 0x1CCA4, 11 }, { 0x1C5E4, 1 }, { 0xBEF0, 4 }, { 0x543E4, 6 },
  { 0x18580, 6 }, { 0xC248, 14 }, { 0x2ADD0, 9 }, { 0x2A864, 8 }, { 0x2AA70, 11 }, { 0x2C264, 3 },
  { 0x2C878, 9 }, { 0x2C920, 8 }, { 0x2CAF0, 6 }, { 0xE470, 6 }, { 0x13204, 58 }, { 0x16BA8, 59 },
  { 0x1C79C, 9 }, { 0x1C840, 10 }, { 0x1C868, 10 }, { 0x1D88, 19 }, { 0x2D6C, 14 }, { 0x44040, 3 },
  { 0x444F0, 21 }, { 0x44B80, 23 }, { 0x72E84, 9 }, { 0x7CA0C, 18 }, { 0x7CC44, 19 }, { 0x9F458, 18 },
  { 0x7E384, 6 }, { 0x7E44C, 5 }, { 0x74D38, 6 }, { 0x74DF0, 8 }, { 0xE020, 5 }, { 0x74638, 5 },
  { 0x1CD68, 9 }, { 0x1EFB4, 28 }
};

#define FINGER \
  0x05, 0x0D, 0x09, 0x22, 0xA1, 0x02, \
  0x09, 0x38, 0x15, 0x00, 0x25, 0x01, 0x75, 0x08, 0x95, 0x01, 0x81, 0x02, \
  0x09, 0x33, 0x15, 0x00, 0x25, 0x01, 0x75, 0x01, 0x95, 0x01, 0x81, 0x02, \
  0x75, 0x07, 0x95, 0x01, 0x81, 0x01, \
  0x05, 0x01, 0x09, 0x30, 0x15, 0x00, 0x26, 0xFF, 0x7F, 0x75, 0x10, 0x95, 0x01, 0x81, 0x02, \
  0x09, 0x31, 0x81, 0x02, 0xC0

enum { ICON_BYTES = sizeof (const u8[]){
#embed "../assets/camera.png"
} };

static const inside FIRST = {
  .magic = INSIDE_MAGIC,
  .screen = { 0x05, 0x0D, 0x09, 0x04, 0xA1, 0x01, FINGER, FINGER, 0xC0 },
  .id = "b8000000-5056-4d41-8000-0000000000b8",
  .url = "maps:/car/instrumentcluster?showETA=yes&maneuverLayout=topAligned",
  .initial_url = "initialURL",
  .enabled_features = "enabledFeatures",
  .alt_screen = "altScreen",
  .view_areas = "viewAreas",
  .initial_view_area = "initialViewArea",
  .safe_area = "safeArea",
  .origin_x = "originXPixels",
  .origin_y = "originYPixels",
  .show_ui = "showUI",
  .app = L"CarPlayCoreOwner",
  .image_data = "imageData",
  .prerendered = "prerendered",
  .label = "Camera",
  .module = L"Camera",
  .event = L"ActivateStatus",
  .icon_bytes = ICON_BYTES,
  .icon = {
#embed "../assets/camera.png"
  },
  .listener = NO_SOCKET,
  .conn = NO_SOCKET
};

static const char *const DOES_NAME[DOES] = {
  "CreateThread", "WaitForSingleObject", "CloseHandle", "GetTickCount", "ReadProcessMemory", "WriteProcessMemory",
  "Sleep", "CreateMutexW", "GetLastError", "accept", "recv", "closesocket", "ioctlsocket", "select"
};

u32 into_at;
static u32 lib, room;
static int refused, failures, waits_led;

int into_same(u32 from, const into_code *code, u32 parts, u32 is)
{
  u32 sum = 0x811C9DC5u, words[400];
  for (; parts--; code++) {
    if (!dipo_read(from + code->at, words, code->words * 4)) return -1;
    for (u32 k = 0; k < code->words; k++) sum = (sum ^ words[k]) * 0x01000193u;
  }
  return sum == is;
}

static int known(void)
{
  int same = into_same(lib, CODE, sizeof CODE / sizeof *CODE, CODE_SUM);
  if (same >= 0) refused = !same;
  return same > 0;
}

static u32 server_now(u32 *hook)
{
  u32 server = dipo_u32(dipo_st.client ? dipo_st.client : dipo_u32(DIPO_CLIENT));
  return server && dipo_read(server + SERVER_COPY, hook, 12) && hook[0] && hook[2] ? server : 0;
}

static void attach(void)
{
  u32 hook[3], server = server_now(hook), copy = INSIDE(into_at, thunk[HOOK_INFO]), session = INSIDE(into_at, thunk[HOOK_SESSION]);
  if (!server || (hook[0] == copy && hook[2] == session)) return;
  if ((hook[0] != lib + LIB_COPY && hook[0] != copy) || (hook[2] != lib + LIB_SESSION && hook[2] != session)) return;
  if (dipo_write_u32(INSIDE(into_at, client_session), 0) && dipo_write_u32(server + SERVER_SESSION, session))
    dipo_write_u32(server + SERVER_COPY, copy);
}

static int retire(u32 block, const u32 *head, u32 server)
{
  static const u32 NONE[3];
  u32 mail = block + head[1] - 64, is[2];
  if (head[0] >= MAGIC_1_5 && !dipo_write(block + ON_1_5, NONE, sizeof NONE)) return 0;
  if (head[0] == MAGIC_1_4 &&
      (!dipo_write_u32(block + PLACED_1_4, 0) || !dipo_read(mail, is, sizeof is) ||
       (is[0] == MAILBOX_1_3 && !dipo_write_u32(mail + 4, 0)))) return 0;
  return dipo_write_u32(server + SERVER_COPY, lib + LIB_COPY) && dipo_write_u32(server + SERVER_SESSION, lib + LIB_SESSION);
}

static u32 write_block(void)
{
  void (*const hook[HOOKS])(void) = { inside_info, inside_session, inside_setup, inside_report, (void (*)(void))inside_reader,
                                     inside_button, (void (*)(void))inside_again, inside_tap, inside_wait };
  u32 from = (u32)inside_begin & ~1u, code = ((u32)inside_end & ~1u) - from;
  u32 data = (sizeof(inside) + 15) & ~15u, bytes = data + code, at = room ? room : (room = into_room(bytes));
  HANDLE core = sys_load_dll("coredll.dll"), net = sys_load_dll("ws2.dll");
  u8 *mine = ihu_alloc(2 * bytes);
  inside *p = (inside *)mine;
  int ok = at && mine;
  if (ok) {
    memcpy(p, &FIRST, sizeof FIRST);
    memcpy(mine + data, (const void *)from, code);
    p->input = DIPO_INPUT;
    p->lib = lib;
    ok = (p->waits = dipo_u32(DIPO_WAIT)) != 0;
    for (int i = 0; i < HOOKS; i++) {
      p->thunk[i][0] = LOAD_IP;
      p->thunk[i][1] = LOAD_PC;
      p->thunk[i][2] = at;
      p->thunk[i][3] = at + data + (u32)hook[i] - from;
    }
    for (int i = 0; i < DOES; i++) ok &= (p->does[i] = (u32)sys_sym(i < DO_ACCEPT ? core : net, DOES_NAME[i])) != 0;
    ok = ok && dipo_write(at, mine, bytes) && dipo_read(at, mine + bytes, bytes) && !memcmp(mine, mine + bytes, bytes);
  }
  if (ok) FlushInstructionCache(dipo_process(), (void *)at, bytes);
  if (mine) ihu_free(mine);
  return ok ? at : 0;
}

static void install(void)
{
  u32 hook[3], thunk[4], head[3] = {0}, left, is, server = server_now(hook);
  if (!server) return;
  if (failures < 7) failures++;
  if (!dipo_read(hook[2], thunk, sizeof thunk) ||
      (thunk[0] == LOAD_IP && !dipo_read(thunk[2], head, sizeof head))) return;
  int ours = head[0] >> 8 == INSIDE_MAGIC >> 8;
  lib = ours ? head[2] : hook[2] - LIB_SESSION;
  if (!known() || !dipo_read(lib + LIB_LEFT, &left, sizeof left)) return;
  is = left ? dipo_u32(left) : 0;
  if (head[0] == INSIDE_MAGIC) into_at = thunk[2];
  else if (!ours || retire(thunk[2], head, server)) {
    if (is != INSIDE_MAGIC) into_at = write_block();
    else if (dipo_write_u32(INSIDE(left, on), 0) && dipo_write_u32(INSIDE(left, full_session), 0)) into_at = left;
  }
  if (!into_at) return;
  menu_begin();
  if (into_at != left && (!left || is >> 8 == INSIDE_MAGIC >> 8)) dipo_write_u32(lib + LIB_LEFT, into_at);
  attach();
}

static int lead_wait(void)
{
  u32 leads = dipo_u32(DIPO_WAIT), cars = dipo_u32(INSIDE(into_at, waits));
  return leads && cars && (leads != cars || dipo_write_u32(DIPO_WAIT, INSIDE(into_at, thunk[HOOK_WAIT])));
}

u32 into_room(u32 bytes)
{
  return (u32)VirtualAllocEx(dipo_process(), 0, bytes, 0x3000, 0x40);
}

int into_ready(u32 now)
{
  static u32 tried;
  if (!refused && (!tried || (int)(now - tried) >= (into_at ? 30 : 100 << failures))) {
    tried = now | 1;
    if (into_at) attach();
    else install();
    if (into_at && !waits_led) waits_led = lead_wait();
  }
  return into_at != 0;
}

void into_gone(void)
{
  into_at = room = 0;
  refused = failures = waits_led = 0;
}
