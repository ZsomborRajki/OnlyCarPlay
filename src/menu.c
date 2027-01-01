#include "dipo.h"
#include "inside.h"

enum { CAR_READS, ASKED, CODE, PIECE_WORDS = 32 };
enum { HANDLER, HANDLER_ENDS, PAGE, PAGES, READS, CHART, OPENS_CAMERA, SAYS, CAMERA_BUTTON };
enum {
  LIBRARIES = 0x40000000,
  FIND_MS = 5000,
  PROVEN_MS = 10000,
  MOST_TRIES = '3'
};

__asm__(
  ".section .rdata,\"dr\"\n"
  ".syntax unified\n"
  ".thumb\n"
  ".p2align 2\n"
  "menu_piece:\n"
  "menu_car_reads: .word 0\n"
  "menu_asked: .word 0\n"
  "  ldr r12, menu_handler\n"
  "  cmp lr, r12\n"
  "  it ne\n"
  "  ldrne pc, menu_car_reads\n"
  "  ldr r12, menu_car_reads\n"
  "  blx r12\n"
  "  ldr r12, menu_asked\n"
  "  cmp r0, r12\n"
  "  it ne\n"
  "  ldrne pc, menu_handler\n"
  "  mov r0, r8\n"
  "  ldr r1, menu_page\n"
  "  ldr r2, menu_pages\n"
  "  ldr r12, menu_reads\n"
  "  ldr r12, [r12]\n"
  "  blx r12\n"
  "  cmp r0, #2\n"
  "  it eq\n"
  "  ldreq pc, menu_handler_ends\n"
  "  ldr r0, menu_chart\n"
  "  ldr r1, menu_opens_camera\n"
  "  ldr r12, menu_says\n"
  "  ldr r12, [r12]\n"
  "  blx r12\n"
  "  mov r0, r8\n"
  "  ldr lr, menu_handler_ends\n"
  "  ldr pc, menu_camera_button\n"
  "  .p2align 2\n"
  "menu_handler: .word 0\n"
  "menu_handler_ends: .word 0\n"
  "menu_page: .word 0\n"
  "menu_pages: .word 0\n"
  "menu_reads: .word 0\n"
  "menu_chart: .word 0\n"
  "menu_opens_camera: .word 0\n"
  "menu_says: .word 0\n"
  "menu_camera_button: .word 0\n"
  "  .space 128 - (. - menu_piece)\n"
  ".text\n"
);

extern const u32 menu_piece[PIECE_WORDS], menu_handler[];

static const struct { u32 handler, handler_sum, button, button_sum; } KNOWN[] = {
  { 0x11D2414, 0x3B84F0A8, 0x3DCECC, 0x8291BCA3 },
  { 0x11FFAF8, 0x15B36CE5, 0x3F5FB8, 0x4F0180C9 }
};

volatile u32 menu_unknown;
volatile int menu_tells_speed;
static sys_lock lock;
static HANDLE menu;
static wchar_t mark[320];
static char tries[] = "0" APP_VERSION;
static u32 number, ours, cars;
static int off;

static int put(u32 at, const void *from, u32 bytes)
{
  u32 is[PIECE_WORDS];
  return dipo_write_process(menu, at, from, bytes) && dipo_read_process(menu, at, is, bytes) && !memcmp(is, from, bytes);
}

