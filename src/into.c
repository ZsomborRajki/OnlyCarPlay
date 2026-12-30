#include "app.h"
#include "dipo.h"
#include "into.h"
#include "pinch_live.h"
#include "../third_party/carplay-core/core/inside.h"

typedef struct { u32 at, words; } part;
static const part CODE_32[] = {
  { 0x10D4, 5 }, { 0x16F4, 13 }, { 0x6B38, 5 }, { 0x7570, 17 }, { 0x8070, 6 }, { 0x15C8C, 5 }, { 0x15E88, 26 }, { 0x1604C, 8 }, { 0x161DC, 20 }, { 0x74540, 6 }, { 0x74E2C, 4 }, { 0x7956C, 8 }, { 0x79684, 12 }, { 0x994C, 3 },
  { 0x1CA60, 9 }, { 0x1CAD4, 8 }, { 0x1CAF8, 1 }, { 0x1CA5C, 1 }, { 0x26160, 9 }, { 0x26118, 10 }, { 0x2762C, 12 }, { 0x1C6D0, 9 }, { 0x1C768, 1 }, { 0x1C720, 9 }, { 0x1C614, 1 }, { 0x25D54, 11 }, { 0x1CCA4, 11 }, { 0x1C5E4, 1 },
  { 0xBEF0, 4 }, { 0x543E4, 6 }, { 0x18580, 6 }, { 0xC248, 14 }, { 0x2ADD0, 9 }, { 0x2A864, 8 }, { 0x2AA70, 11 }, { 0x2C264, 3 }, { 0x2C878, 9 }, { 0x2C920, 8 }, { 0x2CAF0, 6 }, { 0xE470, 6 }, { 0x13204, 58 }, { 0x16BA8, 59 },
  { 0x1C79C, 9 }, { 0x1C840, 10 }, { 0x1C868, 10 }, { 0x1D88, 19 }, { 0x2D6C, 14 }, { 0x44040, 3 }, { 0x444F0, 21 }, { 0x44B80, 23 }, { 0x72E84, 9 }, { 0x7CA0C, 18 }, { 0x7CC44, 19 }, { 0x9F458, 18 }, { 0x7E384, 6 }, { 0x7E44C, 5 }, { 0x74D38, 6 }, { 0x74DF0, 8 },
};
#define SUM_32 0xFFAB90C8u
static const struct { const part *code; u32 parts, sum; int map; lib_places at; } LIBRARY[] = {
  { CODE_32, sizeof CODE_32 / sizeof *CODE_32, SUM_32, 1, {
    .client = 0xA2838, .copy = 0x74540, .made = 0x7956C, .event = 0x1D88, .asked = 0x7F410, .asks = 0x7594, .stack = 0x58 / 4, .from = 8, .conn = 89, .back = 94, .answers = 0x78E0,
    .hid = 0x7E44C, .screen = 0x7E384, .own = 0x9F458, .own_bytes = 71, .data_new = 0x1C79C, .data_at = 0x1C868, .data_bytes = 0x1C840, .dict_get = 0x1CAD4, .dict_set = 0x1CAF8,
    .dict_typed = 0x26160, .dict_type = 0x1CA5C, .list_type = 0x1C614, .list_typed = 0x25D54, .list_count = 0x1C720, .release = 0x1C5E4,
    .touch = 0x30, .report = 0x3C, .context = 0x40, .settings = 0x3C,
    .k_displays = 0x7E460, .k_type = 0x7E14C, .k_uuid = 0x7E39C, .k_fps = 0x82050, .k_wide = 0x82038, .k_high = 0x82020, .k_width = 0x8200C, .k_height = 0x81FF4, .k_features = 0x7EC34,
    .k_streams = 0x7E8F8, .k_id = 0x7FC48, .k_port = 0x81A98, .k_force_key = 0x811AC, .k_params = 0x7F38C, .k_url = 0x80BFC,
    .dict_new = 0x1CA60, .dict_keys = 0x82E90, .dict_values = 0x82EA8, .dict_number = 0x26118, .dict_set_number = 0x2762C, .list_new = 0x1C6D0, .list_values = 0x82E68, .list_add = 0x1C768, .text_new = 0x1CCA4,
    .add_stream = 0xBEF0, .listen = 0x543E4, .key_old = 0x18580, .key_new = 0xC248, .aes_begin = 0x2ADD0, .aes_run = 0x2A864, .aes_end = 0x2AA70,
    .chacha_begin = 0x2C264, .chacha_also = 0x2C878, .chacha_run = 0x2C920, .chacha_end = 0x2CAF0, .send_command = 0xE470,
    .setup = 0x74E2C, .setup_from = 0x1622C, .setup_stack = 0x8C / 4, .setup_back = 8, .setup_caller = 0x8080, .request = 9, .s_setup = 0x48, .s_family = 0x94, .s_key = 0x11C, .s_paired = 0x310 } },
};
enum { LIBRARIES = sizeof LIBRARY / sizeof *LIBRARY };
enum { SERVER_COPY = 0x1C, SERVER_SESSION = 0x24 };
#define AT(what) (into_at + (u32)__builtin_offsetof(inside, what))

