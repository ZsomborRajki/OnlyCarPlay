#include "dipo.h"

enum {
  DIPO_CODE = 0x1E000,
  DIPO_CODE_LEN = 0x1A000,
  DIPO_CLIENT = 0xD038C,
  DIPO_UI_IMPORT = 0xBF124,
  DIPO_UI_OFFSET = 0x730E8,
  DIPO_SCREENS_OFFSET = 0xA24FC,
  DIPO_ASK_KIND = 0xD0398,
  DIPO_ASK = 0xD03B9,
  DIPO_ASK_NOT = 0xD03BC,
  FRAME_RATE = 60,
  IPC_ROOM = 0x10400,
  IPC_FREE = 0,
  IPC_CALLED = 1,
  IPC_DONE = 4
};

#define DIPO_CODE_FNV 0x4971FD1Fu

typedef struct {
  DWORD size, usage, id, heap, module, threads, parent;
  LONG priority;
  DWORD flags;
  wchar_t exe[260];
  DWORD base, key;
} proc_entry;

typedef struct {
  u32 bytes, room, put, got, state, data[4];
} ipc_queue;

typedef struct {
  u32 addr;
  u32 saved[4];
  u32 written[4];
} saved_rect;

dipo_state dipo_st;
u32 dipo_owned_input;
volatile int dipo_pending_echo;
u32 dipo_prev_status;
int dipo_taken, dipo_release_pending, dipo_own_status, dipo_resized;

static HANDLE dipo_proc;
static sys_lock dipo_lock;
static u32 dipo_pid;
static u32 dipo_screens_addr;
static u32 pending_echo_at, handoff_screen, handoff_at;
static HANDLE (*fn_open_proc)(DWORD, BOOL, DWORD);
static BOOL (*fn_read_mem)(HANDLE, const void *, void *, DWORD, DWORD *);
static BOOL (*fn_write_mem)(HANDLE, void *, const void *, DWORD, DWORD *);

static volatile ipc_queue *ipc_q;
static HANDLE ipc_mutex, ipc_event, ipc_wake;
static u32 ipc_last_arg, ipc_news_at;
#ifndef IPLAYVIEW_CONNECT_MARKER
#define IPLAYVIEW_CONNECT_MARKER 0
#endif
static u32 connect_attempt_input, connect_mark_input, connect_saved_word, connect_stage, connect_stage_at;
static saved_rect input_rect, thread_rect;
static const u32 stock_geom[6] = { STOCK_W, STOCK_H, 134, 86, 8, FRAME_RATE };
static const u32 full_geom[6] = { FULL_W, FULL_H, 134, 153, 8, FRAME_RATE };
static const u8 zero_byte = 0;

void dipo_init(void)
{
  sys_lock_init(&dipo_lock);
}

int dipo_status_available(u32 s)
{
  return s == SAID_MEDIA || s == SAID_CARPLAY || s == SAID_OTHER;
}

int dipo_read(u32 addr, void *dst, u32 n)
{
  DWORD got = 0;
  int ok = 0;
  sys_lock_enter(&dipo_lock);
  if (dipo_proc) ok = fn_read_mem(dipo_proc, (const void *)addr, dst, n, &got) && got == n;
  sys_lock_leave(&dipo_lock);
  return ok;
}

u32 dipo_u32(u32 addr)
{
  u32 v = 0;
  return dipo_read(addr, &v, 4) ? v : 0;
}

int dipo_write(u32 addr, const void *src, u32 n)
{
  DWORD put = 0;
  int ok = 0;
  sys_lock_enter(&dipo_lock);
  if (dipo_proc) ok = fn_write_mem(dipo_proc, (void *)addr, src, n, &put) && put == n;
  sys_lock_leave(&dipo_lock);
  return ok;
}

int dipo_write_u32(u32 addr, u32 v)
{
  return dipo_write(addr, &v, 4);
}

void dipo_close(void)
{
  HANDLE h;
  sys_lock_enter(&dipo_lock);
  h = dipo_proc;
  dipo_proc = 0;
  sys_lock_leave(&dipo_lock);
  dipo_screens_addr = 0;
  if (h) CloseHandle(h);
}

