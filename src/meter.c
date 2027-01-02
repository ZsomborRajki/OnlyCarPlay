#include "app.h"
#include "dipo.h"
#include "inside.h"
#include "meter_build.h"

enum { LOOK_MS = 2, SPOT_MS = 5, STATE_MS = 40, QUIET_MS = 250, QUIET_AFTER = 10000, STEADY_MS = 1000, LATE_MS = 12 };
enum { LONG_MS = 42, OURS_MS = 12, BREAK_MS = 500, STILL_MS = 150, TOUCH_MS = 1000 };
enum { KEEP_MS = 2000, SWEEP_MS = 10000, SAVE_MS = 120000, SAVE_IDLE_MS = 600000, PROVEN_MS = 60000 };
enum { SAMPLE_AFTER = 30000, SAMPLE_MS = 10000, TRIES_MEASURED = 2 };
enum { SNAP_PROCESSES = 2, SNAP_THREADS = 4, SNAP_MODULES = 8, SNAP_NO_HEAPS = 0x40000000 };
enum { DIPO_CODE = 0x1E000, DIPO_CODE_LEN = 0x1A000, DIPO_CODE_SUM = 0x4971FD1F, SERVER_COPY = 0x1C, THUNK = (int)0xE59FC000, QUEUE_ROOM = 0x10400 };
enum { ABSENT, OURS, OTHER };
enum { NO_APP, WAITING, HIDDEN, HIDDEN_MAP, FULL, FULL_MAP, MODES };
enum { FROM_PHONE, FROM_DECODER, FROM_DRAWING, SOURCES };
enum { FOR_TURN, FOR_QT, IN_DRAW, FOR_SCREEN, STAGES };
enum { BINS = 256, CORES = 4, SLOTS = DECODER_MAX_DIRECT };
enum { EVENTS = 8192, EVENTS_KEPT = 1024, WORST = 12, TRACE = 8192 };
enum { THREADS = 2048, ROWS = 1024, SPOTS = 384, LIBRARIES = 96, NAME = 24, TEXT = 512 * 1024 };

static const char *const MODE_NAMES[MODES] = { "no app", "waiting", "hidden", "hid+map", "full", "full+map" };

#define SYSTEM(X) \
  X(HANDLE, snapshot, (DWORD, DWORD), "toolhelp.dll", "CreateToolhelp32Snapshot") \
  X(BOOL, snapshot_close, (HANDLE), "toolhelp.dll", "CloseToolhelp32Snapshot") \
  X(BOOL, process_first, (HANDLE, void *), "toolhelp.dll", "Process32First") \
  X(BOOL, process_next, (HANDLE, void *), "toolhelp.dll", "Process32Next") \
  X(BOOL, thread_first, (HANDLE, void *), "toolhelp.dll", "Thread32First") \
  X(BOOL, thread_next, (HANDLE, void *), "toolhelp.dll", "Thread32Next") \
  X(BOOL, module_first, (HANDLE, void *), "toolhelp.dll", "Module32First") \
  X(BOOL, module_next, (HANDLE, void *), "toolhelp.dll", "Module32Next") \
  X(HANDLE, open_process, (DWORD, BOOL, DWORD), "coredll.dll", "OpenProcess") \
  X(BOOL, read, (HANDLE, const void *, void *, DWORD, DWORD *), "coredll.dll", "ReadProcessMemory") \
  X(HANDLE, open_thread, (DWORD, BOOL, DWORD), "coredll.dll", "OpenThread") \
  X(BOOL, thread_times, (HANDLE, u64 *, u64 *, u64 *, u64 *), "coredll.dll", "GetThreadTimes") \
  X(DWORD, suspend, (HANDLE), "coredll.dll", "SuspendThread") \
  X(DWORD, resume, (HANDLE), "coredll.dll", "ResumeThread") \
  X(BOOL, context, (HANDLE, u32 *), "coredll.dll", "GetThreadContext") \
  X(BOOL, idle, (DWORD, DWORD *), "coredll.dll", "CeGetIdleTimeEx") \
  X(DWORD, processors, (void), "coredll.dll", "CeGetTotalProcessors") \
  X(void, memory, (u32 *), "coredll.dll", "GlobalMemoryStatus") \
  X(DWORD, query, (HANDLE, const void *, u32 *, DWORD), "coredll.dll", "VirtualQueryEx") \
  X(void, local_time, (u16 *), "coredll.dll", "GetLocalTime") \
  X(BOOL, move, (const wchar_t *, const wchar_t *), "coredll.dll", "MoveFileW") \
  X(BOOL, priority, (HANDLE, int), "coredll.dll", "CeSetThreadPriority")

#define MEMBER(type, name, args, dll, symbol) type (*name) args;
static struct { SYSTEM(MEMBER) } os;
#define ENTRY(type, name, args, dll, symbol) { (void **)&os.name, L"" dll, L"" symbol, symbol },
static const struct { void **at; const wchar_t *dll, *symbol; const char *name; } SYSTEM_NAMES[] = { SYSTEM(ENTRY) };

#define STATES(X) \
  X(clock) X(app) X(dipo) X(link) X(live) X(layout) X(visible) X(changing) X(usb) X(camera) X(covered) X(wanted) X(active) X(failed) \
  X(cluster) X(stream) X(map) X(word) X(owner) X(session) X(plays) X(kind) X(ask) X(asknot) X(menu) X(client) X(screen) X(input) \
  X(hook) X(on) X(fingers) X(port) X(data) X(infos) X(sessions) X(asked) X(came) X(ended) \
  X(sealed) X(stick) X(gap) \
  X(size) X(reconnect) X(again) X(state) X(away) X(key) X(taps)
#define STATE_ID(name) S_##name,
enum { STATES(STATE_ID) STATE_COUNT };
#define STATE_NAME(name) #name,
static const char *const STATE_NAMES[] = { STATES(STATE_NAME) };

#define PICTURE_WORDS(X) \
  X(decoder_frames, 1) X(frame_ts, SLOTS) X(slot_gl, 1) X(rendering, 1) X(last_flip, 1) X(press_seq, 1) X(presses, 6)
#define STATE_WORDS(X) \
  X(carplay_link, 1) X(carplay_live, 1) X(carplay_busy, 1) X(app_layout, 1) X(usb_phase, 1) X(camera_back, 1) X(wanted, 1) \
  X(active, 1) X(decoder_failed, 1) X(direct_gpu_busy, 1) X(q_in, 1) X(q_out, 1) \
  X(frames_in, 1) X(keys_in, 1) X(dev_state, 1) X(frame_count, 1) X(map_stream, 1) X(active_shell, 1) \
  X(carplay_size, 1) X(reconnect_step, 1)
#define WORD(name, count) u32 name[count];
static struct { PICTURE_WORDS(WORD) STATE_WORDS(WORD) } in;
typedef struct { u32 at, count, *to; } field;
#define FIELD(name, count) { AT_##name, count, in.name },
static field PICTURE_FIELDS[] = { PICTURE_WORDS(FIELD) };
static field STATE_FIELDS[] = { STATE_WORDS(FIELD) };
#define COUNT(a) (sizeof(a) / sizeof *(a))

typedef struct { u32 size, usage, id, heap, module, threads, parent; LONG priority; DWORD flags; wchar_t exe[260]; DWORD base, key; } process_entry;
typedef struct { u32 size, usage, id, owner; int base, delta; u32 flags, key, now_in; } thread_entry;
typedef struct { u32 size, id, process, uses, used, base, bytes; HANDLE module; wchar_t name[260], path[260]; u32 flags; } module_entry;
typedef struct { const wchar_t *exe; HANDLE h; u32 pid; int state; } target;
typedef struct { u32 n, sum, most, bin[BINS]; } spread;
typedef struct {
  u32 ms, late, latest, arrived, keys, decoded, shown, skipped, bunched, redrawn, flips, source[SOURCES], swept, idle[CORES];
  spread came, decode, draw, whole, gap, flip, queue, held, stage[STAGES], touch;
} pace;
typedef struct { u32 at; int value; u32 what; } event;
typedef struct { u32 at, gap, phone, decode, draw, queue, held, flip, late, stage[STAGES]; int mode; } bad_gap;
typedef struct { u32 ts; u16 decode, shown; u8 flip, mode; } traced;
typedef struct { u32 id, owner, ran, inside, seen, row; } one_thread;
typedef struct { char name[NAME]; u32 id, units[MODES], all, inside; int priority; } cost;
typedef struct { u32 where, from, mode, row, weight; } spot;
typedef struct { u32 bytes, room, put, got, state, data[4]; } menu_queue;

