#include "app.h"
#include "dipo.h"
#include "camera.h"

enum { KEY_TABLE = 12 + 4 * 982201, MOST_LINES = 400, MOST_COLUMNS = 8, MOST_WORDS = 7 << 10, LOOK_MS = 300, PRESS_MS = 80 };
enum { NAMED = 2, TEXT = 2, SHORT_TEXT = 6, WIDE = 7 };

static u32 keys[CAMERA_STEPS - 1], count;

static u32 load(HANDLE file, u32 at, void *to, u32 n)
{
  DWORD got = 0;
  return SetFilePointer(file, (LONG)at, 0, 0) == at && ReadFile(file, to, n, &got, 0) ? got : 0;
}

static int is_camera(const wchar_t *s)
{
  for (; *s; s++) if ((s[0] | 32) == 'c' && (s[1] | 32) == 'a' && (s[2] | 32) == 'm') return 1;
  return 0;
}

static void keep(const char *digits)
{
  u32 key = 0;
  while (*digits >= '0' && *digits <= '9') key = 10 * key + *digits++ - '0';
  for (u32 i = 0; i < count; i++) if (keys[i] == key) return;
  if (key && !*digits) keys[count++] = key;
}

static void find_keys(HANDLE file)
{
  static u32 names[MOST_WORDS];
  struct { u16 version, flags; u32 names, texts; } head;
  struct { u16 row, kind, columns, lines; u32 types; } table;
  u32 start = GetTickCount();
  if (load(file, 0, &head, sizeof head) != sizeof head || load(file, KEY_TABLE, &table, sizeof table) != sizeof table) return;
  u32 turn = head.flags >> 13, wide = turn == WIDE, unit = wide ? 1 : 2u << (turn >> 1 | (turn & 1) << 2);
  u32 row = wide ? 4u * table.row : table.row, type = table.types >> 28;
  u32 words = wide ? table.lines + table.columns : (table.lines + 1) / 2 + (table.columns + 1) / 2;
  if (!(table.kind & NAMED) || table.lines > MOST_LINES || table.columns > MOST_COLUMNS || row < 4 || row > 64 ||
      (type != TEXT && type != SHORT_TEXT)) return;
  u32 bytes = 4 * words + table.lines * row;
  if (bytes > sizeof names || load(file, KEY_TABLE + sizeof table, names, bytes) != bytes) return;
  for (u32 i = 0; i < table.lines && count < sizeof keys / sizeof *keys && GetTickCount() - start < LOOK_MS; i++) {
    u32 cell, name = wide ? names[i] : ((const u16 *)names)[i ^ 1];
    wchar_t text[16] = {0};
    char digits[8] = {0};
    memcpy(&cell, (const u8 *)(names + words) + i * row, sizeof cell);
    load(file, head.texts + 4 * (type == TEXT ? cell : cell >> 16), text, sizeof text - sizeof *text);
    if (!is_camera(text)) continue;
    load(file, head.names + unit * name, digits, sizeof digits - 1);
    keep(digits);
  }
}

void camera_init(void)
{
  HANDLE file = CreateFileW(L"\\windows\\initDB.dat", GENERIC_READ, 3, 0, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, 0);
  if (file == INVALID_HANDLE_VALUE) return;
  find_keys(file);
  CloseHandle(file);
}

static u32 there(const char *name)
{
  u32 at = (u32)sys_ipi(name), code[8];
  return at && dipo_read(at & ~1u, code, sizeof code) && !memcmp(code, (const void *)(at & ~1u), sizeof code) ? at : 0;
}

void camera_steps(camera_step *to)
{
  u32 press = there("?NotifyRmtCtlEvent@IPI_HMIManager@@SA?AW4IPI_RESULT@@H@Z");
  u32 activate = there("?NotifyCameraActivationEvent@IPI_CamEvRecv@@SA?AW4IPI_RESULT@@H@Z");
  for (u32 i = 0; press && i < count; i++) *to++ = (camera_step){ press, keys[i], PRESS_MS };
  if (activate) *to = (camera_step){ activate, 1, 0 };
}