int dipo_is_alive(void)
{
  int alive;
  sys_lock_enter(&dipo_lock);
  alive = dipo_proc != 0;
  sys_lock_leave(&dipo_lock);
  return alive;
}

int dipo_wait_mutex(HANDLE h, DWORD ms)
{
  DWORD r = WaitForSingleObject(h, ms);
  return r == WAIT_OBJECT_0 || r == 0x80;
}

void *dipo_open_shared(const wchar_t *name, HANDLE *map_out)
{
  HANDLE h = CreateFileMappingW(INVALID_HANDLE_VALUE, 0, PAGE_READWRITE, 0, 0x100, name);
  if (h && GetLastError() != 183) {
    CloseHandle(h);
    h = 0;
  }
  void *p = h ? MapViewOfFile(h, 2, 0, 0, 0) : 0;
  if (!p) {
    if (h) CloseHandle(h);
  } else if (map_out) {
    *map_out = h;
  }
  return p;
}

static u32 find_dipo_pid(void)
{
  static HANDLE (*snap)(DWORD, DWORD);
  static BOOL (*snap_close)(HANDLE), (*proc_first)(HANDLE, void *), (*proc_next)(HANDLE, void *);
  static proc_entry entry;
  static const wchar_t target[] = L"dipo.exe";
  if (!snap) {
    HANDLE th = sys_load_dll("toolhelp.dll");
    HANDLE core = sys_load_dll("coredll.dll");
    fn_open_proc = sys_sym(core, "OpenProcess");
    fn_read_mem = sys_sym(core, "ReadProcessMemory");
    fn_write_mem = sys_sym(core, "WriteProcessMemory");
    snap_close = sys_sym(th, "CloseToolhelp32Snapshot");
    proc_first = sys_sym(th, "Process32First");
    proc_next = sys_sym(th, "Process32Next");
    snap = sys_sym(th, "CreateToolhelp32Snapshot");
  }
  if (!snap || !snap_close || !proc_first || !proc_next || !fn_open_proc || !fn_read_mem || !fn_write_mem) return 0;
  HANDLE h = snap(2u | 0x40000000u, 0);
  if (h == INVALID_HANDLE_VALUE) return 0;
  u32 pid = 0;
  entry.size = sizeof entry;
  for (int ok = proc_first(h, &entry); ok; ok = proc_next(h, &entry)) {
    int i = 0;
    while (target[i] && (entry.exe[i] | 32) == (target[i] | 32)) i++;
    if (!target[i] && !entry.exe[i]) {
      pid = entry.id;
      break;
    }
  }
  snap_close(h);
  return pid;
}

static int verify_code_hash(void)
{
  static u32 chunk[1024];
  u32 hash = 0x811C9DC5u;
  for (u32 addr = DIPO_CODE; addr < DIPO_CODE + DIPO_CODE_LEN; addr += sizeof chunk) {
    if (!dipo_read(addr, chunk, sizeof chunk)) return CARPLAY_LINK_CLOSED;
    for (int i = 0; i < 1024; i++) hash = (hash ^ chunk[i]) * 0x01000193u;
  }
  return hash == DIPO_CODE_FNV ? CARPLAY_LINK_READY : CARPLAY_LINK_UNSUPPORTED;
}

int dipo_attach(void)
{
  dipo_pid = find_dipo_pid();
  if (!dipo_pid) return CARPLAY_LINK_NONE;
  HANDLE h = fn_open_proc(0, 0, dipo_pid);
  if (!h) h = fn_open_proc(0x1F0FFF, 0, dipo_pid);
  sys_lock_enter(&dipo_lock);
  dipo_proc = h;
  sys_lock_leave(&dipo_lock);
  int link = h ? verify_code_hash() : CARPLAY_LINK_CLOSED;
  if (link <= 0) dipo_close();
  return link;
}

int dipo_ipc_used(void)
{
  return ipc_q != 0;
}