static target app = { APP_EXE, 0, 0, ABSENT }, dipo = { L"DiPO.exe", 0, 0, ABSENT };
static pace paces[MODES];
static event events[EVENTS];
static bad_gap worst[WORST];
static traced trace[TRACE];
static u32 trace_count;
static one_thread threads[THREADS];
static cost rows[ROWS];
static spot spots[SPOTS];
static struct { u32 base, bytes; char name[NAME]; } libraries[LIBRARIES];
static char text[TEXT];
static wchar_t folder[300];
static sys_lock events_lock;
static HANDLE keeper_wake;
static volatile int mode, sampling, ending, ended, sweep_wanted;
static volatile u32 mode_since, changed_at, left_at, state_at;
static int last_value[STATE_COUNT], may_sample, shell_ready;
static u32 last_noted[STATE_COUNT], event_count, reads, began, looks_all;
static u32 thread_count, mute, row_count, library_count, sweeps, swept_at, swept_mode, sweep_ms;
static u32 idle_was[CORES], free_now, free_least = ~0u, used_now, used_most;
static u32 sampled[MODES], samples[MODES], unread[MODES], text_len;

static u32 smaller(u32 a, u32 b) { return a < b ? a : b; }

static int is_steady(u32 now) { return now - mode_since >= STEADY_MS; }

static void ascii(char *to, const wchar_t *from)
{
  int n = 0;
  for (; n < NAME - 1 && from[n]; n++) to[n] = from[n] > ' ' && from[n] < 127 ? (char)from[n] : '?';
  to[n] = 0;
}

static int same_name(const wchar_t *a, const wchar_t *b)
{
  while (*a && (*a | 32) == (*b | 32)) {
    a++;
    b++;
  }
  return !*a && !*b;
}

static void find_system(void)
{
  for (u32 i = 0; i < COUNT(SYSTEM_NAMES); i++) {
    HANDLE h = LoadLibraryW(SYSTEM_NAMES[i].dll);
    *SYSTEM_NAMES[i].at = h ? GetProcAddressW(h, SYSTEM_NAMES[i].symbol) : 0;
  }
}

static void push(int what, int value, u32 now)
{
  EnterCriticalSection(&events_lock);
  u32 n = event_count++;
  events[n < EVENTS_KEPT ? n : EVENTS_KEPT + (n - EVENTS_KEPT) % (EVENTS - EVENTS_KEPT)] = (event){ now, value, (u32)what };
  LeaveCriticalSection(&events_lock);
}

static void note(int what, int value, u32 now)
{
  if (last_value[what] == value) return;
  if (what >= S_infos && what <= S_sealed && now - last_noted[what] < 1000) return;
  last_value[what] = value;
  last_noted[what] = changed_at = now;
  push(what, value, now);
}

static u32 clock_now(void)
{
  u16 t[8] = { 0 };
  if (os.local_time) os.local_time(t);
  return ((t[4] * 60u + t[5]) * 60u + t[6]) * 1000u + t[7];
}

static void look_clock(u32 now)
{
  static u32 offset;
  static int known;
  u32 is = clock_now() - now;
  int off = (int)(is - offset);
  if (known && off < 2000 && off > -2000) return;
  known = 1;
  offset = is;
  push(S_clock, (int)(is + now), now);
}

static int peek(target *t, u32 at, void *to, u32 n)
{
  DWORD got = 0;
  reads++;
  return t->h && os.read(t->h, (const void *)at, to, n, &got) && got == n;
}

static u32 peek_u32(target *t, u32 at)
{
  u32 v = 0;
  return peek(t, at, &v, 4) ? v : 0;
}

static int code_sum(target *t, u32 at, u32 bytes, u32 *sum)
{
  static u32 part[1024];
  *sum = 0x811C9DC5u;
  while (bytes) {
    u32 n = smaller(bytes, sizeof part);
    if (!peek(t, at, part, n)) return 0;
    for (u32 i = 0; i < n / 4; i++) *sum = (*sum ^ part[i]) * 0x01000193u;
    at += n;
    bytes -= n;
  }
  return 1;
}

static void drop(target *t)
{
  if (t->h) CloseHandle(t->h);
  t->h = 0;
  t->pid = 0;
  t->state = ABSENT;
}

static void meet(target *t, u32 pid)
{
  u32 sum;
  if (pid == t->pid) return;
  drop(t);
  if (!pid) return;
  t->h = os.open_process(0, 0, pid);
  if (!t->h) t->h = os.open_process(0x1F0FFF, 0, pid);
  if (!t->h || !code_sum(t, t == &app ? APP_TEXT : DIPO_CODE, t == &app ? APP_TEXT_BYTES : DIPO_CODE_LEN, &sum)) {
    drop(t);
    return;
  }
  t->pid = pid;
  t->state = sum == (t == &app ? APP_SUM : DIPO_CODE_SUM) ? OURS : OTHER;
}

static void find_targets(void)
{
  static process_entry p;
  u32 pid_app = 0, pid_dipo = 0;
  HANDLE h = os.snapshot(SNAP_PROCESSES | SNAP_NO_HEAPS, 0);
  if (h == INVALID_HANDLE_VALUE) return;
  p.size = sizeof p;
  for (BOOL ok = os.process_first(h, &p); ok; ok = os.process_next(h, &p)) {
    if (same_name(p.exe, app.exe)) pid_app = p.id;
    if (same_name(p.exe, dipo.exe)) pid_dipo = p.id;
  }
  os.snapshot_close(h);
  meet(&app, pid_app);
  meet(&dipo, pid_dipo);
}

static void sort_fields(field *f, u32 n)
{
  for (u32 i = 1; i < n; i++) {
    for (u32 k = i; k && f[k].at < f[k - 1].at; k--) {
      field t = f[k];
      f[k] = f[k - 1];
      f[k - 1] = t;
    }
  }
}

static int read_fields(const field *f, u32 n)
{
  static u32 buf[1024];
  for (u32 i = 0, next; i < n; i = next) {
    u32 end = f[i].at + 4 * f[i].count;
    for (next = i + 1; next < n && f[next].at + 4 * f[next].count - f[i].at <= sizeof buf; next++)
      end = f[next].at + 4 * f[next].count;
    if (!peek(&app, f[i].at, buf, end - f[i].at)) return 0;
    for (u32 k = i; k < next; k++) {
      for (u32 w = 0; w < f[k].count; w++) f[k].to[w] = buf[(f[k].at - f[i].at) / 4 + w];
    }
  }
  return 1;
}

static void add(spread *s, u32 v)
{
  s->n++;
  s->sum += v;
  if (v > s->most) s->most = v;
  s->bin[smaller(v, BINS - 1)]++;
}

static u32 mean(const spread *s) { return s->n ? s->sum / s->n : 0; }

static u32 share_of(const spread *s, u32 percent)
{
  u32 want = s->n * percent / 100, had = 0, i = 0;
  while (i < BINS - 1 && (had += s->bin[i]) <= want) i++;
  return i < BINS - 1 ? i : s->most;
}

static u32 bits(u32 v)
{
  u32 n = 0;
  for (; v; v &= v - 1) n++;
  return n;
}

static struct { u32 ts, seen; } waits[SLOTS];
static u32 wait_count, known_ts[SLOTS], decoded_was, swaps_was, newest_ts, drawn_ts, shown_ts, shown_at, looked_at;
static u32 stage_ms[STAGES], flip_was, press_was, touched_at;
static int primed;