static int find(u32 *place)
{
  u32 unknown = 0;
  for (u32 i = 0; i < sizeof KNOWN / sizeof *KNOWN; i++) {
    u32 handler = KNOWN[i].handler, button = KNOWN[i].button, k = 0, sum;
    const struct { u32 at, words, sum; } part[] = {
      { handler, 101, KNOWN[i].handler_sum }, { handler + 0xC94, 24, 0xE9F4A4E9 }, { button, 120, KNOWN[i].button_sum },
      { button + 0xDB8, 120, 0x5AC0F8A7 }, { handler + 0x280, 7, 0x4B897F12 }, { handler + 0x714, 11, 0xF52B8D9D }
    };
    while (k < sizeof part / sizeof *part && (sum = dipo_code_sum(menu, part[k].at, part[k].words)) == part[k].sum) k++;
    if (k < sizeof part / sizeof *part) {
      if (!i) unknown = sum;
      continue;
    }
    menu_unknown = 0;
    menu_tells_speed = !i;
    place[HANDLER] = handler + 0x18C;
    place[HANDLER_ENDS] = handler + 0xC94;
    place[CAMERA_BUTTON] = button;
    return dipo_read_process(menu, handler + 0x330, place + PAGE, 12) && dipo_read_process(menu, handler + 0x12C0, place + CHART, 4) &&
           dipo_read_process(menu, handler + 0x1344, place + OPENS_CAMERA, 4) && dipo_read_process(menu, handler + 0x12C8, place + SAYS, 4) &&
           dipo_read_process(menu, handler + 0x348, &number, sizeof number);
  }
  menu_unknown = unknown;
  return 0;
}

static int lead(void)
{
  u32 slot, at, is[PIECE_WORDS], piece[PIECE_WORDS];
  memcpy(piece, menu_piece, sizeof piece);
  if (!find(piece + (menu_handler - menu_piece)) || !dipo_read_process(menu, number, &slot, sizeof slot)) return 0;
  int led = slot < LIBRARIES;
  if (led && !dipo_read_process(menu, slot - 4 * CODE - 1, is, sizeof is)) return 0;
  piece[CAR_READS] = led ? is[CAR_READS] : slot;
  piece[ASKED] = ASK_CAMERA;
  if (led && memcmp(is, piece, sizeof piece)) return 0;
  if (!led) {
    at = (u32)VirtualAllocEx(menu, 0, sizeof piece, 0x3000, 0x40);
    if (!at || !put(at, piece, sizeof piece)) return 0;
    FlushInstructionCache(menu, (void *)at, sizeof piece);
    tries[0]++;
    if (!sys_write_file(mark, tries, sizeof tries)) return 0;
    slot = at + 4 * CODE + 1;
  }
  cars = piece[CAR_READS];
  ours = slot;
  return led || put(number, &slot, sizeof slot);
}

static DWORD menu_thread(void *unused)
{
  u32 pid;
  DWORD n = 0;
  (void)unused;
  char *is = ihu_file_exists(mark) ? ihu_read_file(mark, &n) : 0;
  if (is && n == sizeof tries && !memcmp(is + 1, tries + 1, n - 1)) tries[0] = *is;
  if (is) ihu_free(is);
  for (; !off && tries[0] < MOST_TRIES; Sleep(FIND_MS)) {
    int led, looks = 2;
    menu = dipo_open_program(L"hmimanager.exe", &pid);
    if (!menu) continue;
    do {
      sys_lock_enter(&lock);
      led = !off && lead();
      sys_lock_leave(&lock);
      n = WaitForSingleObject(menu, PROVEN_MS);
    } while (!led && --looks && n == WAIT_TIMEOUT);
    if (led && n == WAIT_TIMEOUT) {
      tries[0] = '0';
      DeleteFileW(mark);
    }
    WaitForSingleObject(menu, INFINITE);
    sys_lock_enter(&lock);
    ours = 0;
    sys_lock_leave(&lock);
    CloseHandle(menu);
  }
  return 0;
}

void menu_init(void)
{
  sys_lock_init(&lock);
  wsprintfW(mark, L"%smenu.try", g_data_dir);
}

void menu_begin(void)
{
  static int begun;
  if (!begun) begun = sys_spawn_thread(menu_thread, 64 * 1024, 253);
}

int menu_read(u32 at, void *to, u32 bytes)
{
  if (!ours) return 0;
  sys_lock_enter(&lock);
  int read = ours && dipo_read_process(menu, at, to, bytes);
  sys_lock_leave(&lock);
  return read;
}

void menu_close(void)
{
  u32 slot;
  sys_lock_enter(&lock);
  off = 1;
  if (ours && dipo_read_process(menu, number, &slot, sizeof slot) && slot == ours && put(number, &cars, sizeof cars)) DeleteFileW(mark);
  sys_lock_leave(&lock);
}