int dipo_ipc_news(u32 now)
{
  if (!ipc_q) return 0;
  u32 arg = ipc_q->data[1];
  if (arg != ipc_last_arg) {
    ipc_last_arg = arg;
    ipc_news_at = now | 1u;
  }
  if (!ipc_news_at) return 0;
  if ((int)(now - ipc_news_at) > 100) {
    ipc_news_at = 0;
    return 0;
  }
  return 1;
}

int dipo_clear_connect_mark(void)
{
  connect_attempt_input = connect_stage = 0;
  if (!IPLAYVIEW_CONNECT_MARKER) connect_mark_input = 0;
  if (!connect_mark_input) return 1;
  for (u32 t = GetTickCount(); GetTickCount() - t < 300; Sleep(20)) {
    u32 input, word;
    if (!dipo_read(DIPO_INPUT, &input, 4)) continue;
    if (input == connect_mark_input) {
      if (!dipo_read(input + 0x40, &word, 4)) continue;
      if (word == 3 && connect_saved_word != 3) {
        if (dipo_u32(DIPO_INPUT) != input || !dipo_read(input + 0x40, &word, 4)) continue;
        if (word == 3 && (!dipo_write_u32(input + 0x40, connect_saved_word) ||
            !dipo_read(input + 0x40, &word, 4) || word == 3)) continue;
      }
    }
    connect_mark_input = 0;
    return 1;
  }
  return 0;
}

int dipo_track_connect(int active, u32 now)
{
  if (!active) return 1;
  u32 session = dipo_st.session, input = dipo_st.input;
  if (session < 2 || session > 4) return dipo_clear_connect_mark();
  if (connect_mark_input && connect_mark_input != input) {
    connect_mark_input = 0;
    connect_stage = 0;
  }
  if (session != connect_stage) {
    connect_stage = session;
    connect_stage_at = now;
  }
  if (session == 4 || connect_attempt_input == input || !input) return 1;
  u32 word, current;
  if (!dipo_read(input + 0x40, &word, 4) || dipo_u32(DIPO_INPUT) != input ||
      dipo_u32(DIPO_SESSION) != session || !dipo_read(input + 0x40, &current, 4)) return 1;
  connect_attempt_input = input;
  if (word != current) return 1;
  if (!IPLAYVIEW_CONNECT_MARKER) {
    connect_saved_word = word;
    connect_mark_input = word ? input : 0;
    return 1;
  }
  if (current == 1) return 1;
  if (current != 3 && !dipo_write_u32(input + 0x40, 3)) {
    connect_attempt_input = 0;
    return 1;
  }
  connect_mark_input = input;
  connect_saved_word = word;
  if (dipo_u32(DIPO_INPUT) != input || dipo_u32(DIPO_SESSION) != session) return dipo_clear_connect_mark();
  if (dipo_read(input + 0x40, &word, 4) && word != 3) connect_mark_input = 0;
  return 1;
}

int dipo_connect_ready(u32 now)
{
  if (connect_stage != dipo_st.session) return 0;
  if (connect_stage == 3) return now - connect_stage_at >= 5000;
  if (connect_stage == 4 && connect_mark_input) {
    u32 word;
    u32 waiting = IPLAYVIEW_CONNECT_MARKER ? 3 : connect_saved_word;
    if (!dipo_read(connect_mark_input + 0x40, &word, 4) || word == waiting)
      return now - connect_stage_at >= 5000;
    connect_mark_input = 0;
  }
  return 1;
}

int dipo_reset_after_loss(int active)
{
  int uncertain = active && ((IPLAYVIEW_CONNECT_MARKER && connect_mark_input) || dipo_resized || dipo_taken || dipo_release_pending || input_rect.addr || thread_rect.addr);
  ipc_q = 0;
  ipc_last_arg = ipc_news_at = 0;
  connect_attempt_input = connect_mark_input = connect_stage = 0;
  dipo_taken = dipo_release_pending = dipo_own_status = dipo_resized = 0;
  dipo_pending_echo = 0;
  handoff_screen = 0;
  carplay_busy = 0;
  dipo_owned_input = input_rect.addr = thread_rect.addr = 0;
  dipo_close();
  return uncertain;
}

