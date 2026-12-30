#include "dipo.h"
#include "inside.h"
#include "into.h"
#include "pinch.h"

static u32 noted[4];
static int looked, on, placed;

void pinch_poll(u32 now)
{
  if (dipo_bld->sum != 0x4971FD1Fu || carplay_link <= 0 || (dipo_st.session == 4 && looked)) return;
  looked = 1;
  if (into_ready(now) && !on) on = dipo_write_u32(INSIDE(into_at, placed), 0) && dipo_write_u32(INSIDE(into_at, pinch), 1);
}

void pinch_place(const u32 *rect)
{
  if (!on || (rect ? placed && !memcmp(noted, rect, sizeof noted) : !placed)) return;
  if (!dipo_write_u32(INSIDE(into_at, placed), 0)) return;
  placed = 0;
  if (!rect) return;
  const u32 area[6] = { rect[0], rect[1], rect[2], rect[3], (32767u << 16) / rect[2], (32767u << 16) / rect[3] };
  if (!dipo_write(INSIDE(into_at, area), area, sizeof area) || !dipo_write_u32(INSIDE(into_at, placed), 1)) return;
  memcpy(noted, rect, sizeof noted);
  placed = 1;
}

void pinch_close(void)
{
  pinch_place(0);
  if (on) dipo_write_u32(INSIDE(into_at, pinch), 0);
  on = looked = placed = 0;
}
