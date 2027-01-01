#include "dipo.h"

enum {
  DIPO_CODE = 0x1E000,
  DIPO_CODE_LEN = 0x1A000,
  DIPO_CODE_SUM = 0x4971FD1F,
  DIPO_UI_IMPORT = 0xBF124,
  DIPO_UI_OFFSET = 0x730E8,
  DIPO_SCREENS_OFFSET = 0xA24FC,
  OWNER_STREAM_STOP_MS = 500,
  FRAME_RATE = 60,
  NO_LOAN = 99
};

typedef struct {
  DWORD size, usage, id, heap, module, threads, parent;
  LONG priority;
  DWORD flags;
  wchar_t exe[260];
  DWORD base, key;
} proc_entry;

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

static HANDLE dipo_proc, candidate;
static HANDLE owner_mutex;
static sys_lock dipo_lock;
static u32 dipo_pid;
static u32 dipo_screens_addr;
static u32 pending_echo_at, handoff_screen, handoff_at;
static u32 claimed_screen;
static u32 loan_word = NO_LOAN, loan_input;
static int loan_echo, ipc_words_stay;
static u32 full_input;
static int offered_full;
static struct {
  u32 screen, input, session;
  int restored, confirmed;
} pending_start;
static int unanswered_start;
static HANDLE (*fn_open_proc)(DWORD, BOOL, DWORD);
static BOOL (*fn_read_mem)(HANDLE, const void *, void *, DWORD, DWORD *);
static BOOL (*fn_write_mem)(HANDLE, void *, const void *, DWORD, DWORD *);

static ipc_link ipc;
static u32 ipc_last_arg, ipc_news_at;
static u32 connect_read_input, connect_word, connect_stage, connect_stage_at;
static u32 connect_screen, connect_input, connect_client, connect_wait_ms;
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

int dipo_read_process(HANDLE process, u32 addr, void *dst, u32 n)
{
  DWORD got = 0;
  return fn_read_mem(process, (const void *)addr, dst, n, &got) && got == n;
}

int dipo_write_process(HANDLE process, u32 addr, const void *src, u32 n)
{
  DWORD put = 0;
  return fn_write_mem(process, (void *)addr, src, n, &put) && put == n;
}

u32 dipo_code_sum(HANDLE process, u32 at, u32 words)
{
  u32 sum = 0x811C9DC5u, code[120];
  if (!dipo_read_process(process, at, code, 4 * words)) return 0;
  for (u32 i = 0; i < words; i++) sum = (sum ^ code[i]) * 0x01000193u;
  return sum;
}

int dipo_read(u32 addr, void *dst, u32 n)
{
  sys_lock_enter(&dipo_lock);
  int ok = dipo_proc && dipo_read_process(dipo_proc, addr, dst, n);
  sys_lock_leave(&dipo_lock);
  return ok;
}

HANDLE dipo_process(void)
{
  sys_lock_enter(&dipo_lock);
  HANDLE h = dipo_proc;
  sys_lock_leave(&dipo_lock);
  return h;
}

u32 dipo_u32(u32 addr)
{
  u32 v = 0;
  return dipo_read(addr, &v, 4) ? v : 0;
}

int dipo_write(u32 addr, const void *src, u32 n)
{
  sys_lock_enter(&dipo_lock);
  int ok = dipo_proc && dipo_write_process(dipo_proc, addr, src, n);
  sys_lock_leave(&dipo_lock);
  return ok;
}

int dipo_write_u32(u32 addr, u32 v)
{
  return dipo_write(addr, &v, 4);
}

static void dipo_end_loan(void);

void dipo_close(void)
{
  HANDLE h;
  for (int i = 0; loan_word != NO_LOAN && i < 15; i++) {
    if (i) Sleep(20);
    dipo_end_loan();
  }
  loan_word = NO_LOAN;
  if (candidate) CloseHandle(candidate);
  candidate = 0;
  sys_lock_enter(&dipo_lock);
  h = dipo_proc;
  dipo_proc = 0;
  sys_lock_leave(&dipo_lock);
  dipo_screens_addr = 0;
  if (h) CloseHandle(h);
}

void dipo_release_owner(void)
{
  dipo_end_loan();
  if (owner_mutex) {
    CloseHandle(owner_mutex);
    owner_mutex = 0;
  }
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
  if (p) *map_out = h;
  else if (h) CloseHandle(h);
  return p;
}

static int wname_eq_ci(const wchar_t *a, const wchar_t *b)
{
  int i = 0;
  while (a[i] && (a[i] | 32) == (b[i] | 32)) i++;
  return !a[i] && !b[i];
}

static u32 find_program(const wchar_t *target, int *rival_out)
{
  static HANDLE (*snap)(DWORD, DWORD);
  static BOOL (*snap_close)(HANDLE), (*proc_first)(HANDLE, void *), (*proc_next)(HANDLE, void *);
  proc_entry entry;
  static const wchar_t rival_exe[] = L"lysview.exe";
  *rival_out = 0;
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
    if (wname_eq_ci(target, entry.exe)) pid = entry.id;
    if (wname_eq_ci(rival_exe, entry.exe)) *rival_out = 1;
  }
  snap_close(h);
  return pid;
}

static u32 find_dipo_pid(int *rival_out)
{
  return find_program(L"dipo.exe", rival_out);
}

HANDLE dipo_open_program(const wchar_t *exe, u32 *pid)
{
  int rival;
  return (*pid = find_program(exe, &rival)) ? fn_open_proc(0, 0, *pid) : 0;
}

static int acquire_owner_mutex(void)
{
  if (owner_mutex) return 1;
  SetLastError(0);
  HANDLE h = CreateMutexW(0, 0, L"CarPlayCoreOwner");
  if (!h) return 0;
  if (GetLastError() == 183) {
    CloseHandle(h);
    return 0;
  }
  owner_mutex = h;
  return 1;
}

static int verify_code(HANDLE process)
{
  static const u32 places[] = {
    DIPO_STATUS, DIPO_CLIENT, DIPO_SESSION, DIPO_ASK_KIND, DIPO_SCREEN, DIPO_INPUT, DIPO_ASK, DIPO_ASK_NOT, DIPO_STREAM
  };
  enum { PLACES = sizeof places / sizeof places[0] };
  static u32 chunk[1024];
  u32 sum = 0x811C9DC5u, seen = 0;
  for (u32 addr = DIPO_CODE; addr < DIPO_CODE + DIPO_CODE_LEN; addr += sizeof chunk) {
    if (!dipo_read_process(process, addr, chunk, sizeof chunk)) return CARPLAY_LINK_CLOSED;
    for (int i = 0; i < 1024; i++) {
      sum = (sum ^ chunk[i]) * 0x01000193u;
      for (int k = 0; k < PLACES; k++) seen |= (u32)(chunk[i] == places[k]) << k;
    }
  }
  if (sum != DIPO_CODE_SUM || seen != (1u << PLACES) - 1) return CARPLAY_LINK_UNSUPPORTED;
  dipo_screens_addr = 0;
  return CARPLAY_LINK_READY;
}