static int connect_ipc(void)
{
  static wchar_t w[80];
  HANDLE list_map = 0, q_map = 0, wake_h = 0;
  const u8 *tbl = dipo_open_shared(L"UI_FUNCDB_SHAREDINFO_MEMORY", &list_map);
  if (!tbl) return 0;
  tbl += 4;
  int count = *(const int *)(tbl + 0x80), slot = -1;
  for (int i = 0; i < count && i < 40; i++) {
    if (*(const u32 *)(tbl + 0x2888 + 4 * i) == dipo_pid) slot = i;
  }
  if (slot >= 0) wake_h = CreateEventW(0, 0, 0, (const wchar_t *)(tbl + 0x1488 + 128 * slot));
  UnmapViewOfFile(tbl - 4);
  CloseHandle(list_map);
  if (slot < 0 || !wake_h) {
    if (wake_h) CloseHandle(wake_h);
    return 0;
  }
  wsprintfW(w, L"UI_FUNCDB_QUEUE_FUNCTION_%02d", slot);
  volatile ipc_queue *q = dipo_open_shared(w, &q_map);
  if (!q) {
    CloseHandle(wake_h);
    return 0;
  }
  if (q->room != IPC_ROOM) {
    UnmapViewOfFile((const void *)q);
    CloseHandle(q_map);
    CloseHandle(wake_h);
    return 0;
  }
  wsprintfW(w, L"UI_FUNCDB_QUEUE_SYNC_FUNCTION_%02d", slot);
  HANDLE lock_h = CreateMutexW(0, 0, w);
  wsprintfW(w, L"UI_FUNCDB_SERVER_FUNCWAIT_%02d", slot);
  HANDLE ev_h = CreateEventW(0, 0, 0, w);
  if (!lock_h || !ev_h) {
    if (lock_h) CloseHandle(lock_h);
    if (ev_h) CloseHandle(ev_h);
    UnmapViewOfFile((const void *)q);
    CloseHandle(q_map);
    CloseHandle(wake_h);
    return 0;
  }
  ipc_wake = wake_h;
  ipc_mutex = lock_h;
  ipc_event = ev_h;
  ipc_q = q;
  ipc_last_arg = q->data[1];
  ipc_news_at = 0;
  return 1;
}

int dipo_notify_screen(u32 status, u32 expected, int (*allow)(void))
{
  if (!ipc_q && !connect_ipc()) return 0;
  u32 started = GetTickCount();
  for (int i = 0; i < 100; i++) {
    if (GetTickCount() - started > 1000 || (status == SAID_CARPLAY && !allow()) || dipo_u32(DIPO_STATUS) != expected) return 0;
    u32 put = ipc_q->put, st = ipc_q->state;
    Sleep(5);
    if (st != IPC_FREE || ipc_q->state != IPC_FREE || ipc_q->put != put || !dipo_wait_mutex(ipc_mutex, 200)) continue;
    if ((status == SAID_CARPLAY && !allow()) || dipo_u32(DIPO_STATUS) != expected) {
      ReleaseMutex(ipc_mutex);
      return 0;
    }
    int ours = ipc_q->state == IPC_FREE && ipc_q->put == put;
    if (ours) {
      ipc_q->got = 0;
      ipc_q->data[0] = 0;
      ipc_q->data[1] = status;
      ipc_last_arg = status;
      ipc_q->put = 8;
      __sync_synchronize();
      ipc_q->state = IPC_CALLED;
      SetEvent(ipc_event);
      SetEvent(ipc_wake);
    }
    ReleaseMutex(ipc_mutex);
    if (!ours) continue;
    u32 t = GetTickCount();
    while (ipc_q->state < 3 && GetTickCount() - t < 2000) Sleep(1);
    st = ipc_q->state;
    if (!dipo_wait_mutex(ipc_mutex, 1000)) return 0;
    ipc_q->state = IPC_FREE;
    ReleaseMutex(ipc_mutex);
    SetEvent(ipc_event);
    return st == IPC_DONE;
  }
  return 0;
}

