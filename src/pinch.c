#include "dipo.h"
#include "inside.h"
#include "into.h"
#include "pinch.h"

static u32 noted[4];
static const u32 NONE[2];
static int on, placed, started;

void pinch_poll(u32 now)
{
  if (carplay_link != CARPLAY_LINK_PHONE) started = 0;
  if (carplay_link <= 0 || (dipo_st.session == 4 && on && started)) return;
  if (into_ready(now) && !on) on = dipo_write_u32(INSIDE(into_at, placed), 0) && dipo_write(INSIDE(into_at, refusals), NONE, sizeof NONE) &&
                                   dipo_write_u32(INSIDE(into_at, pinch), 1);
  if (on && !started && carplay_link == CARPLAY_LINK_PHONE) started = dipo_write_u32(INSIDE(into_at, unstarted), 0);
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
  on = placed = 0;
}