int dipo_rival_running(void)
{
  int rival;
  find_dipo_pid(&rival);
  return rival;
}

static int open_verified(u32 pid, int discover, HANDLE *out)
{
  HANDLE h = fn_open_proc(0, 0, pid);
  if (!h && !discover) h = fn_open_proc(0x1F0FFF, 0, pid);
  if (!h) return CARPLAY_LINK_CLOSED;
  int link = verify_code(h);
  if (link == CARPLAY_LINK_READY) *out = h;
  else CloseHandle(h);
  return link;
}

int dipo_discover(void)
{
  if (!candidate) {
    int rival;
    u32 pid = find_dipo_pid(&rival);
    if (!pid || rival || open_verified(pid, 1, &candidate) != CARPLAY_LINK_READY) return CARPLAY_LINK_NONE;
    dipo_pid = pid;
  }
  u32 session;
  if (!dipo_read_process(candidate, DIPO_SESSION, &session, 4)) {
    dipo_close();
    return CARPLAY_LINK_NONE;
  }
  return session == 3 || session == 4 ? CARPLAY_LINK_PHONE : CARPLAY_LINK_READY;
}

int dipo_attach(void)
{
  int rival;
  u32 pid = find_dipo_pid(&rival);
  if (rival || !pid || !acquire_owner_mutex()) {
    if (candidate) dipo_close();
    return rival || pid ? CARPLAY_LINK_RIVAL : CARPLAY_LINK_NONE;
  }
  if (dipo_pid && pid != dipo_pid) {
    dipo_forget();
    ring_forget();
  }
  if (dipo_proc) return CARPLAY_LINK_READY;
  dipo_pid = pid;
  HANDLE h = candidate;
  candidate = 0;
  if (!h) {
    int link = open_verified(pid, 0, &h);
    if (link != CARPLAY_LINK_READY) {
      dipo_release_owner();
      return link;
    }
  }
  sys_lock_enter(&dipo_lock);
  dipo_proc = h;
  sys_lock_leave(&dipo_lock);
  return CARPLAY_LINK_READY;
}

int dipo_ended(void)
{
  return !WaitForSingleObject(dipo_proc, 0);
}

int dipo_full_phone(void)
{
  return dipo_st.input && dipo_st.input == full_input;
}