static u32 resolve_told_screen(u32 client_told)
{
  if (!dipo_screens_addr) {
    u32 imp = 0;
    if (dipo_read(DIPO_UI_IMPORT, &imp, 4) && imp) {
      u32 lib = imp - DIPO_UI_OFFSET;
      if (!(lib & 0xFFFu)) dipo_screens_addr = lib + DIPO_SCREENS_OFFSET;
    }
  }
  u32 list = dipo_screens_addr ? dipo_u32(dipo_screens_addr) : 0;
  u32 first = 0;
  if (list) {
    u32 hdr[9];
    if (dipo_read(list, hdr, sizeof hdr) && (hdr[0] & 0xFFFFu) == 0x0156u && hdr[7] && hdr[8]) {
      first = dipo_u32(hdr[8]);
    }
  }
  return first ? first : client_told;
}

int dipo_poll(int refused)
{
  u32 globals[25];
  if (!dipo_read(DIPO_CLIENT, globals, 0x62)) return 0;
  u32 client = globals[0];
  u32 client_told = 0;
  dipo_st.settings = 0;
  if (client) {
    u32 cli[5];
    if (dipo_read(client + 0x2C, cli, sizeof cli)) {
      client_told = cli[0];
      dipo_st.settings = cli[4] ? cli[4] + 0x60 : 0;
    }
  }
  dipo_st.told = resolve_told_screen(client_told);
  dipo_st.session = globals[1];
  dipo_st.screen = globals[7];
  dipo_st.input = globals[8];
  if (!dipo_read(DIPO_STATUS, &dipo_st.status, 4)) dipo_st.status = ~0u;
  if (dipo_pending_echo) {
    if (dipo_status_available(dipo_st.status) && dipo_st.status != (u32)dipo_pending_echo) dipo_pending_echo = 0;
    else if (!dipo_status_available(dipo_st.status) && GetTickCount() - pending_echo_at >= 3000) dipo_pending_echo = 0;
  }
  dipo_st.stream = ((const u8 *)globals)[0x61];
  dipo_st.owner = dipo_st.screen ? dipo_u32(dipo_st.screen + 0x1C) : 0;
  if (handoff_screen != dipo_st.screen || (dipo_st.owner != OWNER_LENT && dipo_st.owner != OWNER_CALL) ||
      (dipo_st.status <= SAID_OTHER && !dipo_status_available(dipo_st.status))) handoff_screen = 0;
  if (handoff_screen && dipo_st.status == SAID_CARPLAY && GetTickCount() - handoff_at >= 500 &&
      dipo_u32(handoff_screen + 0x58) == SAID_CARPLAY && dipo_st.input &&
      dipo_u32(dipo_st.input + 0x38) == 1 && (dipo_st.stream || GetTickCount() - handoff_at >= 3000)) {
    handoff_screen = 0;
    dipo_pending_echo = 0;
  }
  carplay_busy = !dipo_status_available(dipo_st.status) || dipo_pending_echo || handoff_screen;
  __sync_synchronize();
  int phone = dipo_st.session == 3 || dipo_st.session == 4;
  carplay_link = refused ? CARPLAY_LINK_CLOSED : (phone ? CARPLAY_LINK_PHONE : CARPLAY_LINK_READY);
  return 1;
}

static int classify_geom(const u32 *v, int n)
{
  if (!memcmp(v, stock_geom, 4u * (u32)n)) return 0;
  if (!memcmp(v, full_geom, 4u * (u32)(n < 5 ? n : 5)) && (n < 6 || v[5] == FRAME_RATE || v[5] == 30)) return 1;
  return -1;
}

