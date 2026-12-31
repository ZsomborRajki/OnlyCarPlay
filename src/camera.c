#include "app.h"
#include "dipo.h"
#include "camera.h"

enum { KEYS_AT = 12 + 4 * 982201, MOST_KEYS = 400, CAMERA_KEYS = 3, LOOK_MS = 300, HOLD_MS = 80 };
enum { ACTIVATE = 1000000, VIEW = 2000000, VIEWS = 3 };

static int get(HANDLE file, u32 at, void *to, u32 n)
{
  DWORD got = 0;
  return SetFilePointer(file, (LONG)at, 0, 0) == at && ReadFile(file, to, n, &got, 0) && got == n;
}

static u32 number(const char *s)
{
  u32 is = 0, i = 0;
  for (; i < 6 && s[i] >= '0' && s[i] <= '9'; i++) is = is * 10 + s[i] - '0';
  return i && !s[i] ? is : 0;
}

static int names_camera(const wchar_t *s)
{
  while (*s && ((s[0] | 32) != 'c' || (s[1] | 32) != 'a' || (s[2] | 32) != 'm')) s++;
  return *s;
}

static u32 read_keys(HANDLE file, u32 *keys)
{
  static u32 names[MOST_KEYS];
  u32 head[3], table[3], found = 0, start = GetTickCount();
  if (!get(file, 0, head, sizeof head) || !get(file, KEYS_AT, table, sizeof table)) return 0;
  u32 format = head[0] >> 16, step = (format >> 14 | (format & 0x2000) >> 11) + 1, unit = step == 8 ? 1 : 1u << step;
  u32 wide = unit == 1, columns = (u16)table[1], lines = table[1] >> 16, kind = table[2] >> 28, bytes = (u16)table[0] * (wide ? 4 : 1);
  u32 words = wide ? lines : (lines + 1) / 2, rows = KEYS_AT + 12 + 4 * (words + (wide ? columns : (columns + 1) / 2));
  if (!(table[0] & 0x20000) || columns - 1 >= 8 || lines > MOST_KEYS || (kind != 2 && kind != 6) || bytes - 4 > 60 ||
      !get(file, KEYS_AT + 12, names, words * 4)) return 0;
  for (u32 i = 0; i < lines && found < CAMERA_KEYS && GetTickCount() - start < LOOK_MS; i++) {
    u32 row, name = wide ? names[i] : (u16)(names[i / 2] >> (i & 1 ? 0 : 16));
    char code[8];
    wchar_t text[16];
    if (!get(file, rows + i * bytes, &row, sizeof row) || !get(file, head[1] + name * unit, code, sizeof code) ||
        !get(file, head[2] + (kind == 6 ? row >> 16 : row) * 4, text, sizeof text)) break;
    text[15] = 0;
    if (names_camera(text) && number(code)) keys[found++] = number(code);
  }
  return found;
}

static u32 find_keys(u32 *keys)
{
  HANDLE file = CreateFileW(L"\\windows\\initDB.dat", GENERIC_READ, 3, 0, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, 0);
  if (file == INVALID_HANDLE_VALUE) return 0;
  u32 found = read_keys(file, keys);
  CloseHandle(file);
  return found;
}

static u32 there(const char *name)
{
  u32 at = (u32)sys_ipi(name), code[2];
  return at && dipo_read(at & ~1u, code, sizeof code) && !memcmp(code, (const void *)(at & ~1u), sizeof code) ? at : 0;
}

void camera_steps(camera_step *to)
{
  static u32 keys[CAMERA_KEYS], count, looked;
  u32 press = there("?NotifyRmtCtlEvent@IPI_HMIManager@@SA?AW4IPI_RESULT@@H@Z");
  u32 activate = there("?NotifyCameraActivationEvent@IPI_CamEvRecv@@SA?AW4IPI_RESULT@@H@Z");
  u32 view = there("?RequestCameraViewChangeToVFunc@IPI_VF@@SA?AW4IPI_RESULT@@E@Z");
  if (!looked) count = find_keys(keys);
  looked = 1;
  for (u32 i = 0; press && i < count; i++) *to++ = (camera_step){ press, keys[i], HOLD_MS, keys[i] };
  if (activate) *to++ = (camera_step){ activate, 1, 0, ACTIVATE + 1 };
  for (u32 i = 1; view && i <= VIEWS; i++) *to++ = (camera_step){ view, i, 0, VIEW + i };
}
