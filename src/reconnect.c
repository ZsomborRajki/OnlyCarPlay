#include "dipo.h"
#include "inside.h"
#include "into.h"
#include "reconnect.h"

enum { STEP_MS = 32000, CALLS_AT = 0x120 };
enum { BACK = 10, LOST, CUT_SHORT, STRANGE, NO_MARK, NOT_LED, NOT_HEARD, NOT_NOW, CALL, NO_CODE, FULL };

static const u32 CODE_SUM = 0x4D176A4E;
static const into_code CODE[] = { { 0x723E8, 383 }, { 0x774C8, 229 }, { 0x79C00, 279 }, { 0x7A0A0, 214 } };

volatile int reconnect_runs;
volatile u32 reconnect_step;
static int tried, off;
static u32 since;
static wchar_t mark[320];

void reconnect_init(void)
{
  wsprintfW(mark, L"%sreconnect.try", g_data_dir);
  if (!ihu_file_exists(mark)) return;
  DeleteFileW(mark);
  reconnect_step = CUT_SHORT;
  off = 1;
}

static void end(u32 step)
{
  reconnect_runs = 0;
  reconnect_step = step;
  DeleteFileW(mark);
}

static int in_a_call(void)
{
  u32 calls[2], list = dipo_u32(dipo_u32(DIPO_CALLS));
  return !list || !dipo_read(list + CALLS_AT, calls, sizeof calls) || calls[0] != calls[1];
}

static int lead_button(u32 to)
{
  return dipo_write_u32(DIPO_KEY, to) && dipo_u32(DIPO_KEY) == to;
}

void reconnect_full(void)
{
  if (into_at) dipo_write_u32(INSIDE(into_at, full_session), dipo_u32(dipo_st.client + CLIENT_SESSION));
}

static u32 begin(void)
{
  u32 lib = dipo_u32(INSIDE(into_at, lib)), own = lib + LIB_BUTTON, ours = INSIDE(into_at, thunk[HOOK_BUTTON]);
  u32 step = dipo_u32(INSIDE(into_at, again)), leads = dipo_u32(DIPO_KEY), asked[2] = { AGAIN_ASKED };
  if (dipo_u32(INSIDE(into_at, full_session)) == dipo_u32(dipo_st.client + CLIENT_SESSION)) return FULL;
  if ((leads != own && leads != ours) || (step >= AGAIN_ENDING && step < AGAIN_BEGUN) ||
      dipo_u32(lib + LIB_CLIENT) != dipo_st.client || dipo_u32(dipo_st.client + CLIENT_STATE) != CLIENT_RUNS ||
      into_same(lib, CODE, sizeof CODE / sizeof *CODE, CODE_SUM) != 1) return STRANGE;
  if (!sys_write_file(mark, "1", 1)) return NO_MARK;
  step = NOT_LED;
  asked[1] = GetTickCount();
  if (dipo_write(INSIDE(into_at, again), asked, sizeof asked) && lead_button(ours)) {
    step = dipo_let_go() ? AGAIN_ASKED : NOT_HEARD;
    while (step == AGAIN_ASKED && GetTickCount() - asked[1] < AGAIN_ASKED_MS) {
      Sleep(1);
      step = dipo_u32(INSIDE(into_at, again));
    }
    if (step == AGAIN_ASKED) step = NOT_HEARD;
  }
  for (int i = 0; i < 5 && !lead_button(own); i++) Sleep(20);
  return step;
}

int reconnect_due(u32 now)
{
  if (reconnect_runs) return 1;
  if (tried || off || !dipo_connect_ready(now)) return 0;
  reconnect_step = !into_at ? NO_CODE : dipo_st.stream || dipo_st.owner != OWNER_CAR ||
                   (dipo_st.status != SAID_MEDIA && dipo_st.status != SAID_OTHER) ? NOT_NOW : in_a_call() ? CALL : AGAIN_NO;
  if (reconnect_step) return 0;
  tried = reconnect_runs = 1;
  since = now;
  u32 step = begin();
  if (step > AGAIN_BEGUN) end(step);
  else reconnect_step = step;
  return reconnect_runs;
}

void reconnect_poll(u32 now)
{
  u32 step;
  if (dipo_st.session <= 1) tried = 0;
  if (!reconnect_runs || !dipo_read(INSIDE(into_at, again), &step, sizeof step)) return;
  if (step != reconnect_step) {
    reconnect_step = step;
    since = now;
  }
  if (step == AGAIN_BEGUN && dipo_st.session > 2) end(dipo_st.session == 5 ? LOST : BACK);
  else if (step > AGAIN_BEGUN) end(step);
  else if (dipo_st.session <= 1) end(AGAIN_GONE);
  else if ((int)(now - since) > STEP_MS) end(LOST);
}

void reconnect_gone(void)
{
  if (!reconnect_runs) return;
  reconnect_runs = 0;
  reconnect_step = LOST;
  off = 1;
}