int dipo_apply_sizes(int on, int allow_now)
{
  u32 cur[6], told_blk[6], next_g[4], rate = FRAME_RATE;
  if (!dipo_st.settings || !dipo_read(dipo_st.settings, cur, sizeof cur)) return DIPO_SIZE_ERR;
  int has = classify_geom(cur, 6), next = has;
  if (dipo_st.told) {
    if (!dipo_read(dipo_st.told + 0x10, told_blk, sizeof told_blk)) return DIPO_SIZE_ERR;
    rate = told_blk[0];
    next = classify_geom(told_blk + 2, 4);
  }
  if (has < 0 || next < 0 || (rate != FRAME_RATE && rate != 30)) return DIPO_SIZE_ERR;
  if (on && (!allow_now || carplay_busy || dipo_u32(DIPO_STATUS) != dipo_st.status)) return DIPO_SIZE_RETRY;
  int visible_full = on;
  if (on && dipo_st.session > 1 && dipo_st.told) {
    visible_full = carplay_w == FULL_W ? (carplay_h == FULL_H) : has;
  }
  const u32 *future = on ? full_geom : stock_geom;
  const u32 *visible = visible_full ? full_geom : stock_geom;
  int ok = 1;
  if (dipo_st.told && (next != on || rate != FRAME_RATE)) {
    dipo_resized = 1;
    ok = (next == on || dipo_write(dipo_st.told + 0x18, future, sizeof next_g)) &&
         (rate == FRAME_RATE || dipo_write_u32(dipo_st.told + 0x10, FRAME_RATE)) &&
         dipo_read(dipo_st.told + 0x18, next_g, sizeof next_g) &&
         !memcmp(next_g, future, sizeof next_g) &&
         dipo_u32(dipo_st.told + 0x10) == FRAME_RATE;
    if (!ok && on) return DIPO_SIZE_ERR;
  }
  if (memcmp(cur, visible, sizeof cur)) {
    dipo_resized = 1;
    if (!dipo_write(dipo_st.settings, visible, sizeof cur) ||
        !dipo_read(dipo_st.settings, cur, sizeof cur) ||
        memcmp(cur, visible, sizeof cur)) return DIPO_SIZE_ERR;
  }
  if (!ok) return DIPO_SIZE_ERR;
  return on ? (visible_full ? 2 : 1) : 0;
}

static int write_rect_have(saved_rect *r, u32 addr, const u32 *cur, const u32 *rect)
{
  u32 v[4];
  if (r->addr && r->addr != addr) return 0;
  if (!memcmp(cur, rect, sizeof v)) return 1;
  if (!r->addr) {
    r->addr = addr;
    memcpy(r->saved, cur, sizeof v);
  }
  memcpy(r->written, rect, sizeof v);
  return dipo_write(addr, rect, sizeof v) && dipo_read(addr, v, sizeof v) && !memcmp(v, rect, sizeof v);
}

static int write_rect(saved_rect *r, u32 addr, const u32 *rect)
{
  u32 v[4];
  if ((r->addr && r->addr != addr) || !dipo_read(addr, v, sizeof v)) return 0;
  return write_rect_have(r, addr, v, rect);
}

static int restore_rect(saved_rect *r, u32 addr)
{
  u32 v[4];
  if (!r->addr) return 1;
  if (r->addr != addr || !dipo_read(addr, v, sizeof v)) return 0;
  if (!memcmp(v, r->saved, sizeof v)) return 1;
  return !memcmp(v, r->written, sizeof v) &&
         dipo_write(addr, r->saved, sizeof v) &&
         dipo_read(addr, v, sizeof v) &&
         !memcmp(v, r->saved, sizeof v);
}

int dipo_restore_touch_rects(void)
{
  if (!input_rect.addr && !thread_rect.addr) return 1;
  u32 input = 0, thread = 0, session = 0, again = 0;
  int ok = 0;
  if (dipo_read(DIPO_INPUT, &input, 4) && input && input == dipo_owned_input) {
    ok = restore_rect(&input_rect, input + 0xC);
    if (thread_rect.addr) {
      int got = dipo_read(input + 8, &thread, 4);
      if (!got) got = dipo_read(DIPO_INPUT, &again, 4) && again == input && dipo_read(input + 8, &thread, 4);
      if (!got) ok = 0;
      else if (!thread) ok &= dipo_read(DIPO_SESSION, &session, 4) && session <= 1;
      else ok &= restore_rect(&thread_rect, thread + 0xF0);
    }
  }
  dipo_owned_input = input_rect.addr = thread_rect.addr = 0;
  return ok;
}