static void forget_pictures(void) { primed = 0; wait_count = newest_ts = shown_at = touched_at = 0; }

static void keep_worst(bad_gap g)
{
  u32 ours = g.gap - g.phone;
  for (u32 i = 0; i < WORST; i++) {
    if (ours <= worst[i].gap - worst[i].phone) continue;
    bad_gap was = worst[i];
    worst[i] = g;
    g = was;
    ours = g.gap - g.phone;
  }
}

static void keep_trace(u32 i, u32 shown, u32 flip)
{
  trace[trace_count++ % TRACE] = (traced){ waits[i].ts, (u16)smaller(waits[i].seen - waits[i].ts, 0xFFFF), (u16)smaller(shown, 0xFFFF), (u8)flip, (u8)mode };
}

static void touches(u32 now)
{
  u32 at = in.presses[(in.press_seq[0] & 1) * 3];
  if (primed && in.press_seq[0] != press_was && newest_ts && (int)(at - newest_ts) >= STILL_MS) touched_at = at;
  if (touched_at && now - touched_at > TOUCH_MS) touched_at = 0;
  press_was = in.press_seq[0];
}

static void came_out(pace *p, u32 now)
{
  for (;;) {
    int next = -1;
    for (int i = 0; i < SLOTS; i++) {
      if (in.frame_ts[i] != known_ts[i] && (next < 0 || (int)(in.frame_ts[i] - in.frame_ts[next]) < 0)) next = i;
    }
    if (next < 0) return;
    u32 ts = known_ts[next] = in.frame_ts[next];
    if (!primed || (int)(ts - newest_ts) <= 0) continue;
    if (newest_ts && is_steady(now)) add(&p->came, ts - newest_ts);
    newest_ts = ts;
    add(&p->decode, now - ts);
    if (wait_count == SLOTS) {
      wait_count--;
      for (u32 i = 0; i < wait_count; i++) waits[i] = waits[i + 1];
    }
    waits[wait_count].ts = ts;
    waits[wait_count++].seen = now;
  }
}

static int was_shown(pace *p, u32 ts, u32 now, u32 since_look)
{
  u32 k = 0, flip = in.last_flip[0] != flip_was;
  while (k < wait_count && waits[k].ts != ts) k++;
  if (k == wait_count) return 0;
  p->shown++;
  p->skipped += k;
  for (u32 i = 0; i < k; i++) {
    p->bunched += waits[i + 1].ts - waits[i].ts <= OURS_MS;
    keep_trace(i, 0, 0);
  }
  keep_trace(k, now - ts, flip);
  if (shown_at && is_steady(now)) {
    u32 gap = now - shown_at, phone = waits[0].ts - shown_ts;
    add(&p->gap, gap);
    for (int i = 0; i < STAGES; i++) add(&p->stage[i], stage_ms[i]);
    if (gap >= LONG_MS) {
      int decode = (int)(waits[0].seen - waits[0].ts), draw = (int)(now - waits[0].seen);
      int from = (int)(gap - phone) <= OURS_MS ? FROM_PHONE :
                 decode - (int)mean(&p->decode) > draw - (int)mean(&p->draw) ? FROM_DECODER : FROM_DRAWING;
      p->source[from]++;
      if (from != FROM_PHONE && read_fields(STATE_FIELDS, COUNT(STATE_FIELDS)))
        keep_worst((bad_gap){ now, gap, phone, (u32)decode, (u32)draw, in.q_in[0] - in.q_out[0], bits(in.direct_gpu_busy[0]), flip, since_look,
                              { stage_ms[FOR_TURN], stage_ms[FOR_QT], stage_ms[IN_DRAW], stage_ms[FOR_SCREEN] }, mode });
    }
    if (gap >= BREAK_MS) push(S_gap, (int)gap, now);
  }
  add(&p->draw, now - waits[k].seen);
  add(&p->whole, now - ts);
  if (touched_at && (int)(ts - touched_at) >= 0) {
    add(&p->touch, now - touched_at);
    touched_at = 0;
  }
  for (int i = 0; i < STAGES; i++) stage_ms[i] = 0;
  flip_was = in.last_flip[0];
  shown_at = now;
  shown_ts = ts;
  k++;
  for (u32 i = k; i < wait_count; i++) waits[i - k] = waits[i];
  wait_count -= k;
  return 1;
}

static int look_pictures(u32 now)
{
  static u32 shell[(SHELL_LAST - SHELL_FIRST) / 4 + 1];
  pace *p = &paces[mode];
  u32 since_look = primed ? now - looked_at : 0;
  looked_at = now;
  looks_all++;
  if (since_look >= LATE_MS) p->late++;
  if (since_look > p->latest) p->latest = since_look;
  if (!peek(&app, in.active_shell[0] + SHELL_FIRST, shell, sizeof shell) || !read_fields(PICTURE_FIELDS, COUNT(PICTURE_FIELDS))) return 0;
  u32 swaps = shell[(SHELL_FRAMES - SHELL_FIRST) / 4], drew = in.slot_gl[0] < SLOTS ? in.frame_ts[in.slot_gl[0]] : drawn_ts;
  touches(now);
  came_out(p, now);
  if (primed && (int)(in.decoder_frames[0] - decoded_was) > 0) p->decoded += in.decoder_frames[0] - decoded_was;
  decoded_was = in.decoder_frames[0];
  if (wait_count) {
    int drawn = shown_at && drawn_ts != shown_ts;
    stage_ms[in.rendering[0] ? IN_DRAW : drawn ? FOR_SCREEN : shell[(SHELL_RENDER_PENDING - SHELL_FIRST) / 4] ? FOR_QT : FOR_TURN] += since_look;
  }
  if (primed && (int)(swaps - swaps_was) > 0) {
    u32 more = swaps - swaps_was;
    if (drawn_ts != shown_ts && was_shown(p, drawn_ts, now, since_look)) more--;
    if (more && drew != drawn_ts && was_shown(p, drew, now, since_look)) more--;
    p->redrawn += more;
  }
  drawn_ts = drew;
  swaps_was = swaps;
  primed = 1;
  return 1;
}

static void look_app(u32 now)
{
  static u32 arrived, keys, flips, flip_at, flowing;
  static int known;
  u8 flags[SHELL_VISIBLE - SHELL_CHANGING + 1];
  if (app.state != OURS || !read_fields(STATE_FIELDS, COUNT(STATE_FIELDS))) {
    if (app.state == OURS) drop(&app);
    known = 0;
    return;
  }
  shell_ready = in.active_shell[0] != 0;
  pace *p = &paces[mode];
  if (known) {
    u32 more = in.frame_count[0] - (in.frame_count[0] < flips ? 0 : flips);
    if (!sampling) {
      p->arrived += in.frames_in[0] - (in.frames_in[0] < arrived ? 0 : arrived);
      p->keys += in.keys_in[0] - (in.keys_in[0] < keys ? 0 : keys);
      p->flips += more;
      if (more == 1 && flip_at && now - flowing < 500 && is_steady(now)) add(&p->flip, in.last_flip[0] - flip_at);
    }
    if (more) {
      flowing = now;
      flip_at = in.last_flip[0];
    }
  }
  known = 1;
  arrived = in.frames_in[0];
  keys = in.keys_in[0];
  flips = in.frame_count[0];
  if (mode == FULL || mode == FULL_MAP) {
    add(&p->queue, in.q_in[0] - in.q_out[0]);
    add(&p->held, bits(in.direct_gpu_busy[0]));
  }
  note(S_link, (int)in.carplay_link[0], now);
  note(S_live, (int)in.carplay_live[0], now);
  note(S_layout, (int)in.app_layout[0], now);
  if (peek(&app, in.active_shell[0] + SHELL_CHANGING, flags, sizeof flags)) {
    note(S_changing, flags[0], now);
    note(S_visible, flags[SHELL_VISIBLE - SHELL_CHANGING], now);
  }
  note(S_usb, (int)in.usb_phase[0], now);
  note(S_size, (int)in.carplay_size[0], now);
  note(S_reconnect, (int)in.reconnect_step[0], now);
  note(S_camera, (int)in.camera_back[0], now);
  note(S_covered, (int)in.carplay_busy[0], now);
  note(S_wanted, (int)in.wanted[0], now);
  note(S_active, (int)in.active[0], now);
  note(S_failed, (int)in.decoder_failed[0], now);
  note(S_cluster, (int)in.dev_state[0], now);
  note(S_stream, in.map_stream[0] != 0, now);
  note(S_map, flowing && now - flowing < 1000, now);
}

