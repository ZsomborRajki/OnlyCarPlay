#include "dipo.h"
#include "inside.h"

enum {
  LIMITS = 0x2A3EC74,
  SERVICE = 0x2A3EEF0,
  DETECTOR = 8,
  DETECTOR_CODE = 0x28337EC,
  FORWARD = 4,
  LOOK_MS = 250,
  FIND_MS = 5000,
  CAR_FIRST_MS = 1000,
  LOCK_MS = 20,
  EVENT_ROOM = 0x40000,
  EVENT_WAITS = 1
};
enum { OPENS, CLOSES };
enum { CODE, SPEED = 30, GEAR, DETECTOR_WORDS };

volatile int slow_on;
static u32 limit[2];
static wchar_t choice[320];

void slow_init(void)
{
  wsprintfW(choice, L"%sslow-camera", g_data_dir);
  slow_on = ihu_file_exists(choice);
}

void slow_switch(void)
{
  if (slow_on ? DeleteFileW(choice) : sys_write_file(choice, "1", 1)) slow_on = !slow_on;
}

static u32 find(void)
{
  u32 at;
  return menu_read(LIMITS, &at, sizeof at) && menu_read(at, limit, sizeof limit) && limit[OPENS] < limit[CLOSES] &&
         menu_read(SERVICE, &at, sizeof at) && menu_read(at + DETECTOR, &at, sizeof at) ? at : 0;
}

static int ask(void)
{
  static const u32 EVENT[] = {
    6, 'C' | 'a' << 16, 'm' | 'e' << 16, 'r' | 'a' << 16,
    14, 'A' | 'c' << 16, 't' | 'i' << 16, 'v' | 'a' << 16, 't' | 'e' << 16, 'S' | 't' << 16, 'a' | 't' << 16, 'u' | 's' << 16,
    0, 1, ASK_CAMERA
  };
  HANDLE map = 0, lock = CreateMutexW(0, 0, L"UI_FUNCDB_QUEUE_SYNC_EVENT");
  HANDLE wake = CreateEventW(0, 0, 0, L"UI_FUNCDB_CLIENT_EVENTWAIT_NAME");
  volatile ipc_queue *q = dipo_open_shared(L"UI_FUNCDB_QUEUE_EVENT", &map);
  int said = 0;
  if (q && lock && wake && q->room == EVENT_ROOM && dipo_wait_mutex(lock, LOCK_MS)) {
    u32 put = q->put;
    said = !(put & 3) && put <= EVENT_ROOM - sizeof EVENT;
    if (said) {
      memcpy((u8 *)q->data + put, EVENT, sizeof EVENT);
      __sync_synchronize();
      q->put = put + sizeof EVENT;
      q->state = EVENT_WAITS;
    }
    ReleaseMutex(lock);
    if (said) SetEvent(wake);
  }
  if (q) {
    UnmapViewOfFile((const void *)q);
    CloseHandle(map);
  }
  if (wake) CloseHandle(wake);
  if (lock) CloseHandle(lock);
  return said;
}

void slow_poll(u32 now)
{
  static u32 detector, looked, since, armed;
  u32 is[DETECTOR_WORDS];
  if (!slow_on || !menu_tells_speed || !carplay_is_showing()) {
    armed = since = 0;
    return;
  }
  if (now - looked < (detector ? LOOK_MS : FIND_MS)) return;
  looked = now;
  if (!detector) detector = find();
  if (!detector) return;
  if (!menu_read(detector, is, sizeof is) || is[CODE] != DETECTOR_CODE) detector = armed = since = 0;
  else if ((int)is[SPEED] > (int)limit[CLOSES]) {
    armed = 1;
    since = 0;
  } else if (!armed || is[SPEED] > limit[OPENS] || is[GEAR] - FORWARD > 1) since = 0;
  else if (!since) since = now | 1;
  else if ((int)(now - since) >= CAR_FIRST_MS && ask()) armed = since = 0;
}