int dipo_place_touch_rects(const u32 rect[4], int allow_now)
{
  u32 input, inp[13];
  if (!dipo_read(DIPO_INPUT, &input, 4)) input = dipo_u32(DIPO_INPUT);
  if (!allow_now || carplay_busy || dipo_u32(DIPO_STATUS) != dipo_st.status) return -1;
  if (!input || input != dipo_st.input || !dipo_read(input + 8, inp, sizeof inp)) return 0;
  if ((input_rect.addr || thread_rect.addr) && input != dipo_owned_input) return 0;
  dipo_owned_input = input;
  u32 thread = inp[0], en = inp[12];
  if (!thread || !write_rect_have(&input_rect, input + 0xC, inp + 1, rect) || !write_rect(&thread_rect, thread + 0xF0, rect)) return 0;
  if (en) return 1;
  if (!allow_now || carplay_busy || dipo_u32(DIPO_STATUS) != dipo_st.status) return -1;
  return dipo_write_u32(input + 0x38, 1) && dipo_u32(input + 0x38) == 1;
}

int dipo_wait_status(u32 target)
{
  for (u32 t = GetTickCount(); GetTickCount() - t < 3000; Sleep(5)) {
    u32 st = 0;
    if (!dipo_read(DIPO_STATUS, &st, 4) || !dipo_status_available(st)) {
      pending_echo_at = GetTickCount();
      dipo_pending_echo = (int)target;
      carplay_busy = 1;
      return 0;
    }
    if (target == SAID_CARPLAY && dipo_st.screen) {
      u32 owner = dipo_u32(dipo_st.screen + 0x1C);
      if (owner == OWNER_LENT || owner == OWNER_CALL) {
        handoff_screen = dipo_st.screen;
        handoff_at = GetTickCount();
        if (st != target) {
          pending_echo_at = GetTickCount();
          dipo_pending_echo = (int)target;
        }
        carplay_busy = 1;
        return 0;
      }
    }
    if (st == target) return 1;
  }
  return 0;
}

static int reconcile_handoff(u32 owner)
{
  u32 expected = dipo_prev_status;
  for (int attempt = 0; ; attempt++) {
    u32 menu, screen, current_owner, status;
    if (!dipo_read(dipo_st.screen + 0x58, &menu, 4) || !dipo_read(DIPO_SCREEN, &screen, 4)) return -1;
    if (screen != dipo_st.screen) return 0;
    if (!dipo_read(screen + 0x1C, &current_owner, 4) || !dipo_read(DIPO_STATUS, &status, 4)) return -1;
    if (status != expected || status == menu || menu > SAID_OTHER) return 0;
    if (!attempt && (current_owner != owner || (menu != SAID_CAMERA && menu != SAID_CALL && menu != SAID_OFF))) return 0;
    if (attempt == 3 || !dipo_write_u32(DIPO_STATUS, menu)) return -1;
    expected = menu;
  }
}