static const volatile void *see_shared(const wchar_t *name, HANDLE *map)
{
  HANDLE h = CreateFileMappingW(INVALID_HANDLE_VALUE, 0, PAGE_READWRITE, 0, 0x100, name);
  if (h && GetLastError() != 183) {
    CloseHandle(h);
    h = 0;
  }
  void *p = h ? MapViewOfFile(h, 4, 0, 0, 0) : 0;
  if (h && !p) CloseHandle(h);
  *map = p ? h : 0;
  return p;
}

static void look_menu(u32 client, u32 now)
{
  static const volatile menu_queue *queue;
  static HANDLE map;
  static u32 of, tried;
  if (of != dipo.pid) {
    if (queue) {
      UnmapViewOfFile((const void *)queue);
      CloseHandle(map);
    }
    queue = 0;
    of = dipo.pid;
  }
  if (!client) return;
  if (!queue && now - tried >= 2000) {
    wchar_t name[40];
    HANDLE list_map;
    int slot = -1;
    tried = now;
    const volatile u8 *list = see_shared(L"UI_FUNCDB_SHAREDINFO_MEMORY", &list_map);
    if (!list) return;
    int count = *(const volatile int *)(list + 0x84);
    for (int i = 0; i < count && i < 40; i++) {
      if (*(const volatile u32 *)(list + 0x288C + 4 * i) == of) slot = i;
    }
    UnmapViewOfFile((const void *)list);
    CloseHandle(list_map);
    if (slot < 0) return;
    wsprintfW(name, L"UI_FUNCDB_QUEUE_FUNCTION_%02d", slot);
    queue = see_shared(name, &map);
    if (queue && queue->room != QUEUE_ROOM) {
      UnmapViewOfFile((const void *)queue);
      CloseHandle(map);
      queue = 0;
    }
  }
  if (queue) note(S_menu, (int)(queue->data[0] ? 100 + queue->data[0] : queue->data[1]), now);
}

static void look_inside(u32 client, u32 now)
{
  static inside seen;
  static u32 block, of, hook_was, put_was, put_at, client_was, session_was, port_was;
  static int sessions, asked;
  u32 server = client ? peek_u32(&dipo, client) : 0, hook = server ? peek_u32(&dipo, server + SERVER_COPY) : 0;
  u32 thunk[4];
  if (of != dipo.pid) block = hook_was = 0;
  of = dipo.pid;
  if (hook && hook != hook_was) {
    hook_was = hook;
    int ours = peek(&dipo, hook, thunk, sizeof thunk) && thunk[0] == (u32)THUNK;
    int ready = ours && peek_u32(&dipo, thunk[2]) == INSIDE_MAGIC;
    if (ready) block = thunk[2];
    note(S_hook, ready ? 1 : ours ? 2 : 0, now);
  }
  if (!block || !peek(&dipo, block, &seen, __builtin_offsetof(inside, aes))) return;
  if (seen.put != put_was) put_at = now + !now;
  if (seen.client_session != client_was) sessions += seen.client_session != 0;
  if (seen.session != session_was || seen.port != port_was) asked += seen.port != 0;
  put_was = seen.put;
  client_was = seen.client_session;
  session_was = seen.session;
  port_was = seen.port;
  note(S_on, (int)seen.on, now);
  note(S_fingers, (int)seen.fingers, now);
  note(S_data, put_at && now - put_at < 2000, now);
  note(S_infos, (int)seen.is.infos, now);
  note(S_sessions, sessions, now);
  note(S_asked, asked, now);
  note(S_came, (int)seen.is.came, now);
  note(S_ended, (int)seen.is.ended, now);
  note(S_sealed, (int)seen.sealed, now);
  note(S_port, seen.port != 0, now);
  note(S_again, (int)seen.again, now);
  note(S_taps, (int)seen.taps, now);
  note(S_key, peek_u32(&dipo, DIPO_KEY) != seen.lib + LIB_BUTTON, now);
}

static void look_dipo(u32 now)
{
  static u32 was[3], times[3];
  static const int CHANGED[3] = { S_client, S_screen, S_input };
  u32 all[25], word[2];
  if (dipo.state != OURS) {
    look_menu(0, now);
    return;
  }
  if (!peek(&dipo, DIPO_CLIENT, all, DIPO_STREAM - DIPO_CLIENT + 1) || !peek(&dipo, DIPO_AWAY, word, sizeof word)) {
    drop(&dipo);
    return;
  }
  const u8 *bytes = (const u8 *)all;
  const u32 is[3] = { all[0], all[(DIPO_SCREEN - DIPO_CLIENT) / 4], all[(DIPO_INPUT - DIPO_CLIENT) / 4] };
  note(S_away, (int)word[0], now);
  note(S_word, (int)word[1], now);
  note(S_state, all[0] ? (int)peek_u32(&dipo, all[0] + CLIENT_STATE) : -1, now);
  note(S_session, (int)all[(DIPO_SESSION - DIPO_CLIENT) / 4], now);
  note(S_plays, bytes[DIPO_STREAM - DIPO_CLIENT], now);
  note(S_kind, (int)all[(DIPO_ASK_KIND - DIPO_CLIENT) / 4], now);
  note(S_ask, bytes[DIPO_ASK - DIPO_CLIENT], now);
  note(S_asknot, bytes[DIPO_ASK_NOT - DIPO_CLIENT], now);
  if (is[1]) note(S_owner, (int)peek_u32(&dipo, is[1] + 0x1C), now);
  for (int i = 0; i < 3; i++) {
    if (is[i] && is[i] != was[i]) times[i]++;
    was[i] = is[i];
    note(CHANGED[i], is[i] ? (int)times[i] : 0, now);
  }
  look_menu(is[0], now);
  look_inside(is[0], now);
}

static void look_states(u32 now)
{
  static u32 found_at, clock_at;
  int was = mode;
  if (!sampling) paces[was].ms += now - state_at;
  if (!found_at || now - found_at >= (app.state && dipo.state ? SWEEP_MS : KEEP_MS)) {
    found_at = now + !now;
    find_targets();
  }
  if (now - clock_at >= 1000) {
    clock_at = now;
    look_clock(now);
  }
  look_app(now);
  look_dipo(now);
  note(S_app, app.state, now);
  note(S_dipo, dipo.state, now);
  int is = NO_APP;
  if (app.state == OURS) {
    int layout = (int)in.app_layout[0], map = last_value[S_map];
    if (layout == 4 && in.carplay_live[0] == CARPLAY_LIVE_ACTIVE && !in.carplay_busy[0] && shell_ready) is = map ? FULL_MAP : FULL;
    else if (layout == 3 || layout == 4) is = WAITING;
    else is = map ? HIDDEN_MAP : HIDDEN;
  }
  state_at = now;
  if (is == was) return;
  if (was >= FULL && is < FULL) left_at = now + !now;
  mode = is;
  mode_since = now;
  forget_pictures();
  sweep_wanted = 1;
  SetEvent(keeper_wake);
}

static DWORD pace_thread(void *unused)
{
  (void)unused;
  state_at = mode_since = changed_at = GetTickCount();
  while (!ending) {
    u32 now = GetTickCount();
    int playing = mode >= FULL;
    int quiet = !playing && now - changed_at >= QUIET_AFTER && last_value[S_session] < 2;
    if (now - state_at >= (quiet ? QUIET_MS : STATE_MS) || !state_at) look_states(now);
    playing = mode >= FULL && !sampling;
    if (!playing) forget_pictures();
    else if (!look_pictures(now)) drop(&app);
    Sleep(playing ? LOOK_MS : quiet ? QUIET_MS : STATE_MS);
  }
  return 0;
}