u32 into_at;
int into_has_map;
static u32 lib;
static int which, refused;

static int known(int i)
{
  u32 sum = 0x811C9DC5u, w[64];
  for (u32 k = 0; k < LIBRARY[i].parts; k++)
    for (u32 at = lib + LIBRARY[i].code[k].at, left = LIBRARY[i].code[k].words, n; left; at += n * 4, left -= n) {
      n = left < 64 ? left : 64;
      if (!dipo_read(at, w, n * 4)) return 0;
      for (u32 j = 0; j < n; j++) sum = (sum ^ w[j]) * 0x01000193u;
    }
  return sum == LIBRARY[i].sum;
}

static u32 server_now(u32 *hook)
{
  u32 client = dipo_st.client ? dipo_st.client : dipo_u32(dipo_bld->client), server = 0;
  return client && dipo_read(client, &server, 4) && server && dipo_read(server + SERVER_COPY, hook, 12) && hook[0] && hook[2] ? server : 0;
}
static void attach(void)
{
  static const u32 none = 0;
  u32 hook[3] = { 0 }, server = server_now(hook), copy = AT(thunk[HOOK_INFO]), session = AT(thunk[HOOK_SESSION]), own_copy = lib + LIBRARY[which].at.copy, own_session = lib + LIBRARY[which].at.made;
  if (!server || (hook[0] == copy && hook[2] == session)) return;
  if ((hook[0] != own_copy && hook[0] != copy) || (hook[2] != own_session && hook[2] != session)) return;

  (void)(dipo_write(AT(key_wanted), &none, 4) && dipo_write(AT(client_session), &none, 4) && dipo_write(AT(fingers), &none, 4) && dipo_write(server + SERVER_SESSION, &session, 4) && dipo_write(server + SERVER_COPY, &copy, 4));
}

u32 into_room(u32 bytes)
{
  void *(*get)(HANDLE, void *, DWORD, DWORD, DWORD) = sys_sym(sys_load_dll("coredll.dll"), "VirtualAllocEx");
  return get ? (u32)get(dipo_process(), 0, bytes, 0x3000, 0x40) : 0;
}

#define ONE_FINGER 0x05, 0x0D, 0x09, 0x22, 0xA1, 0x02,  0x09, 0x38, 0x15, 0x00, 0x25, 0x01, 0x75, 0x08, 0x95, 0x01, 0x81, 0x02, \
  0x09, 0x33, 0x15, 0x00, 0x25, 0x01, 0x75, 0x01, 0x95, 0x01, 0x81, 0x02,  0x75, 0x07, 0x95, 0x01, 0x81, 0x01, \
  0x05, 0x01, 0x09, 0x30, 0x15, 0x00, 0x26, 0xFF, 0x7F, 0x75, 0x10, 0x95, 0x01, 0x81, 0x02,  0x09, 0x31, 0x81, 0x02,  0xC0
static const u8 SCREEN[SCREEN_BYTES] = { 0x05, 0x0D, 0x09, 0x04, 0xA1, 0x01,  ONE_FINGER,  ONE_FINGER,  0xC0 };

