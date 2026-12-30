#include "dipo.h"
#include "into.h"
#include "pinch.h"
#include "../third_party/carplay-core/core/inside.h"

#define AT(what) (where + (u32)__builtin_offsetof(inside, what))

static u32 where, noted[4];
static int looked, placed;

static int tell(u32 at, u32 value) { return dipo_write(at, &value, sizeof value); }

/* The library makes a new server for each phone, and the phone asks what the car has soon after. */
void pinch_poll(u32 now)
{
  if (dipo_bld->sum != 0x4971FD1Fu || carplay_link <= 0 || (dipo_st.session == 4 && looked)) return;
  looked = 1;
  if (into_ready(now) != 1 || where == into_at) return;
  where = into_at;
  placed = 0;
  if (!tell(AT(placed), 0) || !tell(AT(pinch), 1)) where = 0;
}

/* Where the second finger is counted from. Without it the phone hears of the first one only. */
void pinch_place(const u32 *rect)
{
  if (!where || (rect ? placed && !memcmp(noted, rect, sizeof noted) : !placed)) return;
  if (!tell(AT(placed), 0)) return;
  placed = 0;
  if (!rect) return;
  const u32 area[6] = { rect[0], rect[1], rect[2], rect[3], (32767u << 16) / rect[2], (32767u << 16) / rect[3] };
  if (!dipo_write(AT(area), area, sizeof area) || !tell(AT(placed), 1)) return;
  memcpy(noted, rect, sizeof noted);
  placed = 1;
}

void pinch_close(void)
{
  pinch_place(0);
  if (where) tell(AT(pinch), 0);
  where = 0;
  looked = 0;
}