static HANDLE open_thread(u32 id)
{
  HANDLE h = os.open_thread(0x1F03FF, 0, id);
  return h ? h : os.open_thread(0, 0, id);
}

static int thread_units(HANDLE h, u32 *units, u32 *inside)
{
  u64 born, died, inside_, own;
  if (!os.thread_times(h, &born, &died, &inside_, &own)) return 0;
  *units = (u32)((inside_ + own) >> 10);
  *inside = (u32)(inside_ >> 10);
  return 1;
}

static u32 row_of(const char *name, u32 id, int priority)
{
  for (u32 i = 0; i < row_count; i++) {
    const char *a = rows[i].name, *b = name;
    while (*a && *a == *b) {
      a++;
      b++;
    }
    if (*a == *b && rows[i].id == id && rows[i].priority == priority) return i;
  }
  if (row_count == ROWS) return ROWS - 1;
  cost *r = &rows[row_count];
  int n = 0;
  for (; name[n] && n < NAME - 1; n++) r->name[n] = name[n];
  r->name[n] = 0;
  r->id = id;
  r->priority = priority;
  return row_count++;
}

static u32 used_by_app(void)
{
  u32 m[7], at = 0x10000, used = 0, pid = app.pid;
  HANDLE h = pid && os.query ? os.open_process(0, 0, pid) : 0;
  for (int i = 0; h && i < 4096 && at < 0x40000000u && os.query(h, (const void *)at, m, sizeof m); i++) {
    if (m[4] & 0x1000) used += m[3];
    if (m[0] + m[3] <= at) break;
    at = m[0] + m[3];
  }
  if (h) CloseHandle(h);
  return used;
}

static void sweep(u32 now)
{
  static process_entry p;
  static thread_entry t;
  static struct { u32 id; char name[NAME]; } programs[128];
  static u32 used_at;
  u32 count = 0, k = 0, ms = now - swept_at, self = 0;
  int same = sweeps && swept_mode == (u32)mode && (int)(swept_at - mode_since) >= 0 && !sampling;
  pace *to = &paces[mode];
  sweep_wanted = 0;
  swept_mode = (u32)mode;
  swept_at = now;
  for (u32 i = 0; os.idle && i < CORES; i++) {
    DWORD v = 0;
    if (!os.idle(i + 1, &v)) break;
    if (same) to->idle[i] += v - idle_was[i];
    idle_was[i] = v;
  }
  if (os.memory) {
    u32 m[8] = { 32 };
    os.memory(m);
    free_now = m[3] >> 10;
    free_least = smaller(free_least, free_now);
  }
  if (!used_at || now - used_at >= 60000) {
    used_at = now + !now;
    used_now = used_by_app() >> 10;
    if (used_now > used_most) used_most = used_now;
  }
  if (!os.open_thread || !os.thread_times || !os.thread_first || !os.thread_next) return;
  HANDLE h = os.snapshot(SNAP_PROCESSES | SNAP_THREADS | SNAP_NO_HEAPS, 0);
  if (h == INVALID_HANDLE_VALUE) return;
  sweeps++;
  p.size = sizeof p;
  for (BOOL ok = os.process_first(h, &p); ok && count < COUNT(programs); ok = os.process_next(h, &p)) {
    programs[count].id = p.id;
    if (same_name(p.exe, METER_EXE)) self = p.id;
    ascii(programs[count++].name, p.exe);
  }
  t.size = sizeof t;
  mute = 0;
  for (BOOL ok = os.thread_first(h, &t); ok; ok = os.thread_next(h, &t), k++) {
    u32 i = k, units, inside;
    if (i >= thread_count || threads[i].id != t.id) for (i = 0; i < thread_count && threads[i].id != t.id; i++) {}
    if (i == THREADS) continue;
    HANDLE one = open_thread(t.id);
    int known = one && thread_units(one, &units, &inside);
    if (one) CloseHandle(one);
    if (!known) {
      mute++;
      continue;
    }
    int single = t.owner == app.pid || t.owner == dipo.pid || t.owner == self;
    if (i == thread_count || threads[i].owner != t.owner || units < threads[i].ran || (single && !rows[threads[i].row].id)) {
      u32 n = 0;
      while (n < count && programs[n].id != t.owner) n++;
      threads[i] = (one_thread){ t.id, t.owner, units, inside, 0, row_of(n < count ? programs[n].name : "?", single ? t.id : 0, single || t.base == 255 ? t.base : -1) };
      if (i == thread_count) thread_count++;
    } else if (same) {
      cost *r = &rows[threads[i].row];
      r->units[mode] += units - threads[i].ran;
      r->all += units - threads[i].ran;
      r->inside += inside - threads[i].inside;
    }
    threads[i].ran = units;
    threads[i].inside = inside;
    threads[i].seen = sweeps;
  }
  os.snapshot_close(h);
  for (u32 i = 0; i < thread_count;) {
    if (threads[i].seen == sweeps) i++;
    else threads[i] = threads[--thread_count];
  }
  if (same) to->swept += ms;
  sweep_ms = GetTickCount() - now;
}

static u32 function_at(u32 at)
{
  u32 low = 0, high = COUNT(FUNCTION_AT);
  while (high - low > 1) {
    u32 middle = (low + high) / 2;
    if (FUNCTION_AT[middle] <= at) low = middle;
    else high = middle;
  }
  return low;
}

enum { IN_LIBRARY = 0x10000, IN_KERNEL = 0x20000, NOWHERE = 0x30000 };

static u32 place_of(u32 at)
{
  if (at - APP_TEXT < APP_TEXT_BYTES) return function_at(at & ~1u);
  if (at >> 31) return IN_KERNEL;
  for (u32 i = 0; i < library_count; i++) if (at - libraries[i].base < libraries[i].bytes) return IN_LIBRARY + i;
  return NOWHERE;
}

static void find_libraries(void)
{
  static module_entry m;
  HANDLE h = os.module_first && os.module_next ? os.snapshot(SNAP_MODULES | SNAP_NO_HEAPS, app.pid) : INVALID_HANDLE_VALUE;
  if (h == INVALID_HANDLE_VALUE) return;
  m.size = sizeof m;
  for (BOOL ok = os.module_first(h, &m); ok; ok = os.module_next(h, &m)) {
    u32 i = 0;
    while (i < library_count && libraries[i].base != m.base) i++;
    if (i == LIBRARIES) continue;
    libraries[i].base = m.base;
    libraries[i].bytes = m.bytes;
    ascii(libraries[i].name, m.name);
    if (i == library_count) library_count++;
  }
  os.snapshot_close(h);
}

static void file_name(wchar_t *path, const wchar_t *name) { wsprintfW(path, L"%s%s", folder, name); }

static int write_file(const wchar_t *path, const void *data, u32 n)
{
  DWORD put = 0;
  HANDLE h = CreateFileW(path, GENERIC_WRITE, 0, 0, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL | 0x80000000u, 0);
  if (h == INVALID_HANDLE_VALUE) return 0;
  int ok = WriteFile(h, data, n, &put, 0) && put == n;
  ok = FlushFileBuffers(h) && ok;
  CloseHandle(h);
  return ok;
}

static u32 read_file(const wchar_t *path, void *to, u32 room)
{
  DWORD got = 0;
  HANDLE h = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ, 0, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, 0);
  if (h == INVALID_HANDLE_VALUE) return 0;
  if (!ReadFile(h, to, room, &got, 0)) got = 0;
  CloseHandle(h);
  return got;
}

static u32 tries_of(const wchar_t *name)
{
  u32 mark[2];
  wchar_t path[320];
  file_name(path, name);
  return read_file(path, mark, sizeof mark) == sizeof mark && mark[0] == METER_ID ? mark[1] : 0;
}