int dipo_claim_display(int (*allow)(void))
{
  static const u8 one = 1;
  dipo_prev_status = dipo_st.status;
  if (!allow() || carplay_busy || dipo_u32(DIPO_STATUS) != dipo_prev_status || !dipo_st.screen || !dipo_st.input) return 0;
  if (!dipo_write_u32(dipo_st.screen + 0x1C, OWNER_PHONE)) return 0;
  if (!dipo_write_u32(DIPO_ASK_KIND, 0) ||
      !dipo_write(DIPO_ASK_NOT, &zero_byte, 1) ||
      !dipo_write(DIPO_ASK, &one, 1) ||
      !dipo_notify_screen(SAID_CARPLAY, dipo_prev_status, allow)) {
    dipo_write(DIPO_ASK, &zero_byte, 1);
    if (dipo_u32(DIPO_SCREEN) == dipo_st.screen && dipo_u32(dipo_st.screen + 0x1C) == OWNER_PHONE) {
      dipo_write_u32(dipo_st.screen + 0x1C, dipo_st.owner);
    }
    return 0;
  }
  dipo_taken = dipo_release_pending = dipo_own_status = 1;
  if (!dipo_wait_status(SAID_CARPLAY)) return 0;
  if (dipo_u32(DIPO_STATUS) != SAID_CARPLAY ||
      !dipo_write_u32(DIPO_STATUS, dipo_prev_status)) return 0;
  u32 status, owner;
  if (!dipo_read(DIPO_STATUS, &status, 4) || status != dipo_prev_status) return 0;
  dipo_own_status = 0;
  if (dipo_u32(DIPO_SCREEN) != dipo_st.screen || !dipo_read(dipo_st.screen + 0x1C, &owner, 4)) return 0;
  if (owner == OWNER_LENT || owner == OWNER_CALL) {
    dipo_taken = 0;
    carplay_busy = 1;
    handoff_screen = dipo_st.screen;
    handoff_at = GetTickCount();
    return reconcile_handoff(owner);
  }
  dipo_st.status = dipo_prev_status;
  return 1;
}

int dipo_display_released(void)
{
  u32 screen = 0, owner = 0;
  u8 stream = 1;
  return dipo_read(DIPO_SCREEN, &screen, 4) && screen && screen == dipo_st.screen &&
         dipo_read(screen + 0x1C, &owner, 4) && owner < OWNER_PHONE &&
         dipo_read(DIPO_STREAM, &stream, 1) && !stream;
}

static int always_allow(void) { return 1; }

static int wait_display_released(u32 ms)
{
  for (u32 t = GetTickCount(); ; Sleep(10)) {
    if (dipo_display_released()) return 1;
    if (GetTickCount() - t >= ms) return 0;
  }
}

int dipo_release_display(void)
{
  int had_view = dipo_taken, had_own = dipo_own_status;
  if (!had_view && !dipo_release_pending) return 1;
  dipo_taken = dipo_release_pending = dipo_own_status = 0;
  if (!dipo_st.screen || dipo_u32(DIPO_SCREEN) != dipo_st.screen ||
      !dipo_read(DIPO_STATUS, &dipo_st.status, 4) ||
      !dipo_read(dipo_st.screen + 0x1C, &dipo_st.owner, 4)) return 0;
  if (dipo_st.status == SAID_CARPLAY) return (!dipo_pending_echo && !had_own) || dipo_display_released();
  if (!had_view || dipo_st.status != dipo_prev_status || !dipo_status_available(dipo_st.status)) {
    return dipo_status_available(dipo_st.status) ? wait_display_released(1500) : dipo_display_released();
  }
  if (!dipo_write(DIPO_ASK, &zero_byte, 1)) return 0;
  if (dipo_st.owner < OWNER_PHONE || dipo_u32(DIPO_STATUS) != dipo_prev_status) return dipo_display_released();
  if (!dipo_write_u32(DIPO_STATUS, SAID_CARPLAY)) return 0;
  u32 cur_st = 0;
  if (!dipo_notify_screen(SAID_OTHER, SAID_CARPLAY, always_allow) || !dipo_wait_status(SAID_OTHER)) {
    if (!dipo_read(DIPO_STATUS, &cur_st, 4)) return 0;
    if (cur_st == SAID_CARPLAY) {
      dipo_write_u32(DIPO_STATUS, dipo_prev_status);
      return 0;
    }
    return dipo_status_available(cur_st) ? wait_display_released(1500) : dipo_display_released();
  }
  if (!dipo_read(DIPO_STATUS, &cur_st, 4)) return 0;
  if (cur_st == SAID_OTHER && (!dipo_write_u32(DIPO_STATUS, dipo_prev_status) || dipo_u32(DIPO_STATUS) != dipo_prev_status)) return 0;
  return wait_display_released(1500);
}