int dipo_ipc_news(u32 now)
{
  if (!ipc.q) return 0;
  u32 arg = ipc.q->data[1];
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

void dipo_clear_connect(void)
{
  connect_read_input = connect_word = connect_stage = 0;
}

void dipo_track_connect(u32 now, int stabilize)
{
  u32 session = dipo_st.session, input = dipo_st.input, word, again;
  if (session < 2 || session > 4) {
    dipo_clear_connect();
    return;
  }
  if (session != connect_stage || connect_screen != dipo_st.screen || connect_input != input ||
      connect_client != dipo_st.client) {
    if (connect_input != input) connect_word = 0;
    connect_stage = session;
    connect_screen = dipo_st.screen;
    connect_input = input;
    connect_client = dipo_st.client;
    connect_stage_at = now;
    connect_wait_ms = stabilize && session == 4 ? 1000 : 0;
  }
  if (session == 4 || connect_read_input == input || !input ||
      !dipo_read(input + 0x40, &word, 4) || dipo_u32(DIPO_INPUT) != input ||
      dipo_u32(DIPO_SESSION) != session || !dipo_read(input + 0x40, &again, 4)) return;
  connect_read_input = input;
  if (word == again) connect_word = word;
}

int dipo_connect_ready(u32 now)
{
  if (connect_stage != dipo_st.session) return 0;
  if (connect_stage == 3) return now - connect_stage_at >= 5000;
  if (connect_wait_ms && (now - connect_stage_at < connect_wait_ms ||
      (dipo_st.owner != OWNER_CAR && dipo_st.owner != OWNER_PHONE))) return 0;
  if (connect_stage == 4 && connect_word) {
    u32 word;
    if (!dipo_read(connect_input + 0x40, &word, 4) || word == connect_word)
      return now - connect_stage_at >= 5000;
    connect_word = 0;
  }
  return 1;
}

static void finish_start(int reconciled)
{
  if (!reconciled && pending_start.screen && !pending_start.confirmed) unanswered_start = 1;
  pending_start.screen = 0;
}

void dipo_forget(void)
{
  loan_word = NO_LOAN;
  if (ipc.q) {
    UnmapViewOfFile((const void *)ipc.q);
    ipc.q = 0;
    CloseHandle(ipc.map);
    CloseHandle(ipc.mutex);
    CloseHandle(ipc.event);
    CloseHandle(ipc.wake);
  }
  pending_start.screen = unanswered_start = 0;
  ipc_last_arg = ipc_news_at = 0;
  dipo_clear_connect();
  dipo_taken = dipo_release_pending = dipo_own_status = dipo_resized = 0;
  dipo_pending_echo = 0;
  handoff_screen = 0;
  claimed_screen = 0;
  full_input = offered_full = 0;
  carplay_busy = carplay_size = 0;
  dipo_owned_input = input_rect.addr = thread_rect.addr = 0;
  dipo_close();
}

int dipo_open_queue(u32 pid, ipc_link *to)
{
  wchar_t w[80];
  HANDLE list_map = 0, q_map = 0, wake_h = 0;
  const u8 *tbl = dipo_open_shared(L"UI_FUNCDB_SHAREDINFO_MEMORY", &list_map);
  if (!tbl) return 0;
  tbl += 4;
  int count = *(const int *)(tbl + 0x80), slot = -1;
  for (int i = 0; i < count && i < 40; i++) {
    if (*(const u32 *)(tbl + 0x2888 + 4 * i) == pid) slot = i;
  }
  if (slot >= 0) wake_h = CreateEventW(0, 0, 0, (const wchar_t *)(tbl + 0x1488 + 128 * slot));
  UnmapViewOfFile(tbl - 4);
  CloseHandle(list_map);
  volatile ipc_queue *q = 0;
  HANDLE lock_h = 0, ev_h = 0;
  if (wake_h) {
    wsprintfW(w, L"UI_FUNCDB_QUEUE_FUNCTION_%02d", slot);
    q = dipo_open_shared(w, &q_map);
  }
  if (q && q->room == IPC_ROOM) {
    wsprintfW(w, L"UI_FUNCDB_QUEUE_SYNC_FUNCTION_%02d", slot);
    lock_h = CreateMutexW(0, 0, w);
    wsprintfW(w, L"UI_FUNCDB_SERVER_FUNCWAIT_%02d", slot);
    ev_h = CreateEventW(0, 0, 0, w);
  }
  if (!lock_h || !ev_h) {
    if (lock_h) CloseHandle(lock_h);
    if (ev_h) CloseHandle(ev_h);
    if (q) {
      UnmapViewOfFile((const void *)q);
      CloseHandle(q_map);
    }
    if (wake_h) CloseHandle(wake_h);
    return 0;
  }
  *to = (ipc_link){ q, q_map, lock_h, ev_h, wake_h };
  return 1;
}

static int connect_ipc(void)
{
  if (!dipo_open_queue(dipo_pid, &ipc)) return 0;
  ipc_last_arg = ipc.q->data[1];
  ipc_news_at = 0;
  return 1;
}

static int factory_ready(const dipo_state *source, u32 status);

static int is_taken(u32 word)
{
  return word <= SAID_POPUP && !dipo_status_available(word);
}

int dipo_cover_last(void)
{
  return ipc_words_stay && ipc.q && ipc.q->data[0] >> 16 && !(ipc.q->data[0] & 0xFFFF) && is_taken(ipc.q->data[1]);
}

static void hand_over(const u32 *words, u32 n)
{
  ipc.q->got = 0;
  for (u32 i = 0; i < n; i++) ipc.q->data[i] = words[i];
  ipc_last_arg = words[1];
  ipc.q->put = 4 * n;
  __sync_synchronize();
  ipc.q->state = IPC_CALLED;
  SetEvent(ipc.event);
  SetEvent(ipc.wake);
}

static u32 wait_answer(void)
{
  for (u32 t = GetTickCount(); ipc.q->state < IPC_ANSWERED && GetTickCount() - t < 2000;) Sleep(1);
  return ipc.q->state;
}

static int free_queue(void)
{
  if (!dipo_wait_mutex(ipc.mutex, 1000)) return 0;
  ipc.q->state = IPC_FREE;
  ReleaseMutex(ipc.mutex);
  SetEvent(ipc.event);
  return 1;
}

void dipo_end_left_call(u32 now)
{
  enum { LEFT_MS = 2000 };
  static int settled;
  static u32 since;
  if (settled) return;
  if (!ipc.q) since = 0;
  if ((!ipc.q && !connect_ipc()) || ipc.q->state == IPC_FREE) settled = 1;
  else if (ipc.q->state < IPC_ANSWERED) since = 0;
  else if (!since) since = now | 1;
  else if ((int)(now - since) >= LEFT_MS && dipo_wait_mutex(ipc.mutex, 0)) {
    if (ipc.q->state >= IPC_ANSWERED) {
      ipc.q->state = IPC_FREE;
      SetEvent(ipc.event);
    }
    ReleaseMutex(ipc.mutex);
    settled = 1;
  }
}

static int may_end_loan(void) { return !dipo_cover_last(); }

static int notify_screen(u32 status, u32 expected, int (*allow)(void), int *staged, const dipo_state *factory)
{
  if (!ipc.q && !connect_ipc()) return 0;
  u32 started = GetTickCount();
  for (int i = 0; i < 100; i++) {
    if (GetTickCount() - started > 1000 || !allow() || dipo_u32(DIPO_STATUS) != expected) return 0;
    u32 put = ipc.q->put, st = ipc.q->state;
    Sleep(5);
    if (st != IPC_FREE || ipc.q->state != IPC_FREE || ipc.q->put != put || !dipo_wait_mutex(ipc.mutex, 200)) continue;
    int go = !dipo_cover_last() && allow() && dipo_u32(DIPO_STATUS) == expected && (!staged || allow());
    int ours = ipc.q->state == IPC_FREE && ipc.q->put == put;
    if (go && factory) {
      go = ours && factory_ready(factory, SAID_CARPLAY) && allow() && dipo_write_u32(DIPO_STATUS, SAID_OTHER);
      if (go) {
        *staged = 1;
        go = factory_ready(factory, SAID_OTHER) && allow();
      }
    }
    if (go && ours && staged && expected != SAID_CARPLAY) {
      go = dipo_write_u32(DIPO_STATUS, SAID_CARPLAY);
      if (go) {
        *staged = 1;
        go = allow();
      }
    }
    if (go && ours) hand_over((const u32[]){ 0, status }, 2);
    ReleaseMutex(ipc.mutex);
    if (!go) return 0;
    if (!ours) continue;
    st = wait_answer();
    if (st == IPC_DONE && status && !ipc.q->data[0] && ipc.q->data[1] == status) ipc_words_stay = 1;
    if (!factory && allow != may_end_loan && st == IPC_DONE && status == SAID_CARPLAY) {
      dipo_taken = dipo_release_pending = dipo_own_status = 1;
      finish_start(0);
      pending_start.confirmed = 0;
      pending_start.screen = dipo_st.screen;
      claimed_screen = dipo_st.screen;
      pending_start.input = dipo_st.input;
      pending_start.session = dipo_st.session;
      pending_start.restored = 0;
    }
    return free_queue() && st == IPC_DONE;
  }
  return 0;
}

int dipo_notify_screen(u32 status, u32 expected, int (*allow)(void))
{
  return notify_screen(status, expected, allow, 0, 0);
}

int dipo_start_unanswered(void)
{
  return unanswered_start;
}

static u32 resolve_told_screen(u32 client_told)
{
  if (!dipo_screens_addr) {
    u32 imp;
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

static void update_pending_echo(void)
{
  if (dipo_pending_echo) {
    if (dipo_status_available(dipo_st.status) && dipo_st.status != (u32)dipo_pending_echo) dipo_pending_echo = 0;
    else if (!dipo_status_available(dipo_st.status) && GetTickCount() - pending_echo_at >= 3000) dipo_pending_echo = 0;
  }
}

static int read_status(u32 *out)
{
  u32 status;
  if (!dipo_read(DIPO_STATUS, &status, 4)) return 0;
  *out = loan_word != NO_LOAN && status == SAID_CARPLAY ? loan_word : status;
  return 1;
}

void dipo_poll_cover(void)
{
  if (!read_status(&dipo_st.status)) return;
  update_pending_echo();
  carplay_busy = !dipo_status_available(dipo_st.status) || dipo_pending_echo;
}

static int read_touch_rects(u32 expected, u32 inp[13], u32 cur[4])
{
  u32 input;
  if (!dipo_read(DIPO_INPUT, &input, 4)) return DIPO_UNAVAILABLE;
  if (!input || input != expected || ((input_rect.addr || thread_rect.addr) && input != dipo_owned_input)) return 0;
  if (!dipo_read(input + 8, inp, 13 * sizeof *inp)) return DIPO_UNAVAILABLE;
  u32 thread = inp[0];
  if (!thread || (thread_rect.addr && thread_rect.addr != thread + 0xF0)) return 0;
  if (!dipo_read(thread + 0xF0, cur, 4 * sizeof *cur)) return DIPO_UNAVAILABLE;
  return 1;
}

static int read_identity(dipo_state *out, const dipo_state *expected)
{
  u32 globals[25];
  if (!dipo_read(DIPO_CLIENT, globals, 0x62)) return 0;
  u32 client_told = 0;
  out->client = globals[0];
  out->session = globals[1];
  out->screen = globals[7];
  out->input = globals[8];
  out->stream = ((const u8 *)globals)[0x61];
  if (expected && (out->client != expected->client || out->session != expected->session ||
                  out->screen != expected->screen || out->input != expected->input)) return 0;
  if (out->client) {
    u32 cli[5];
    if (!dipo_read(out->client + 0x2C, cli, sizeof cli)) return 0;
    client_told = cli[0];
    out->settings = cli[4] ? cli[4] + 0x60 : 0;
  }
  out->told = resolve_told_screen(client_told);
  if (expected && (out->settings != expected->settings || out->told != expected->told)) return 0;
  return 1;
}

static int read_owner(dipo_state *out)
{
  if (out->screen && !dipo_read(out->screen + 0x1C, &out->owner, 4)) return 0;
  out->owner_pending = 0;
  return 1;
}

static int read_display(dipo_state *out, int require_status)
{
  if (!out->owner_pending && !read_owner(out)) return 0;
  if (!read_status(&out->status)) {
    if (require_status) return 0;
    out->status = ~0u;
  }
  return 1;
}

static int is_cover(u32 status)
{
  return status == SAID_CAMERA || status == SAID_CALL || status == SAID_POPUP;
}

static int confirm_state(dipo_state *expected)
{
  dipo_state current = { .screen = expected->screen };
  if (!read_display(&current, expected->status != ~0u) || !read_identity(&current, expected)) return DIPO_UNAVAILABLE;
  if (current.owner == expected->owner && current.status == expected->status && current.stream == expected->stream)
    return 1;
  if (is_cover(current.status)) {
    *expected = current;
    carplay_busy = 1;
    return DIPO_COVERED;
  }
  return DIPO_UNAVAILABLE;
}

static int confirm_touch_state(u32 thread)
{
  int confirmed = confirm_state(&dipo_st);
  if (confirmed != 1 || !thread) return confirmed;
  u32 current, input;
  if (!dipo_read(dipo_st.input + 8, &current, 4) || current != thread ||
      !dipo_read(DIPO_INPUT, &input, 4) || input != dipo_st.input) return DIPO_UNAVAILABLE;
  return 1;
}

int dipo_check_status(u32 expected, int recheck)
{
  u32 status;
  if (!dipo_read(DIPO_STATUS, &status, 4)) return DIPO_UNAVAILABLE;
  if (status == expected) return 1;
  if (!dipo_status_available(status)) carplay_busy = 1;
  if (recheck && is_cover(status)) {
    int confirmed = confirm_state(&dipo_st);
    if (confirmed != 1) return confirmed;
  }
  return 0;
}

static void lend(const dipo_state *s)
{
  loan_echo = dipo_pending_echo == SAID_CARPLAY && ipc.q && ipc.q->data[1] == SAID_CARPLAY;
  if ((loan_echo && !dipo_write(DIPO_ASK, &zero_byte, 1)) ||
      (s->owner == OWNER_CAR && !dipo_write_u32(s->screen + 0x1C, OWNER_CALL)) ||
      !dipo_write_u32(s->input + 0x38, 0) || dipo_u32(DIPO_STATUS) != s->status ||
      !dipo_write_u32(DIPO_STATUS, SAID_CARPLAY)) return;
  loan_word = s->status;
  loan_input = s->input;
}

static void dipo_end_loan(void)
{
  u32 word = loan_word, status, input;
  if (word == NO_LOAN || !dipo_read(DIPO_STATUS, &status, 4) ||
      (status == SAID_CARPLAY && !dipo_write_u32(DIPO_STATUS, word))) return;
  loan_word = NO_LOAN;
  if (status == SAID_CARPLAY && !loan_echo && (input = dipo_u32(DIPO_INPUT)) && dipo_u32(input + 0x38) == 1)
    notify_screen(SAID_CARPLAY, word, may_end_loan, 0, 0);
}

static void track_loan(dipo_state *s, int refused)
{
  u32 status, mark;
  int keeps = !refused && (s->session == 3 || s->session == 4) && s->screen && s->input &&
              carplay_lends(s->input == full_input);
  if (loan_word != NO_LOAN) {
    if (!keeps || s->input != loan_input) {
      dipo_end_loan();
      return;
    }
    if (!dipo_read(DIPO_STATUS, &status, 4) || !dipo_read(s->input + 0x38, &mark, 4)) return;
    if (status == SAID_CARPLAY) {
      if (mark == 1 && loan_echo) {
        loan_echo = 0;
        dipo_write_u32(s->input + 0x38, 0);
        return;
      }
      if (mark == 1) {
        if (!notify_screen(SAID_OTHER, SAID_CARPLAY, may_end_loan, 0, 0)) return;
        dipo_wait_status(SAID_OTHER);
        dipo_pending_echo = 0;
        s->selected = 1;
      } else if (s->owner != OWNER_CAR) {
        return;
      } else if (dipo_cover_last() || is_taken(dipo_u32(s->screen + 0x58))) {
        if (dipo_write_u32(s->screen + 0x1C, OWNER_CALL)) s->owner = OWNER_CALL;
        return;
      } else if (!dipo_write_u32(DIPO_STATUS, SAID_OTHER)) return;
      if (!dipo_read(DIPO_STATUS, &status, 4) || status == SAID_CARPLAY || !read_owner(s)) return;
    }
    loan_word = NO_LOAN;
    s->status = status;
  } else if (!refused && !dipo_st.screen && s->status == SAID_CARPLAY && s->input &&
             (s->owner == OWNER_LENT || s->owner == OWNER_CALL) && dipo_read(s->input + 0x38, &mark, 4) && !mark) {
    u32 word = s->owner == OWNER_CALL ? SAID_CAMERA : SAID_OFF;
    if (dipo_write_u32(DIPO_STATUS, word)) s->status = word;
  }
  if (keeps && is_taken(s->status) &&
      (s->owner == OWNER_LENT || s->owner == OWNER_CALL || (s->owner == OWNER_CAR && s->status <= SAID_CALL && dipo_cover_last()))) lend(s);
}

int dipo_poll(int refused, int recheck)
{
  dipo_state next = {0};
  int rival = 0;
  if (recheck && find_dipo_pid(&rival) != dipo_pid) return DIPO_POLL_FAILED;
  if (!read_identity(&next, recheck ? &dipo_st : 0)) return DIPO_POLL_FAILED;
  next.owner_pending = !recheck && dipo_resized && !dipo_taken && !dipo_release_pending && !handoff_screen &&
                       next.session <= 1 && !next.stream && next.screen == dipo_st.screen;
  if (!read_display(&next, dipo_taken && !recheck)) return DIPO_POLL_FAILED;
  if (recheck && confirm_state(&next) == DIPO_UNAVAILABLE) return DIPO_POLL_FAILED;
  if (next.session < dipo_st.session) full_input = 0;
  if (next.session > 2 && dipo_st.session <= 2 && dipo_resized) full_input = next.input;
  next.selected = next.status == SAID_CARPLAY || (dipo_st.selected && next.status == dipo_st.status);
  if (!recheck) track_loan(&next, refused);
  dipo_st = next;
  update_pending_echo();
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
  if (dipo_st.session <= 1) {
    unanswered_start = 0;
    touch_forget = 1;
  }
  if (pending_start.confirmed && !unanswered_start && dipo_st.status != SAID_CARPLAY) pending_start.screen = 0;
  int phone = dipo_st.session == 3 || dipo_st.session == 4;
  carplay_link = refused ? CARPLAY_LINK_CLOSED : phone ? CARPLAY_LINK_PHONE : dipo_st.client ? CARPLAY_LINK_READY : CARPLAY_LINK_NONE;
  return rival ? DIPO_POLL_RIVAL : DIPO_POLL_OK;
}

void dipo_confirm_start(void)
{
  if (dipo_release_pending && pending_start.screen && dipo_st.stream && dipo_st.screen == pending_start.screen &&
      dipo_st.input == pending_start.input && dipo_st.session == pending_start.session) {
    pending_start.confirmed = pending_start.restored = 1;
    if (!unanswered_start && dipo_prev_status != SAID_CARPLAY) pending_start.screen = 0;
  }
}

static int classify_geom(const u32 *v, int n)
{
  int full = v[1] == FULL_H;
  const u32 *expected = full ? full_geom : stock_geom;
  for (int i = 0; i < n; i++) {
    if (v[i] == expected[i]) continue;
    if (full && i == 5 && v[i] == 30) continue;
    return -1;
  }
  return full;
}

int dipo_apply_sizes(int on, int allow_now, int recheck)
{
  u32 cur[6], told_blk[6], next_g[4], rate = FRAME_RATE;
  if (on && sys_faulted()) return 0;
  if (!dipo_st.settings) return DIPO_SIZE_ERR;
  if (!dipo_read(dipo_st.settings, cur, sizeof cur)) return DIPO_UNAVAILABLE;
  int has = classify_geom(cur, 6), next = has;
  if (dipo_st.told) {
    if (!dipo_read(dipo_st.told + 0x10, told_blk, sizeof told_blk)) return DIPO_UNAVAILABLE;
    rate = told_blk[0];
    next = classify_geom(told_blk + 2, 4);
  }
  if (has < 0 || next < 0 || (rate != FRAME_RATE && rate != 30)) return DIPO_SIZE_ERR;
  if (has || next) dipo_resized = 1;
  if (on == DIPO_SIZES_ON && (!allow_now || carplay_busy)) return DIPO_SIZE_RETRY;
  int full = on != DIPO_SIZES_OFF, visible_full = full;
  if (on && dipo_st.session > 2 && dipo_st.told) {
    visible_full = carplay_w == FULL_W ? carplay_h == FULL_H : has || dipo_full_phone();
  }
  const u32 *future = full ? full_geom : stock_geom;
  const u32 *visible = visible_full ? full_geom : stock_geom;
  int update_told = dipo_st.told && (next != full || rate != FRAME_RATE);
  int update_settings = has != visible_full || cur[5] != FRAME_RATE;
  if ((update_told || update_settings) && dipo_st.owner_pending && !read_owner(&dipo_st)) return DIPO_UNAVAILABLE;
  if (on == DIPO_SIZES_ON && (recheck || !dipo_taken || dipo_st.status != dipo_prev_status || update_told || update_settings)) {
    int status = dipo_check_status(dipo_st.status, recheck);
    if (status != 1) return status ? status : DIPO_SIZE_RETRY;
  }
  if (recheck) {
    u32 thread = 0;
    if (on && (dipo_taken || dipo_owned_input)) {
      u32 inp[13], rect[4];
      if (read_touch_rects(dipo_st.input, inp, rect) != 1) return DIPO_UNAVAILABLE;
      thread = inp[0];
    }
    if (dipo_st.status == ~0u) return DIPO_UNAVAILABLE;
    int confirmed = confirm_touch_state(thread);
    if (confirmed != 1) return confirmed;
  }
  int ok = 1;
  if (update_told) {
    dipo_resized = 1;
    ok = (next == full || dipo_write(dipo_st.told + 0x18, future, sizeof next_g)) &&
         (rate == FRAME_RATE || dipo_write_u32(dipo_st.told + 0x10, FRAME_RATE)) &&
         dipo_read(dipo_st.told + 0x18, next_g, sizeof next_g) &&
         !memcmp(next_g, future, sizeof next_g) &&
         dipo_u32(dipo_st.told + 0x10) == FRAME_RATE;
    if (!ok && on) return DIPO_SIZE_ERR;
  }
  if (update_settings) {
    dipo_resized = 1;
    if (!dipo_write(dipo_st.settings, visible, sizeof cur) ||
        !dipo_read(dipo_st.settings, cur, sizeof cur) ||
        memcmp(cur, visible, sizeof cur)) return DIPO_SIZE_ERR;
  }
  if (!ok) return DIPO_SIZE_ERR;
  if (on && dipo_st.session > 2) {
    if (carplay_w == FULL_W || offered_full) full_input = carplay_w == FULL_W && carplay_h != FULL_H ? 0 : dipo_st.input;
  } else offered_full = on && !update_told && !update_settings;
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

static int restore_rect(saved_rect *r, u32 thread)
{
  u32 v[4], input, current;
  if (!r->addr) return 1;
  if (!dipo_read(r->addr, v, sizeof v)) return 0;
  if (memcmp(v, r->written, sizeof v)) return 1;
  return dipo_read(DIPO_INPUT, &input, 4) && input == dipo_owned_input &&
         (!thread || (dipo_read(input + 8, &current, 4) && current == thread)) &&
         dipo_write(r->addr, r->saved, sizeof v) && dipo_read(r->addr, v, sizeof v) && !memcmp(v, r->saved, sizeof v);
}

int dipo_restore_touch_rects(void)
{
  u32 input, thread;
  if (!input_rect.addr && !thread_rect.addr) return 1;
  if (!dipo_read(DIPO_INPUT, &input, 4)) return 0;
  if (input == dipo_owned_input) {
    int ok = restore_rect(&input_rect, 0);
    if (!dipo_read(input + 8, &thread, 4)) return 0;
    if (thread_rect.addr == thread + 0xF0) ok &= restore_rect(&thread_rect, thread);
    if (!ok) return 0;
  }
  dipo_owned_input = input_rect.addr = thread_rect.addr = 0;
  return 1;
}

int dipo_place_touch_rects(const u32 rect[4], int allow_now, int recheck)
{
  u32 input, inp[13], cur[4];
  if (sys_faulted()) return 1;
  if (!allow_now || carplay_busy) return -1;
  int status = dipo_check_status(dipo_st.status, recheck);
  if (status != 1) return status ? status : -1;
  int got = read_touch_rects(dipo_st.input, inp, cur);
  if (got != 1) return recheck ? DIPO_UNAVAILABLE : got;
  u32 thread = inp[0], en = inp[12];
  if (recheck) {
    int confirmed = confirm_touch_state(thread);
    if (confirmed != 1) return confirmed;
  }
  input = dipo_st.input;
  dipo_owned_input = input;
  if (!write_rect_have(&input_rect, input + 0xC, inp + 1, rect) ||
      !write_rect_have(&thread_rect, thread + 0xF0, cur, rect)) return 0;
  if (en) return 1;
  if (!allow_now || carplay_busy) return -1;
  status = dipo_check_status(dipo_st.status, recheck);
  if (status != 1) return status ? status : -1;
  if (recheck) {
    int confirmed = confirm_touch_state(thread);
    if (confirmed != 1) return confirmed;
  }
  return dipo_write_u32(input + 0x38, 1) && dipo_u32(input + 0x38) == 1;
}

void dipo_emergency_restore(void)
{
  const struct { u32 at; const u32 *ours, *cars; u32 bytes; } places[] = {
    { dipo_st.told ? dipo_st.told + 0x18 : 0, full_geom, stock_geom, 16 },
    { dipo_st.settings, full_geom, stock_geom, sizeof full_geom },
    { input_rect.addr, input_rect.written, input_rect.saved, 16 },
    { thread_rect.addr, thread_rect.written, thread_rect.saved, 16 }
  };
  enum { PLACES = sizeof places / sizeof *places };
  HANDLE process = dipo_proc;
  u32 is[6];
  DWORD put;
  carplay_size = 0;
  for (int i = 0; process && i < 2 * PLACES; i++) {
    int k = i % PLACES;
    if (places[k].at && dipo_read_process(process, places[k].at, is, places[k].bytes) &&
        !memcmp(is, places[k].ours, places[k].bytes))
      fn_write_mem(process, (void *)places[k].at, places[k].cars, places[k].bytes, &put);
  }
}

int dipo_wait_status(u32 target)
{
  for (u32 t = GetTickCount(); GetTickCount() - t < 3000; Sleep(5)) {
    u32 st = 0;
    if (!dipo_read(DIPO_STATUS, &st, 4) || !dipo_status_available(st)) {
      pending_echo_at = GetTickCount();
      dipo_pending_echo = ipc.q->data[1] == st ? 0 : (int)target;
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

static int read_start_identity(void)
{
  u32 value;
  if (!pending_start.screen) return 1;
  if (!dipo_read(DIPO_SCREEN, &value, 4)) return DIPO_UNAVAILABLE;
  if (value != pending_start.screen) return 0;
  if (!dipo_read(DIPO_INPUT, &value, 4)) return DIPO_UNAVAILABLE;
  if (value != pending_start.input) return 0;
  if (!dipo_read(DIPO_SESSION, &value, 4)) return DIPO_UNAVAILABLE;
  return value == pending_start.session;
}

static int same_start(void)
{
  return read_start_identity() == 1;
}

static int verify_claim_start(void)
{
  int result = read_start_identity(), rival = 0;
  if (!result) return DIPO_UNAVAILABLE;
  if (result == DIPO_UNAVAILABLE) {
    dipo_state current = {0};
    if (find_dipo_pid(&rival) != dipo_pid || !read_identity(&current, &dipo_st) ||
        !same_start() || dipo_u32(pending_start.screen + 0x1C) != OWNER_PHONE) return DIPO_UNAVAILABLE;
  }
  if (dipo_u32(DIPO_STATUS) != SAID_CARPLAY) return rival ? DIPO_UNAVAILABLE : 0;
  return rival ? DIPO_CLAIM_RIVAL : 1;
}

static int stop_identity(void)
{
  return claimed_screen && dipo_st.screen == claimed_screen && dipo_u32(DIPO_SCREEN) == claimed_screen &&
         dipo_u32(DIPO_INPUT) == pending_start.input && dipo_u32(DIPO_SESSION) == pending_start.session;
}

static int can_stop(void)
{
  return stop_identity() && dipo_u32(claimed_screen + 0x1C) == OWNER_PHONE;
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

static int finish_claim(void)
{
  if (!dipo_wait_status(SAID_CARPLAY)) return 0;
  int claim = verify_claim_start();
  if (claim <= 0) return claim;
  if (!dipo_write_u32(DIPO_STATUS, dipo_prev_status)) return 0;
  u32 status, owner;
  if (!dipo_read(DIPO_STATUS, &status, 4) || status != dipo_prev_status) return 0;
  pending_start.restored = 1;
  dipo_own_status = 0;
  if (dipo_u32(DIPO_SCREEN) != dipo_st.screen || !dipo_read(dipo_st.screen + 0x1C, &owner, 4)) return 0;
  if (owner == OWNER_LENT || owner == OWNER_CALL) {
    dipo_taken = 0;
    carplay_busy = 1;
    handoff_screen = dipo_st.screen;
    handoff_at = GetTickCount();
    if (reconcile_handoff(owner) < 0) return -1;
    return claim == DIPO_CLAIM_RIVAL ? claim : 0;
  }
  dipo_st.status = dipo_prev_status;
  return claim;
}

int dipo_claim_display(int (*allow)(void))
{
  static const u8 one = 1;
  dipo_prev_status = dipo_st.status;
  if (!allow() || carplay_busy || !dipo_st.screen || !dipo_st.input) return 0;
  if (dipo_u32(DIPO_STATUS) != dipo_prev_status || !allow()) return 0;
  if (!dipo_write_u32(dipo_st.screen + 0x1C, OWNER_PHONE)) return 0;
  if (!dipo_write_u32(DIPO_ASK_KIND, 0) ||
      !dipo_write(DIPO_ASK_NOT, &zero_byte, 1) ||
      !dipo_write(DIPO_ASK, &one, 1) ||
      !dipo_notify_screen(SAID_CARPLAY, dipo_prev_status, allow)) {
    if (dipo_own_status) return 0;
    dipo_write(DIPO_ASK, &zero_byte, 1);
    if (dipo_u32(DIPO_SCREEN) == dipo_st.screen && dipo_u32(dipo_st.screen + 0x1C) == OWNER_PHONE) {
      dipo_write_u32(dipo_st.screen + 0x1C, dipo_st.owner);
    }
    return 0;
  }
  return finish_claim();
}

static int usb_menu_ready(void)
{
  u32 menu;
  return (dipo_st.status == SAID_OTHER || dipo_st.status == SAID_MEDIA) &&
         dipo_read(dipo_st.screen + 0x58, &menu, 4) && dipo_status_available(menu) &&
         (!ipc.q || ipc.q->state == IPC_FREE) && dipo_u32(DIPO_STATUS) == dipo_st.status;
}

int dipo_let_go(void)
{
  static const u32 KEY[] = { 2, 2, 2 };
  for (int i = 0; i < 20 && (ipc.q || connect_ipc()); i++) {
    u32 put = ipc.q->put;
    Sleep(5);
    if (ipc.q->put != put || !dipo_wait_mutex(ipc.mutex, 200)) continue;
    int ours = ipc.q->put == put && usb_menu_ready();
    if (ours) hand_over(KEY, 3);
    ReleaseMutex(ipc.mutex);
    if (!ours) continue;
    wait_answer();
    free_queue();
    return 1;
  }
  return 0;
}

int dipo_usb_ready(int streaming)
{
  u8 stream;
  dipo_state current;
  return !carplay_busy && !dipo_pending_echo && !dipo_own_status &&
         read_identity(&current, &dipo_st) && !!current.stream == streaming &&
         usb_menu_ready() && dipo_u32(DIPO_SCREEN) == dipo_st.screen &&
         dipo_u32(dipo_st.screen + 0x1C) == OWNER_PHONE &&
         dipo_read(DIPO_STREAM, &stream, 1) && !!stream == streaming;
}

int dipo_prevent_takeover(int (*allow)(void), enum dipo_prevention mode)
{
  dipo_state current;
  u32 owner;
  u8 stream, ask;
  if (!allow() || !dipo_st.client || !dipo_st.screen || !dipo_st.input || dipo_st.stream ||
      (dipo_st.session != 3 && dipo_st.session != 4) || dipo_own_status || unanswered_start ||
      (mode == DIPO_USB_GAP && (!dipo_taken || !dipo_release_pending || pending_start.screen || !stop_identity())) ||
      !read_identity(&current, &dipo_st) || current.stream) return 0;
  if (!usb_menu_ready()) return DIPO_COVERED;
  if (!dipo_read(DIPO_ASK, &ask, 1) || ask || dipo_u32(DIPO_SCREEN) != dipo_st.screen ||
      dipo_u32(DIPO_INPUT) != dipo_st.input || !dipo_read(DIPO_STREAM, &stream, 1) || stream ||
      !dipo_read(dipo_st.screen + 0x1C, &owner, 4) || owner != OWNER_CAR ||
      dipo_u32(DIPO_STATUS) != dipo_st.status || !allow() ||
      !dipo_write_u32(dipo_st.screen + 0x1C, OWNER_PHONE)) return 0;
  if (mode != DIPO_USB_CONNECT) dipo_taken = dipo_release_pending = pending_start.screen = 0;
  dipo_st.owner = OWNER_PHONE;
  return 1;
}

static int factory_ready(const dipo_state *source, u32 status)
{
  dipo_state current;
  u8 ask, stream;
  u32 owner;
  return source->session == 4 && !dipo_taken && !dipo_release_pending && !dipo_pending_echo &&
         !dipo_own_status && !pending_start.screen && !unanswered_start && (!ipc.q || ipc.q->state == IPC_FREE) &&
         read_identity(&current, source) && !current.stream && dipo_u32(source->screen + 0x58) == SAID_CARPLAY &&
         dipo_read(DIPO_ASK, &ask, 1) && !ask && dipo_read(source->screen + 0x1C, &owner, 4) &&
         owner == OWNER_CAR && dipo_read(DIPO_STREAM, &stream, 1) && !stream && dipo_u32(DIPO_STATUS) == status;
}

void dipo_resume_factory(const dipo_state *source, int (*allow)(void))
{
  int rival, staged = 0;
  if (find_dipo_pid(&rival) != dipo_pid || rival || !allow() || (!ipc.q && !connect_ipc()) ||
      !factory_ready(source, SAID_CARPLAY) || notify_screen(SAID_CARPLAY, SAID_CARPLAY, allow, &staged, source)) return;
  dipo_state current;
  if (staged && find_dipo_pid(&rival) == dipo_pid && !rival && read_identity(&current, source) &&
      !current.stream && dipo_u32(source->screen + 0x58) == SAID_CARPLAY &&
      read_owner(&current) && current.owner == OWNER_CAR && dipo_u32(DIPO_STATUS) == SAID_OTHER)
    dipo_write_u32(DIPO_STATUS, SAID_CARPLAY);
}

int dipo_yield_phone(const dipo_state *source, int *native)
{
  dipo_state current;
  u32 owner;
  u8 stream;
  if (!read_identity(&current, 0)) return 0;
  if (current.stream || current.screen != source->screen || current.input != source->input ||
      current.client != source->client || current.settings != source->settings || current.told != source->told ||
      (current.session != source->session && !(source->session == 3 && current.session == 4))) return 1;
  if (!dipo_read(current.screen + 0x1C, &owner, 4) || !dipo_read(DIPO_STREAM, &stream, 1)) return 0;
  if (owner != OWNER_PHONE || stream) return 1;
  int selected = dipo_u32(DIPO_STATUS) == SAID_CARPLAY && dipo_u32(source->screen + 0x58) == SAID_CARPLAY;
  if (dipo_u32(DIPO_SCREEN) != source->screen || dipo_u32(DIPO_INPUT) != source->input ||
      !dipo_read(source->screen + 0x1C, &owner, 4) || !dipo_read(DIPO_STREAM, &stream, 1)) return 0;
  if (owner != OWNER_PHONE || stream) return 1;
  if (!dipo_write_u32(source->screen + 0x1C, OWNER_CAR) ||
      !dipo_read(source->screen + 0x1C, &owner, 4) || owner == OWNER_PHONE) return 0;
  *native = selected && factory_ready(&current, SAID_CARPLAY);
  return 1;
}

int dipo_adopt_display(int (*allow)(void))
{
  u8 ask;
  if (dipo_taken || dipo_release_pending || pending_start.screen || unanswered_start ||
      !dipo_read(DIPO_ASK, &ask, 1) || ask || !allow()) return 0;
  dipo_prev_status = dipo_st.status;
  if (!dipo_u32(dipo_st.input + 8) || dipo_u32(dipo_st.input + 0x38) != 1 ||
      dipo_u32(dipo_st.screen + 0x58) != SAID_CARPLAY) {
    if (!dipo_notify_screen(SAID_CARPLAY, dipo_prev_status, allow)) return 0;
    return finish_claim();
  }
  claimed_screen = pending_start.screen = dipo_st.screen;
  pending_start.input = dipo_st.input;
  pending_start.session = dipo_st.session;
  pending_start.confirmed = pending_start.restored = 1;
  dipo_taken = dipo_release_pending = 1;
  return 1;
}

static int read_release(u32 *owner, u8 *stream)
{
  u32 screen;
  return dipo_read(DIPO_SCREEN, &screen, 4) && screen && screen == dipo_st.screen &&
         dipo_read(screen + 0x1C, owner, 4) && *owner < OWNER_PHONE && dipo_read(DIPO_STREAM, stream, 1);
}

static int display_released(void)
{
  u32 owner;
  u8 stream;
  return read_release(&owner, &stream) && !stream;
}

static int owner_released(void)
{
  u32 owner, status, start;
  u8 stream;
  if (!same_start() || !read_release(&owner, &stream)) return 0;
  if (!stream) return 1;
  if (dipo_st.owner != OWNER_CAR || owner != OWNER_CAR) return 0;
  start = GetTickCount();
  while (stream && owner == OWNER_CAR && GetTickCount() - start < OWNER_STREAM_STOP_MS) {
    if (!stop_identity() || !dipo_read(DIPO_STATUS, &status, 4)) return 0;
    if (status != dipo_prev_status) return 0;
    Sleep(10);
    if (!read_release(&owner, &stream)) return 0;
  }
  return !stream && stop_identity() && display_released();
}

static int wait_display_released(u32 ms)
{
  for (u32 t = GetTickCount(); ; Sleep(10)) {
    if (display_released()) return 1;
    if (GetTickCount() - t >= ms) return 0;
  }
}

static int await_phone_start(int *had_view, int *timed_out, u32 wait_ms)
{
  u32 globals[25], status = 0, owner = 0;
  for (u32 t = GetTickCount(); ; Sleep(10)) {
    if (!dipo_read(DIPO_CLIENT, globals, 0x62) || globals[7] != pending_start.screen ||
        globals[8] != pending_start.input || !dipo_read(DIPO_STATUS, &status, 4) ||
        !dipo_read(pending_start.screen + 0x1C, &owner, 4)) return 0;
    if (globals[1] <= 1) {
      *had_view = 0;
      return 1;
    }
    if (globals[1] != pending_start.session || owner > OWNER_PHONE) return 0;
    if (pending_start.restored && dipo_prev_status != SAID_CARPLAY && status == SAID_CARPLAY) {
      *had_view = 0;
      return 1;
    }
    if (status != dipo_prev_status || owner != OWNER_PHONE) *had_view = 0;
    if (!unanswered_start && ((const u8 *)globals)[0x61]) return 1;
    if (GetTickCount() - t >= wait_ms) {
      *timed_out = 1;
      return 1;
    }
  }
}

static int release_display(int had_view, int had_own)
{
  int own_start = pending_start.screen && pending_start.restored && had_view && dipo_prev_status == SAID_CARPLAY;
  if (!dipo_st.screen || dipo_u32(DIPO_SCREEN) != dipo_st.screen || !read_status(&dipo_st.status) || !read_owner(&dipo_st)) return 0;
  if (dipo_st.status == SAID_CARPLAY && !own_start) {
    return (!dipo_pending_echo && !had_own) || display_released();
  }
  if (!had_view || dipo_st.status != dipo_prev_status || !dipo_status_available(dipo_st.status)) {
    return dipo_status_available(dipo_st.status) || dipo_st.owner == OWNER_CALL ? wait_display_released(1500) : display_released();
  }
  if (dipo_st.owner < OWNER_PHONE) return owner_released();
  if (dipo_u32(DIPO_STATUS) != dipo_prev_status || !can_stop() || !dipo_write(DIPO_ASK, &zero_byte, 1)) return 0;
  int staged = 0;
  u32 cur_st = 0;
  if (!notify_screen(SAID_OTHER, dipo_prev_status, can_stop, &staged, 0) || !dipo_wait_status(SAID_OTHER)) {
    if (!dipo_read(DIPO_STATUS, &cur_st, 4) || !stop_identity()) return 0;
    if (cur_st == SAID_CARPLAY) {
      if (staged && can_stop()) dipo_write_u32(DIPO_STATUS, dipo_prev_status);
      return 0;
    }
    return dipo_status_available(cur_st) ? wait_display_released(1500) : display_released();
  }
  if (!dipo_read(DIPO_STATUS, &cur_st, 4) || !stop_identity()) return 0;
  if (cur_st == SAID_OTHER && (!dipo_write_u32(DIPO_STATUS, dipo_prev_status) || dipo_u32(DIPO_STATUS) != dipo_prev_status)) return 0;
  return wait_display_released(1500);
}

static int release_disconnected(void)
{
  for (u32 t = GetTickCount(); ; Sleep(10)) {
    u32 screen, again, session, input, owner = OWNER_CAR;
    u8 stream;
    if (!dipo_read(DIPO_SCREEN, &screen, 4) || !dipo_read(DIPO_INPUT, &input, 4) ||
        !dipo_read(DIPO_STREAM, &stream, 1) ||
        (screen && screen != claimed_screen) || (input && input != pending_start.input) ||
        (screen && !dipo_read(screen + 0x1C, &owner, 4)) || !dipo_read(DIPO_SCREEN, &again, 4) ||
        !dipo_read(DIPO_SESSION, &session, 4) || again != screen || session > 1) return 0;
    if (owner < OWNER_PHONE && !stream) {
      unanswered_start = 0;
      return 1;
    }
    if (GetTickCount() - t >= 1500) return 0;
  }
}

int dipo_release_display(enum dipo_release_mode mode)
{
  int had_view = dipo_taken, had_own = dipo_own_status, timed_out = 0;
  if (!had_view && !dipo_release_pending) {
    finish_start(0);
    return !unanswered_start || mode == DIPO_EXHAUSTED;
  }
  dipo_taken = dipo_release_pending = dipo_own_status = 0;
  u32 session;
  int released = 0;
  int read = dipo_read(DIPO_SESSION, &session, 4);
  if (read && session <= 1) released = release_disconnected();
  else if (read && dipo_st.session > 1) {
    int ready = !pending_start.screen || (pending_start.confirmed && !unanswered_start) ||
                await_phone_start(&had_view, &timed_out, mode == DIPO_RETRY ? 0 : 1500);
    released = ready && release_display(had_view, had_own);
    if (!dipo_read(DIPO_SESSION, &session, 4)) released = 0;
    else if (session <= 1) {
      released = release_disconnected();
      timed_out = 0;
    }
  }
  finish_start(released && !timed_out);
  return released && (mode == DIPO_RETRY || (!timed_out && !unanswered_start));
}

int dipo_free_display(void)
{
  if (!can_stop()) return 1;
  if (!dipo_status_available(dipo_st.status)) return 0;
  dipo_taken = dipo_release_pending = 1;
  dipo_prev_status = dipo_st.status;
  return dipo_release_display(DIPO_RETRY);
}