static int mark_tries(const wchar_t *name, u32 tries)
{
  const u32 mark[2] = { METER_ID, tries };
  wchar_t path[320];
  file_name(path, name);
  if (tries) return write_file(path, mark, sizeof mark);
  return DeleteFileW(path);
}

static void sample(void)
{
  static u32 regs[256] __attribute__((aligned(16)));
  HANDLE h[24];
  u32 ran[24], row[24], n = 0, begin = GetTickCount(), pid = app.pid;
  int of = mode;
  sampled[of] = 1;
  if (!os.suspend || !os.resume || !os.context || !mark_tries(L"meter.sample", 1)) return;
  find_libraries();
  for (u32 i = 0; i < thread_count && n < COUNT(h); i++) {
    if (threads[i].owner != pid || !(h[n] = open_thread(threads[i].id))) continue;
    row[n] = threads[i].row;
    ran[n++] = threads[i].ran;
  }
  sampling = 1;
  if (os.priority) os.priority((HANDLE)65, 247);
  for (int first = 1; GetTickCount() - begin < SAMPLE_MS && mode == of && !ending; first = 0) {
    for (u32 i = 0; i < n; i++) {
      u32 units, inside;
      if (!thread_units(h[i], &units, &inside) || units == ran[i]) continue;
      u32 weight = units - ran[i];
      ran[i] = units;
      if (first) continue;
      regs[0] = 0x43;
      if (os.suspend(h[i]) == ~0u) {
        unread[of]++;
        continue;
      }
      BOOL ok = os.context(h[i], regs);
      os.resume(h[i]);
      if (!ok || !regs[16]) {
        unread[of]++;
        continue;
      }
      u32 where = place_of(regs[16]), from = where < IN_LIBRARY ? where : place_of(regs[15]), k = 0;
      if (from >= IN_LIBRARY) from = NOWHERE;
      while (k < SPOTS - 1 && spots[k].weight && (spots[k].where != where || spots[k].from != from || spots[k].row != row[i] || spots[k].mode != (u32)of)) k++;
      spots[k] = (spot){ where, from, (u32)of, row[i], spots[k].weight + weight };
      samples[of]++;
    }
    Sleep(SPOT_MS);
  }
  if (os.priority) os.priority((HANDLE)65, 254);
  sampling = 0;
  for (u32 i = 0; i < n; i++) CloseHandle(h[i]);
  mark_tries(L"meter.sample", 0);
  sweep_wanted = 1;
}

static void put(const char *s) { while (*s && text_len < TEXT - 2) text[text_len++] = *s++; }

static void put_wide(const char *s, int width)
{
  u32 begin = text_len;
  put(s);
  while (text_len - begin < (u32)width) put(" ");
}

static void number(u32 v, int width, int tenths)
{
  char t[16];
  int n = 15;
  t[n] = 0;
  do {
    t[--n] = (char)('0' + v % 10);
    v /= 10;
    if (tenths && n == 14) t[--n] = '.';
  } while (v || (tenths && n == 13));
  for (int i = 15 - n; i < width; i++) put(" ");
  put(t + n);
}

static void number_signed(int v)
{
  if (v < 0) put("-");
  number((u32)(v < 0 ? -v : v), 0, 0);
}

static void two(u32 v)
{
  if (v < 10) put("0");
  number(v, 0, 0);
}

static void span(u32 ms)
{
  number(ms / 3600000, 0, 0);
  put(":");
  two(ms / 60000 % 60);
  put(":");
  two(ms / 1000 % 60);
}

static void line(const char *name, u32 v)
{
  put(name);
  number(v, 0, 0);
}

static u32 share(u32 part, u32 times, u32 all) { return all ? (u32)((double)part * times / all) : 0; }

static void put_spread(const char *name, const spread *s)
{
  if (!s->n) return;
  put("  ");
  put_wide(name, 21);
  number(share(s->sum, 10, s->n), 7, 1);
  number(share_of(s, 50), 6, 0);
  number(share_of(s, 95), 6, 0);
  number(share_of(s, 99), 6, 0);
  number(s->most, 6, 0);
  put("\r\n");
}

static void put_pace(int m)
{
  static const char *const STAGE[STAGES] = { "  for its turn", "  for Qt", "  in drawing", "  for the screen" };
  static const struct { u32 below; const char *name; } STEP[] = {
    { 25, "1 refresh" }, { 42, "2" }, { 59, "3" }, { 75, "4" }, { 109, "5-6" }, { 209, "7-12" }, { ~0u, "more" }
  };
  const pace *p = &paces[m];
  put("\r\n");
  put(MODE_NAMES[m]);
  put(", ");
  span(p->ms);
  put(m >= FULL ? "\r\n  pictures: arrived " : "\r\n  map pictures ");
  if (m >= FULL) {
    number(p->arrived, 0, 0);
    put(" (");
    number(share(p->arrived, 10000, p->ms), 0, 1);
    line("/s), decoded ", p->decoded);
    line(", shown ", p->shown);
    put(" (");
    number(share(p->shown, 10000, p->ms), 0, 1);
    line("/s), decoded but never shown ", p->skipped);
    put(" (");
    number(share(p->skipped, 1000, p->skipped + p->shown), 0, 1);
    line("%), of these with the next close behind ", p->bunched);
    line(", drawn again ", p->redrawn);
    line(", key pictures ", p->keys);
    put("\r\n  map pictures ");
  }
  number(p->flips, 0, 0);
  put(" (");
  number(share(p->flips, 10000, p->ms), 0, 1);
  put("/s)\r\n");
  if (p->came.n || p->flip.n) put("  ms                      mean   half   95%   99%  most\r\n");
  put_spread("between arrivals", &p->came);
  put_spread("arrived to decoded", &p->decode);
  put_spread("decoded to shown", &p->draw);
  for (int i = 0; i < STAGES; i++) put_spread(STAGE[i], &p->stage[i]);
  put_spread("arrived to shown", &p->whole);
  put_spread("touch to new picture", &p->touch);
  put_spread("between shown", &p->gap);
  put_spread("between map pictures", &p->flip);
  put_spread("queue, pictures", &p->queue);
  put_spread("held by the GPU", &p->held);
  if (!p->gap.n) return;
  put("  between shown, in screen refreshes\r\n");
  for (u32 i = 0, k = 0; i < COUNT(STEP); i++) {
    u32 n = 0;
    for (; k < BINS && (k < STEP[i].below); k++) n += p->gap.bin[k];
    put("    ");
    put_wide(STEP[i].name, 10);
    number(n, 8, 0);
    number(share(n, 1000, p->gap.n), 7, 1);
    put("% ");
    for (u32 bar = share(n, 1000, p->gap.n) / 25; bar; bar--) put("#");
    put("\r\n");
  }
  line("  gaps of 3 refreshes and more: from the phone ", p->source[FROM_PHONE]);
  line(", from the decoder ", p->source[FROM_DECODER]);
  line(", from drawing ", p->source[FROM_DRAWING]);
  put("\r\n");
}

static u32 row_share(const cost *r, int m)
{
  return share(share(r->units[m], 64, 625), 1000, paces[m].swept);
}

static void put_share(int m, u32 part)
{
  if (paces[m].swept) number(part, 9, 1);
  else put("        -");
}

static void put_thread(const cost *r)
{
  put(r->name);
  if (r->priority >= 0) line(" ", (u32)r->priority);
  if (r->id) {
    const char *known = 0;
    for (u32 i = 0; r->name[0] == 'O' && i < COUNT(THREAD_NAMES); i++) if (THREAD_NAMES[i].priority == r->priority) known = THREAD_NAMES[i].name;
    put(" ");
    if (known) put(known);
    else line("#", r->id & 0xFFFFu);
  }
}

static void put_row(const cost *r, const char *kind)
{
  u32 begin = text_len;
  put("  ");
  put(kind);
  put_thread(r);
  while (text_len - begin < 44) put(" ");
  for (int m = 0; m < MODES; m++) put_share(m, row_share(r, m));
  number(share(r->inside, 100, r->all), 9, 0);
  put("%\r\n");
}