static int install(void)
{
  u32 hook[3] = { 0 }, server = server_now(hook), client = dipo_st.client ? dipo_st.client : dipo_u32(dipo_bld->client), theirs = 0;
  if (!server) return 0;
  for (which = 0; which < LIBRARIES; which++) {
    lib = hook[0] - LIBRARY[which].at.copy;
    if (!(lib & 0xFFF) && dipo_read(lib + LIBRARY[which].at.client, &theirs, 4) && theirs == client) break;
  }
  if (which == LIBRARIES) {
    u32 thunk[4] = { 0 }, head[3] = { 0 };
    if (!dipo_read(hook[0], thunk, 16) || thunk[0] != 0xE59FC000 || !dipo_read(thunk[2], head, 12) || head[0] >> 8 != INSIDE_MAGIC >> 8) return INTO_OTHER;
    lib = head[2];
    for (which = 0; which < LIBRARIES; which++) if (dipo_read(lib + LIBRARY[which].at.client, &theirs, 4) && theirs == client) break;
    if (which == LIBRARIES) return INTO_OTHER;
    into_has_map = LIBRARY[which].map;
    if (head[0] == INSIDE_MAGIC) { into_at = thunk[2]; return 1; }

    u32 copy = lib + LIBRARY[which].at.copy, session = lib + LIBRARY[which].at.made;
    if (!known(which)) return INTO_OTHER;
    if (!dipo_write(server + SERVER_COPY, &copy, 4) || !dipo_write(server + SERVER_SESSION, &session, 4)) return INTO_CLOSED;
  } else if (!known(which)) return INTO_OTHER;
  into_has_map = LIBRARY[which].map;
  HANDLE core = sys_load_dll("coredll.dll"), ws = sys_load_dll("ws2.dll");
  BOOL (*flush)(HANDLE, const void *, DWORD) = sys_sym(core, "FlushInstructionCache");
  static const struct { int net; const char *name; } DOES_NAME[DOES] = { { 0, "CreateThread" }, { 0, "WaitForSingleObject" }, { 0, "CloseHandle" }, { 1, "accept" }, { 1, "recv" }, { 1, "closesocket" }, { 1, "ioctlsocket" }, { 1, "select" }, { 0, "GetTickCount" }, { 0, "Sleep" }, { 0, "ReadProcessMemory" } };
  void (*const HOOK[HOOKS])(void) = { inside_info, inside_session, inside_setup, pinch_report_hook, inside_over, inside_tell, inside_answer, (void (*)(void))inside_reader };
  u32 from = (u32)inside_begin & ~1u;
  u32 code = ((u32)inside_end & ~1u) - from, data = (sizeof(inside) + 15) & ~15u, front = (data + code + 4095) & ~4095u;
  u32 total = front + PINCH_MAIL_BYTES;
  u8 *mine = ihu_alloc(total), *back = ihu_alloc(total);
  inside *p = (inside *)(void *)mine;
  pinch_mail *mail = (pinch_mail *)(void *)(mine + front);
  for (u32 i = 0; i < PINCH_MAIL_BYTES; i++) mine[front + i] = 0;
  int is = INTO_CLOSED;
  if (!flush || !mine || !back) goto end;
  for (int i = 0; i < DOES; i++) if (!(p->does[i] = (u32)sys_sym(DOES_NAME[i].net ? ws : core, DOES_NAME[i].name))) goto end;
  u32 at = into_room(total);
  if (!at) goto end;
  p->magic = INSIDE_MAGIC; p->bytes = total; p->lib = lib; p->at = LIBRARY[which].at; p->input = dipo_bld->input;
  p->reader = at + (u32)__builtin_offsetof(inside, thunk[HOOK_READER]);
  for (int i = 0; i < HOOKS; i++) {
    p->thunk[i][0] = 0xE59FC000; p->thunk[i][1] = 0xE59FF000; p->thunk[i][2] = at;
    p->thunk[i][3] = at + data + ((u32)HOOK[i] - from);
  }
  p->listener = p->conn = ~0u;
  memcpy(p->screen, SCREEN, sizeof SCREEN);
  memcpy(mine + data, (const void *)from, code);
  mail->magic = PINCH_MAIL_MAGIC;
  if (!dipo_write(at, mine, total) || !dipo_read(at, back, total) || memcmp(mine, back, total)) goto end;
  flush(dipo_process(), (void *)at, total);
  into_at = at;
  is = 1;
end:
  if (mine) ihu_free(mine);
  if (back) ihu_free(back);
  if (is == 1) attach();
  return is;
}

int into_ready(u32 now)
{
  static u32 tried;
  if (refused) return refused;
  if (tried && now - tried < (into_at ? 30u : 100u)) return into_at != 0;
  tried = now | 1;
  if (into_at) { attach(); return 1; }
  int is = install();
  if (is < 0) refused = is;
  return is;
}
u32 into_mail(void)
{
  u32 bytes = 0, magic = 0;
  if (!into_at || !dipo_read(into_at + (u32)__builtin_offsetof(inside, bytes), &bytes, 4)) return 0;
  if (bytes < PINCH_MAIL_BYTES || !dipo_read(into_at + bytes - PINCH_MAIL_BYTES, &magic, 4)) return 0;
  return magic == PINCH_MAIL_MAGIC ? into_at + bytes - PINCH_MAIL_BYTES : 0;
}
void into_gone(void) { into_at = 0; refused = 0; }