static void put_costs(void)
{
  u32 cores = os.processors ? os.processors() : 0;
  put("\r\nprocessor, percent of one core               ");
  for (int m = 0; m < MODES; m++) {
    for (u32 i = (u32)strlen(MODE_NAMES[m]); i < 9; i++) put(" ");
    put(MODE_NAMES[m]);
  }
  put(" in kernel\r\n");
  for (u32 i = 0; i < smaller(cores, CORES) && os.idle; i++) {
    line("  core ", i);
    put(" idle                               ");
    for (int m = 0; m < MODES; m++) put_share(m, share(paces[m].idle[i], 1000, paces[m].swept));
    put("\r\n");
  }
  for (int single = 1; single >= 0; single--) {
    for (u32 n = 0; n < (single ? 40u : 12u); n++) {
      static u8 done[ROWS];
      u32 best = ROWS, most = single ? 0 : 4;
      if (!n) for (u32 i = 0; i < ROWS; i++) done[i] = 0;
      for (u32 i = 0; i < row_count; i++) {
        u32 top = 0;
        for (int m = 0; m < MODES; m++) if (row_share(&rows[i], m) > top) top = row_share(&rows[i], m);
        if (done[i] || !!rows[i].id != single || top <= most) continue;
        most = top;
        best = i;
      }
      if (best == ROWS) break;
      done[best] = 1;
      put_row(&rows[best], single ? "" : "all of ");
    }
  }
}

static const char *function_name(u32 i)
{
  const char *s = FUNCTION_NAMES;
  while (i--) s += strlen(s) + 1;
  return s;
}

static void put_place(u32 where)
{
  put(where < IN_LIBRARY ? function_name(where) : where < IN_KERNEL ? libraries[where - IN_LIBRARY].name : where == IN_KERNEL ? "kernel" : "elsewhere");
}

static void put_spots(int m)
{
  u32 all = 0, limit = ~0u, last = SPOTS;
  if (!samples[m]) return;
  for (u32 i = 0; i < SPOTS; i++) if (spots[i].mode == (u32)m) all += spots[i].weight;
  put("\r\nwhere OnlyCarPlay's time goes, ");
  put(MODE_NAMES[m]);
  line(", ", samples[m]);
  line(" samples, not readable ", unread[m]);
  put("\r\n");
  for (int n = 0; n < 48; n++) {
    u32 best = SPOTS;
    for (u32 i = 0; i < SPOTS; i++) {
      const spot *s = &spots[i];
      if (s->mode != (u32)m || !s->weight || s->weight > limit || (s->weight == limit && i <= last)) continue;
      if (best == SPOTS || s->weight > spots[best].weight) best = i;
    }
    if (best == SPOTS) break;
    limit = spots[best].weight;
    last = best;
    number(share(limit, 1000, all), 7, 1);
    put("%  ");
    put_place(spots[best].where);
    if (spots[best].where >= IN_LIBRARY && spots[best].from < IN_LIBRARY) {
      put(" from ");
      put_place(spots[best].from);
    }
    put(" in ");
    put_thread(&rows[spots[best].row]);
    put("\r\n");
  }
}

static void put_time(u32 ms_of_day)
{
  u32 t = ms_of_day % 86400000u;
  if (t < 36000000) put("0");
  span(t);
  put(t % 1000 < 100 ? t % 1000 < 10 ? ".00" : ".0" : ".");
  number(t % 1000, 0, 0);
}

static u32 clock_at(u32 at)
{
  const event *best = 0;
  for (u32 n = 0; n < smaller(event_count, EVENTS); n++) {
    const event *e = &events[n];
    if (e->what == S_clock && (!best || ((int)(e->at - at) <= 0 && (int)(e->at - best->at) > 0))) best = e;
  }
  return best ? at + (u32)best->value - best->at : at;
}

static void put_worst(void)
{
  if (!worst[0].gap) return;
  put("\r\nlongest delays of our own\r\n  time          view       gap  phone decode  draw   turn    Qt  drawing  screen  queue  held  map  looked\r\n");
  for (int i = 0; i < WORST && worst[i].gap; i++) {
    const bad_gap *g = &worst[i];
    put("  ");
    put_time(clock_at(g->at));
    put("  ");
    put_wide(MODE_NAMES[g->mode], 9);
    number(g->gap, 5, 0);
    number(g->phone, 7, 0);
    number(g->decode, 7, 0);
    number(g->draw, 6, 0);
    number(g->stage[FOR_TURN], 7, 0);
    number(g->stage[FOR_QT], 6, 0);
    number(g->stage[IN_DRAW], 9, 0);
    number(g->stage[FOR_SCREEN], 8, 0);
    number(g->queue, 7, 0);
    number(g->held, 6, 0);
    put(g->flip ? "  yes" : "   no");
    number(g->late, 8, 0);
    put("\r\n");
  }
}

static void put_events(void)
{
  static int was[STATE_COUNT];
  static u8 known[STATE_COUNT];
  u32 total = event_count, lost = total > EVENTS ? total - EVENTS : 0, offset = 0, at = 0;
  for (int i = 0; i < STATE_COUNT; i++) known[i] = 0;
  put("\r\ntimeline");
  for (u32 n = 0; n < total; n++) {
    if (n == EVENTS_KEPT && lost) {
      line("\r\n... ", lost);
      put(" changes are not kept ...");
      n += lost;
    }
    event e = events[n < EVENTS_KEPT ? n : EVENTS_KEPT + (n - EVENTS_KEPT) % (EVENTS - EVENTS_KEPT)];
    if (e.what == S_clock) {
      offset = (u32)e.value - e.at;
      continue;
    }
    if (e.what >= STATE_COUNT) continue;
    if (!at || e.at != at) {
      put("\r\n");
      put_time(e.at + offset);
    }
    at = e.at;
    put(" ");
    put(STATE_NAMES[e.what]);
    put(" ");
    if (known[e.what] && e.what != S_gap) {
      number_signed(was[e.what]);
      put(">");
    }
    number_signed(e.value);
    known[e.what] = 1;
    was[e.what] = e.value;
  }
  put("\r\n");
}

static void put_trace(void)
{
  u32 n = trace_count > TRACE ? trace_count - TRACE : 0, was = 0;
  if (!trace_count) return;
  put("\r\nthe last pictures: ms after the one before, to decoded, to shown or -, m after a map picture");
  for (u32 i = 0; n < trace_count; n++, i++) {
    const traced *t = &trace[n % TRACE];
    put(i % 16 ? " " : "\r\n");
    number(i ? smaller(t->ts - was, 9999) : 0, 0, 0);
    line("/", t->decode);
    if (t->shown) line("/", t->shown);
    else put("/-");
    if (t->flip) put("m");
    was = t->ts;
  }
  put("\r\n");
}

static u32 own_share(void)
{
  u32 best = 0;
  for (int m = 0; m < MODES; m++) {
    u32 all = 0;
    for (u32 i = 0; i < row_count; i++) if (rows[i].id && rows[i].name[0] == 'M') all += row_share(&rows[i], m);
    if (all > best) best = all;
  }
  return best;
}

static void report(void)
{
  static const char *const STATE[] = { "not running", "this build", "another build, not measured" };
  u16 t[8] = { 0 };
  u32 now = GetTickCount(), late = 0, most = 0;
  text_len = 0;
  if (os.local_time) os.local_time(t);
  put("OnlyCarPlay meter " METER_LETTERS " for " METER_VERSION ", ");
  number(t[0], 0, 0);
  put("-");
  two(t[1]);
  put("-");
  two(t[3]);
  put(" ");
  put_time(clock_now());
  put(", recorded ");
  span(now - began);
  put("\r\nOnlyCarPlay: ");
  put(STATE[app.state]);
  put(". DiPO: ");
  put(STATE[dipo.state]);
  line("\r\nmemory in kB: free ", free_now);
  line(", least ", free_least == ~0u ? 0 : free_least);
  line(", OnlyCarPlay ", used_now);
  line(", most ", used_most);
  for (int m = 0; m < MODES; m++) {
    late += paces[m].late;
    if (paces[m].latest > most) most = paces[m].latest;
  }
  put("\r\nthe meter: ");
  number(own_share(), 0, 1);
  line("% of one core at most, ", reads);
  line(" reads, ", looks_all);
  line(" looks at the pictures, late ", late);
  line(", longest pause ", most);
  line(" ms, a look at all threads takes ", sweep_ms);
  line(" ms, threads that do not say their time ", mute);
  put("\r\nnot on this unit:");
  u32 missing = 0;
  for (u32 i = 0; i < COUNT(SYSTEM_NAMES); i++) {
    if (*SYSTEM_NAMES[i].at) continue;
    put(" ");
    put(SYSTEM_NAMES[i].name);
    missing++;
  }
  put(missing ? "\r\n" : " nothing is missing\r\n");
  for (int m = MODES - 1; m >= 0; m--) if (paces[m].ms >= 1000 && m != NO_APP) put_pace(m);
  put_worst();
  put_costs();
  for (int m = MODES - 1; m >= 0; m--) put_spots(m);
  put_trace();
  put_events();
}

static int is_stick(const WIN32_FIND_DATAW *f)
{
  const wchar_t *s = f->cFileName;
  if (!(f->dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) || s[0] != 'U' || s[1] != 'H' || !s[2]) return 0;
  for (s += 2; *s; s++) if (*s < '0' || *s > '9') return 0;
  return 1;
}

static int save_to_stick(const wchar_t *stick)
{
  wchar_t path[320];
  report();
  wsprintfW(path, L"\\%s\\OnlyCarPlay-meter-" METER_VERSION ".txt", stick);
  if (!write_file(path, text, text_len)) return 0;
  file_name(path, L"meter-before.txt");
  u32 n = read_file(path, text, TEXT);
  wsprintfW(path, L"\\%s\\OnlyCarPlay-meter-" METER_VERSION "-before.txt", stick);
  return !n || write_file(path, text, n);
}

static void look_stick(int fresh)
{
  static WIN32_FIND_DATAW f;
  static wchar_t was[16];
  static int tries;
  HANDLE h = FindFirstFileW(L"\\UH*", &f);
  int found = 0;
  if (h != INVALID_HANDLE_VALUE) {
    do found = is_stick(&f) && ihu_wcslen(f.cFileName) < 16; while (!found && FindNextFileW(h, &f));
    FindClose(h);
  }
  u32 now = GetTickCount();
  if (!found || !same_name(was, f.cFileName)) {
    int n = 0;
    for (; found && f.cFileName[n]; n++) was[n] = f.cFileName[n];
    was[n] = 0;
    tries = found ? 5 : 0;
    note(S_stick, found, now);
    return;
  }
  if (fresh) tries = 5;
  if (!tries) return;
  tries = save_to_stick(was) ? 0 : tries - 1;
  if (!tries) note(S_stick, 2, GetTickCount());
}

static int save_to_folder(void)
{
  wchar_t path[320];
  report();
  file_name(path, L"meter.txt");
  return write_file(path, text, text_len);
}

static DWORD keeper_thread(void *unused)
{
  u32 saved_at = GetTickCount(), saved_events = 0, proven = 0;
  (void)unused;
  while (!ending) {
    WaitForSingleObject(keeper_wake, KEEP_MS);
    u32 now = GetTickCount();
    if ((sweep_wanted && now - swept_at >= 1000) || now - swept_at >= SWEEP_MS) sweep(now);
    if (!proven && now - began >= PROVEN_MS) proven = (u32)mark_tries(L"meter.try", 0);
    if (may_sample && mode >= HIDDEN_MAP && !sampled[mode] && (int)(now - mode_since) >= SAMPLE_AFTER) sample();
    int stopped = left_at && (int)(now - left_at) >= 5000 && mode < FULL && now - saved_at >= SAVE_MS;
    int fresh = stopped || (now - saved_at >= SAVE_IDLE_MS && event_count != saved_events);
    if (fresh) {
      if (stopped) left_at = 0;
      save_to_folder();
      saved_at = now;
      saved_events = event_count;
    }
    look_stick(fresh);
  }
  if (event_count != saved_events) save_to_folder();
  ended = 1;
  return 0;
}

static int start(DWORD (*fn)(void *), int priority)
{
  DWORD id;
  HANDLE h = CreateThread(0, 64 * 1024, fn, 0, 0x10000, &id);
  if (!h) return 0;
  if (os.priority) os.priority(h, priority);
  CloseHandle(h);
  return 1;
}

static void measure(void)
{
  wchar_t path[320], before[320];
  find_system();
  if (!os.snapshot || !os.snapshot_close || !os.process_first || !os.process_next || !os.open_process || !os.read) return;
  file_name(path, L"meter.txt");
  file_name(before, L"meter-before.txt");
  if (os.move && ihu_file_exists(path)) {
    DeleteFileW(before);
    os.move(path, before);
  }
  for (int i = 0; i < STATE_COUNT; i++) last_value[i] = (int)0x80000000;
  sort_fields(PICTURE_FIELDS, COUNT(PICTURE_FIELDS));
  sort_fields(STATE_FIELDS, COUNT(STATE_FIELDS));
  may_sample = !tries_of(L"meter.sample");
  InitializeCriticalSection(&events_lock);
  keeper_wake = CreateEventW(0, 0, 0, 0);
  if (keeper_wake && start(pace_thread, 248)) start(keeper_thread, 254);
}

static int run_qt(void)
{
  static char words[1024], *argv[17];
  static u64 program[128];
  static wchar_t path[260];
  int argc = 0, n = 0, len = (int)GetModuleFileNameW(0, path, 260);
  const wchar_t *c = ihu_cmdline;
  argv[argc++] = words;
  for (int i = 0; i < len; i++) words[n++] = path[i] < 128 ? (char)path[i] : '?';
  words[n++] = 0;
  while (c && *c && argc < 16 && n < 1000) {
    while (*c == ' ' || *c == '\t') c++;
    if (!*c) break;
    argv[argc++] = words + n;
    for (int quoted = 0; *c && n < 1000 && (quoted || (*c != ' ' && *c != '\t')); c++) {
      if (*c == '"') quoted = !quoted;
      else words[n++] = *c < 128 ? (char)*c : '?';
    }
    words[n++] = 0;
  }
  HANDLE qt = LoadLibraryW(L"Qt5Core.dll");
  void *(*make)(void *, int *, char **, int) = qt ? GetProcAddressW(qt, L"??0QCoreApplication@@QAA@AAHPAPADH@Z") : 0;
  int (*loop)(void) = qt ? GetProcAddressW(qt, L"?exec@QCoreApplication@@SAHXZ") : 0;
  if (!make || !loop) return 1;
  make(program, &argc, argv, 0x050100);
  return loop();
}

static DWORD rest_thread(void *unused)
{
  (void)unused;
  Sleep(PROVEN_MS);
  mark_tries(L"meter.try", TRIES_MEASURED);
  return 0;
}

int ihu_main(void)
{
  int n = (int)GetModuleFileNameW(0, folder, 260);
  for (int up = 0; up < 2; up++) {
    while (n > 0 && folder[n - 1] != '\\') n--;
    if (n) n--;
  }
  if (n <= 0) return 1;
  wsprintfW(folder + n, L"\\data\\");
  folder[n + 5] = 0;
  CreateDirectoryW(folder, 0);
  folder[n + 5] = '\\';
  began = GetTickCount();
  u32 tries = tries_of(L"meter.try");
  if (tries > TRIES_MEASURED) return 0;
  int marked = mark_tries(L"meter.try", tries + 1);
  if (tries == TRIES_MEASURED) start(rest_thread, 254);
  else if (marked) measure();
  int rc = run_qt();
  ending = 1;
  if (keeper_wake) SetEvent(keeper_wake);
  for (int i = 0; keeper_wake && !ended && i < 150; i++) Sleep(20);
  if (tries < TRIES_MEASURED) mark_tries(L"meter.try", 0);
  return rc;
}
