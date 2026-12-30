#include "app.h"
#include "diag.h"

#if IPLAYVIEW_DIAG

enum {
  HIST_SUB_BITS = 6,
  HIST_SUB = 1 << HIST_SUB_BITS,
  HIST_GROUPS = 16,
  HIST_BUCKETS = HIST_SUB * (HIST_GROUPS + 1) + 1,
  DIAG_FILE_CAP = 16384,
  DIAG_ENTRY_CAP = 6144,
  STARTUP_CAP = 1024,
  HANDOFF_CAP = 8192
};

enum {
  M_ARRIVE_INT = 0,
  M_ARRIVE_TO_FEED,
  M_FEED_TO_DECODE,
  M_ARRIVE_TO_DECODE,
  M_DECODE_INT,
  M_DECODE_TO_DRAW,
  M_ARRIVE_TO_DRAW,
  M_DRAW_CALL,
  M_DRAW_INT,
  M_CALLBACK_WAIT,
  M_RENDER_WAIT,
  M_DECODE_TO_ENTER,
  M_FIRST_DRAW_CALL,
  M_STEADY_DRAW_CALL,
  M_MIRROR_CONVERT,
  M_MIRROR_FLIP_WORK,
  M_MIRROR_DECODE_TO_FLIP,
  M_MIRROR_ARRIVE_TO_FLIP,
  M_MIRROR_FLIP_INT,
  M_COUNT
};

typedef struct {
  u32 count;
  u32 min_us;
  u32 max_us;
  u32 buckets[HIST_BUCKETS];
} diag_hist;

typedef struct {
  u32 count;
  u32 p50_us;
  u32 p95_us;
  u32 min_us;
  u32 max_us;
} diag_stat;

typedef struct {
  u32 count;
  diag_bgra_probe last;
} diag_buffer;

typedef struct {
  int active;
  int ended;
  int has_data;
  int end_reason;
  u32 restore_issues;
  int disconnected;
  int width;
  int height;
  int mirror_mode;
  u64 start_t;
  u64 end_t;
  u64 prev_arrive_t;
  u64 prev_dec_out_t;
  u64 prev_draw_t;
  u64 prev_flip_t;
  u64 post_t;
  u64 update_t;
  u32 arrived;
  u32 decoded;
  u32 drawn;
  u32 redraws;
  u32 sup_ring;
  u32 sup_dec_queue;
  u32 sup_dec_batch;
  u32 sup_gl;
  u32 sup_callback;
  u32 sup_render;
  u32 sup_before_first;
  u32 skip_wait_sps;
  u32 skip_covered;
  u32 skip_gl_size;
  u32 skip_gl_probe;
  u32 fail_ring_invalid;
  u32 fail_ring_lost;
  u32 fail_dec_queue_full;
  u32 fail_dec_alloc;
  u32 fail_dec_feed;
  u32 fail_dec_omx_err;
  u32 fail_dec_incomplete;
  u32 fail_dec_refill;
  u32 fail_dec_open;
  u32 fail_gl_draw;
  u32 mirror_flips;
  u32 direct_flips;
  u32 mirror_superseded;
  u32 mirror_cancelled;
  u32 mirror_fail;
  u32 mirror_open_fail;
  diag_buffer buffers[2];
  diag_hist hist[M_COUNT];
} diag_session;

typedef struct {
  u32 run_id;
  int end_reason;
  u32 restore_issues;
  int disconnected;
  int width;
  int height;
  int mirror_mode;
  u64 duration_ms;
  u32 arrived;
  u32 decoded;
  u32 drawn;
  u32 redraws;
  u32 sup_ring;
  u32 sup_dec_queue;
  u32 sup_dec_batch;
  u32 sup_gl;
  u32 sup_callback;
  u32 sup_render;
  u32 sup_before_first;
  u32 skip_wait_sps;
  u32 skip_covered;
  u32 skip_gl_size;
  u32 skip_gl_probe;
  u32 fail_ring_invalid;
  u32 fail_ring_lost;
  u32 fail_dec_queue_full;
  u32 fail_dec_alloc;
  u32 fail_dec_feed;
  u32 fail_dec_omx_err;
  u32 fail_dec_incomplete;
  u32 fail_dec_refill;
  u32 fail_dec_open;
  u32 fail_gl_draw;
  u32 mirror_flips;
  u32 direct_flips;
  u32 mirror_superseded;
  u32 mirror_cancelled;
  u32 mirror_fail;
  u32 mirror_open_fail;
  diag_buffer buffers[2];
  diag_stat stats[M_COUNT];
} diag_summary;

typedef struct {
  char *buf;
  u32 len;
  u32 cap;
} text_buf;

typedef BOOL (*qpc_fn)(u64 *);

static sys_lock diag_lock, clock_lock, flush_lock;
static const char handoff_end[] = "handoff_complete=1\n";
static char handoffs[HANDOFF_CAP + sizeof handoff_end - 1];
static u32 handoff_len, launch_tick;
static int handoff_dirty, handoff_pending;
static const char handoff_header[] = "handoff v";
static char startup[STARTUP_CAP], previous[STARTUP_CAP];
static u32 startup_len, startup_written, previous_len, milestones;
static int startup_writable;
static const char startup_header[] = "=== iPlayView startup v";
static u32 read_log(const wchar_t *path, char *buf, u32 cap, const char *header, int *readable);
static int diag_ready;
static qpc_fn qpc_counter, qpc_freq_fn;
static u64 clock_freq = 1000u;
static int clock_is_qpc;
static u64 tick_hi;
static u32 tick_prev;
static volatile int mirror_off_cached;
static int persistent_mirror_mode;
static u32 run_counter;
static diag_session cur;
static char diag_entry[DIAG_ENTRY_CAP];
static char diag_file_buf[DIAG_FILE_CAP];

static const char *const metric_labels[M_COUNT] = {
  "arrive_interval [ring_read_prev -> ring_read]",
  "arrive_to_feed [ring_read -> omx_empty_buf]",
  "feed_to_decode [omx_empty_buf -> omx_fill_done]",
  "arrive_to_decode [ring_read -> omx_fill_done]",
  "decode_interval [omx_fill_done_prev -> omx_fill_done]",
  "decode_to_draw [omx_fill_done -> gl_draw_submit]",
  "arrive_to_draw [ring_read -> gl_draw_submit]",
  "draw_call [gl_draw_enter -> gl_draw_exit]",
  "draw_interval [gl_draw_submit_prev -> gl_draw_submit]",
  "callback_wait [frame_ready_post -> on_frame]",
  "render_wait [window_update -> after_rendering]",
  "decode_to_enter [omx_fill_done -> gl_draw_enter]",
  "first_draw_call [gl_draw_enter -> gl_draw_exit]",
  "steady_draw_call [gl_draw_enter -> gl_draw_exit]",
  "mirror_convert [mirror_nv12_start -> mirror_nv12_end]",
  "mirror_flip_work [mirror_nv12_start -> dtd_flip_done]",
  "mirror_decode_to_flip [omx_fill_done -> dtd_flip_done]",
  "mirror_arrive_to_flip [ring_read -> dtd_flip_done]",
  "mirror_flip_interval [dtd_flip_done_prev -> dtd_flip_done]",
};

static u64 u64_div(u64 num, u64 den)
{
  if (!den || num < den) return 0;
  u64 q = 0, r = 0;
  for (int i = 0; i < 64; i++) {
    r = (r << 1) | (num >> 63);
    num <<= 1;
    q <<= 1;
    if (r >= den) {
      r -= den;
      q |= 1u;
    }
  }
  return q;
}

static u32 sat_add(u32 a, u32 b)
{
  return b > 0xFFFFFFFFu - a ? 0xFFFFFFFFu : a + b;
}

static u32 ticks_to_us(u64 dt)
{
  if (!dt) return 0;
  if (!clock_is_qpc) return dt >= 4294967ull ? 0xFFFFFFFFu : (u32)dt * 1000u;
  if (clock_freq == 1000000ull) return dt > 0xFFFFFFFFull ? 0xFFFFFFFFu : (u32)dt;
  u64 sec = u64_div(dt, clock_freq);
  if (sec >= 4294ull) return 0xFFFFFFFFu;
  u64 rem = dt - sec * clock_freq;
  u64 us;
  if (rem <= 0xFFFFFFFFull) {
    us = u64_div(rem * 1000000ull + (clock_freq >> 1), clock_freq);
  } else {
    u64 scale = u64_div(clock_freq + 999999ull, 1000000ull);
    us = u64_div(rem + (scale >> 1), scale);
  }
  u64 total = sec * 1000000ull + us;
  return total > 0xFFFFFFFFull ? 0xFFFFFFFFu : (u32)total;
}

static u64 ticks_to_ms(u64 dt)
{
  if (!dt) return 0;
  if (!clock_is_qpc) return dt;
  if (clock_freq == 1000000ull) return u64_div(dt + 500u, 1000u);
  u64 sec = u64_div(dt, clock_freq);
  u64 rem = dt - sec * clock_freq;
  u64 ms;
  if (rem <= 0xFFFFFFFFull) {
    ms = u64_div(rem * 1000ull + (clock_freq >> 1), clock_freq);
  } else {
    u64 scale = u64_div(clock_freq + 999ull, 1000ull);
    ms = u64_div(rem + (scale >> 1), scale);
  }
  return sec * 1000ull + ms;
}

static u32 hist_bucket(u32 us)
{
  if (us < HIST_SUB) return us;
  u32 msb = 31u - (u32)__builtin_clz(us);
  u32 group = msb - (HIST_SUB_BITS - 1u);
  if (group > HIST_GROUPS) return HIST_BUCKETS - 1;
  u32 shift = group - 1u;
  return (group << HIST_SUB_BITS) | ((us >> shift) & (HIST_SUB - 1u));
}

static void hist_bucket_range(u32 idx, u32 *lo, u32 *hi)
{
  if (idx < HIST_SUB) {
    *lo = idx;
    *hi = idx;
    return;
  }
  if (idx >= HIST_BUCKETS - 1) {
    *lo = 1u << (HIST_SUB_BITS + HIST_GROUPS);
    *hi = 0xFFFFFFFFu;
    return;
  }
  u32 group = idx >> HIST_SUB_BITS;
  u32 sub = idx & (HIST_SUB - 1u);
  u32 shift = group - 1u;
  *lo = (HIST_SUB + sub) << shift;
  *hi = *lo + ((1u << shift) - 1u);
}

static void hist_add(diag_hist *h, u32 us)
{
  if (!h->count) {
    h->min_us = us;
    h->max_us = us;
  } else {
    if (us < h->min_us) h->min_us = us;
    if (us > h->max_us) h->max_us = us;
  }
  if (h->count < 0xFFFFFFFFu) {
    h->count++;
    u32 idx = hist_bucket(us);
    if (h->buckets[idx] < 0xFFFFFFFFu) h->buckets[idx]++;
  }
}

static u32 hist_quantile(const diag_hist *h, u32 pct)
{
  if (!h->count) return 0;
  if (h->count == 1 || h->min_us == h->max_us) return h->min_us;
  u32 q = h->count / 100u;
  u32 r = h->count % 100u;
  u32 rank = q * pct + (r * pct + 99u) / 100u;
  if (!rank) rank = 1;
  u32 seen = 0;
  for (u32 i = 0; i < HIST_BUCKETS; i++) {
    seen = sat_add(seen, h->buckets[i]);
    if (seen < rank) continue;
    u32 lo = 0, hi = 0;
    hist_bucket_range(i, &lo, &hi);
    if (lo < h->min_us) lo = h->min_us;
    if (hi > h->max_us) hi = h->max_us;
    if (lo >= hi) return lo;
    return lo + ((hi - lo) >> 1);
  }
  return h->max_us;
}

static void record_span_locked(int metric, u64 start_t, u64 end_t)
{
  if (!start_t || !end_t || end_t < start_t) return;
  hist_add(&cur.hist[metric], ticks_to_us(end_t - start_t));
}

static int probe_mirror_disabled(void)
{
#if IPLAYVIEW_DIAG_NO_MIRROR
  return 1;
#else
  wchar_t w[320];
  if (!g_data_dir) return 0;
  wsprintfW(w, L"%sdiag.nomirror", g_data_dir);
  return ihu_file_exists(w) ? 1 : 0;
#endif
}

void diag_init(void)
{
  if (diag_ready) return;
  sys_lock_init(&diag_lock);
  sys_lock_init(&clock_lock);
  sys_lock_init(&flush_lock);
  launch_tick = GetTickCount();
  if (g_data_dir) {
    wchar_t path[320];
    wsprintfW(path, L"%shandoff.next.txt", g_data_dir);
    u32 len = read_log(path, handoffs, sizeof handoffs, handoff_header, 0);
    u32 trailer = sizeof handoff_end - 1;
    if (len > trailer && !memcmp(handoffs + len - trailer, handoff_end, trailer)) {
      handoff_len = len - trailer;
      handoff_pending = handoff_dirty = 1;
    } else {
      wsprintfW(path, L"%shandoff.txt", g_data_dir);
      handoff_len = read_log(path, handoffs, HANDOFF_CAP, handoff_header, 0);
    }
  }
  diag_checkpoint(DIAG_LAUNCH);
  HANDLE core = sys_load_dll("coredll.dll");
  if (core) {
    qpc_counter = (qpc_fn)sys_sym(core, "QueryPerformanceCounter");
    qpc_freq_fn = (qpc_fn)sys_sym(core, "QueryPerformanceFrequency");
  }
  u64 freq = 0, t0 = 0;
  if (qpc_counter && qpc_freq_fn && qpc_freq_fn(&freq) && freq > 0 && qpc_counter(&t0)) {
    clock_freq = freq;
    clock_is_qpc = 1;
  } else {
    clock_freq = 1000u;
    clock_is_qpc = 0;
    tick_prev = GetTickCount();
    tick_hi = 0;
  }
  diag_ready = 1;
}

u64 diag_now(void)
{
  if (!diag_ready) return 0;
  if (clock_is_qpc) {
    u64 v = 0;
    if (!qpc_counter(&v)) return 0;
    return v ? v : 1u;
  }
  sys_lock_enter(&clock_lock);
  u32 t = GetTickCount();
  if (t < tick_prev) tick_hi += 0x100000000ull;
  tick_prev = t;
  u64 v = tick_hi | (u64)t;
  sys_lock_leave(&clock_lock);
  return v ? v : 1u;
}

int diag_mirror_disabled(void)
{
  return __atomic_load_n(&mirror_off_cached, __ATOMIC_ACQUIRE);
}

void diag_session_begin(void)
{
  if (!diag_ready) return;
  int off = probe_mirror_disabled();
  __atomic_store_n(&mirror_off_cached, off, __ATOMIC_RELEASE);
  u64 now = diag_now();
  sys_lock_enter(&diag_lock);
  memset(&cur, 0, sizeof cur);
  cur.active = 1;
  cur.start_t = now;
  cur.mirror_mode = off ? DIAG_MIRROR_OFF_DIAG : persistent_mirror_mode;
  sys_lock_leave(&diag_lock);
}

void diag_session_end(int reason)
{
  if (!diag_ready) return;
  u64 now = diag_now();
  sys_lock_enter(&diag_lock);
  if (cur.active) {
    cur.ended = 1;
    cur.end_reason = reason;
    cur.end_t = now;
  }
  sys_lock_leave(&diag_lock);
}

void diag_restore_issue(unsigned issue)
{
  sys_lock_enter(&diag_lock);
  if (!cur.active) {
    memset(&cur, 0, sizeof cur);
    cur.active = 1;
  }
  cur.restore_issues |= 1u << issue;
  cur.has_data = 1;
  sys_lock_leave(&diag_lock);
}

void diag_disconnected(void)
{
  sys_lock_enter(&diag_lock);
  cur.disconnected = 1;
  cur.has_data = 1;
  sys_lock_leave(&diag_lock);
}

void diag_reset_intervals(void)
{
  if (!diag_ready) return;
  sys_lock_enter(&diag_lock);
  cur.prev_arrive_t = 0;
  cur.prev_dec_out_t = 0;
  cur.prev_draw_t = 0;
  cur.post_t = 0;
  cur.update_t = 0;
  sys_lock_leave(&diag_lock);
}

void diag_mirror_reset_interval(void)
{
  if (!diag_ready) return;
  sys_lock_enter(&diag_lock);
  cur.prev_flip_t = 0;
  sys_lock_leave(&diag_lock);
}

void diag_set_size(int w, int h)
{
  if (!diag_ready) return;
  sys_lock_enter(&diag_lock);
  if (cur.active) {
    cur.width = w;
    cur.height = h;
  }
  sys_lock_leave(&diag_lock);
}

void diag_set_mirror_mode(int mode)
{
  if (!diag_ready) return;
  sys_lock_enter(&diag_lock);
  if (mode == DIAG_MIRROR_OFF_CLUSTER || mode == DIAG_MIRROR_OFF_HELD || mode == DIAG_MIRROR_OFF_FAILED) {
    persistent_mirror_mode = mode;
  }
  if (cur.active) {
    if (mode == DIAG_MIRROR_ON || cur.mirror_mode != DIAG_MIRROR_ON) cur.mirror_mode = mode;
  }
  sys_lock_leave(&diag_lock);
}

void diag_on_bgra_probe(unsigned index, const diag_bgra_probe *probe)
{
  if (!diag_ready || index >= 2) return;
  sys_lock_enter(&diag_lock);
  if (cur.active) {
    diag_buffer *buf = &cur.buffers[index];
    buf->count = sat_add(buf->count, 1u);
    buf->last = *probe;
  }
  sys_lock_leave(&diag_lock);
}

void diag_on_frame_arrive(u64 arrive_t, u32 ring_superseded)
{
  if (!diag_ready) return;
  sys_lock_enter(&diag_lock);
  if (cur.active) {
    cur.has_data = 1;
    cur.arrived = sat_add(cur.arrived, sat_add(1u, ring_superseded));
    if (ring_superseded) {
      cur.sup_ring = sat_add(cur.sup_ring, ring_superseded);
      cur.prev_arrive_t = arrive_t;
    } else {
      if (cur.prev_arrive_t) record_span_locked(M_ARRIVE_INT, cur.prev_arrive_t, arrive_t);
      cur.prev_arrive_t = arrive_t;
    }
  }
  sys_lock_leave(&diag_lock);
}

void diag_on_decode_feed(u64 arrive_t, u64 feed_t)
{
  if (!diag_ready) return;
  sys_lock_enter(&diag_lock);
  if (cur.active) {
    cur.has_data = 1;
    record_span_locked(M_ARRIVE_TO_FEED, arrive_t, feed_t);
  }
  sys_lock_leave(&diag_lock);
}

void diag_on_decode_out(u64 arrive_t, u64 feed_t, u64 dec_out_t)
{
  if (!diag_ready) return;
  sys_lock_enter(&diag_lock);
  if (cur.active) {
    cur.has_data = 1;
    cur.decoded = sat_add(cur.decoded, 1u);
    record_span_locked(M_ARRIVE_TO_DECODE, arrive_t, dec_out_t);
    record_span_locked(M_FEED_TO_DECODE, feed_t, dec_out_t);
    if (cur.prev_dec_out_t) record_span_locked(M_DECODE_INT, cur.prev_dec_out_t, dec_out_t);
    cur.prev_dec_out_t = dec_out_t;
  }
  sys_lock_leave(&diag_lock);
}

void diag_gl_post(void)
{
  if (!diag_ready || gl_view_needs_release()) return;
  u64 now = diag_now();
  sys_lock_enter(&diag_lock);
  if (cur.active) cur.post_t = now;
  sys_lock_leave(&diag_lock);
}

void diag_gl_callback(void)
{
  if (!diag_ready) return;
  u64 now = diag_now();
  sys_lock_enter(&diag_lock);
  if (cur.active) {
    record_span_locked(M_CALLBACK_WAIT, cur.post_t, now);
    cur.post_t = 0;
  }
  sys_lock_leave(&diag_lock);
}

void begin_render_wait(int *pending)
{
  if (diag_ready) sys_lock_enter(&diag_lock);
  __atomic_store_n(pending, 1, __ATOMIC_RELEASE);
  if (diag_ready) {
    if (cur.active) cur.update_t = diag_now();
    sys_lock_leave(&diag_lock);
  }
}

int finish_render_wait(int *pending, int rendered)
{
  if (diag_ready) sys_lock_enter(&diag_lock);
  int was_pending = __atomic_exchange_n(pending, 0, __ATOMIC_ACQ_REL);
  if (diag_ready) {
    if (cur.active && rendered && cur.update_t) record_span_locked(M_RENDER_WAIT, cur.update_t, diag_now());
    cur.update_t = 0;
    sys_lock_leave(&diag_lock);
  }
  return was_pending;
}

void diag_superseded_gl(void)
{
  if (!diag_ready) return;
  sys_lock_enter(&diag_lock);
  if (cur.active) {
    cur.has_data = 1;
    cur.sup_gl = sat_add(cur.sup_gl, 1u);
    if (cur.update_t) cur.sup_render = sat_add(cur.sup_render, 1u);
    else if (cur.post_t) cur.sup_callback = sat_add(cur.sup_callback, 1u);
    if (!cur.drawn) cur.sup_before_first = sat_add(cur.sup_before_first, 1u);
  }
  sys_lock_leave(&diag_lock);
}

void diag_on_gl_draw(u64 arrive_t, u64 dec_out_t, u64 enter_t, u64 submit_t, u64 exit_t, int is_fresh)
{
  if (!diag_ready) return;
  sys_lock_enter(&diag_lock);
  if (cur.active) {
    cur.has_data = 1;
    record_span_locked(M_DRAW_CALL, enter_t, exit_t);
    if (is_fresh) {
      record_span_locked(cur.drawn ? M_STEADY_DRAW_CALL : M_FIRST_DRAW_CALL, enter_t, exit_t);
      record_span_locked(M_DECODE_TO_ENTER, dec_out_t, enter_t);
      cur.drawn = sat_add(cur.drawn, 1u);
      record_span_locked(M_DECODE_TO_DRAW, dec_out_t, submit_t);
      record_span_locked(M_ARRIVE_TO_DRAW, arrive_t, submit_t);
      if (cur.prev_draw_t) record_span_locked(M_DRAW_INT, cur.prev_draw_t, submit_t);
      cur.prev_draw_t = submit_t;
    } else {
      cur.redraws = sat_add(cur.redraws, 1u);
    }
  }
  sys_lock_leave(&diag_lock);
}

void diag_on_mirror_flip(u64 arrive_t, u64 dec_out_t, u64 conv_start_t, u64 conv_end_t, u64 flip_done_t, int direct)
{
  if (!diag_ready) return;
  sys_lock_enter(&diag_lock);
  if (cur.active) {
    cur.has_data = 1;
    cur.mirror_mode = DIAG_MIRROR_ON;
    cur.mirror_flips = sat_add(cur.mirror_flips, 1u);
    if (direct) cur.direct_flips = sat_add(cur.direct_flips, 1u);
    record_span_locked(M_MIRROR_CONVERT, conv_start_t, conv_end_t);
    record_span_locked(M_MIRROR_FLIP_WORK, conv_start_t, flip_done_t);
    record_span_locked(M_MIRROR_DECODE_TO_FLIP, dec_out_t, flip_done_t);
    record_span_locked(M_MIRROR_ARRIVE_TO_FLIP, arrive_t, flip_done_t);
    if (cur.prev_flip_t) record_span_locked(M_MIRROR_FLIP_INT, cur.prev_flip_t, flip_done_t);
    cur.prev_flip_t = flip_done_t;
  }
  sys_lock_leave(&diag_lock);
}

#define DIAG_INC_FN(name, field) \
  void name(void) \
  { \
    if (!diag_ready) return; \
    sys_lock_enter(&diag_lock); \
    if (cur.active) { \
      cur.has_data = 1; \
      cur.field = sat_add(cur.field, 1u); \
    } \
    sys_lock_leave(&diag_lock); \
  }

#define DIAG_ADD_FN(name, field) \
  void name(u32 count) \
  { \
    if (!diag_ready || !count) return; \
    sys_lock_enter(&diag_lock); \
    if (cur.active) { \
      cur.has_data = 1; \
      cur.field = sat_add(cur.field, count); \
    } \
    sys_lock_leave(&diag_lock); \
  }

DIAG_ADD_FN(diag_superseded_dec_queue, sup_dec_queue)
DIAG_INC_FN(diag_superseded_dec_batch, sup_dec_batch)
DIAG_ADD_FN(diag_superseded_mirror, mirror_superseded)

DIAG_INC_FN(diag_skip_wait_sps, skip_wait_sps)
DIAG_INC_FN(diag_skip_covered, skip_covered)
DIAG_INC_FN(diag_skip_gl_size, skip_gl_size)
DIAG_INC_FN(diag_skip_gl_probe, skip_gl_probe)
DIAG_INC_FN(diag_mirror_cancelled, mirror_cancelled)

DIAG_INC_FN(diag_fail_ring_invalid, fail_ring_invalid)
DIAG_INC_FN(diag_fail_ring_lost, fail_ring_lost)
DIAG_INC_FN(diag_fail_dec_queue_full, fail_dec_queue_full)
DIAG_INC_FN(diag_fail_dec_alloc, fail_dec_alloc)
DIAG_INC_FN(diag_fail_dec_feed, fail_dec_feed)
DIAG_INC_FN(diag_fail_dec_omx_err, fail_dec_omx_err)
DIAG_INC_FN(diag_fail_dec_incomplete, fail_dec_incomplete)
DIAG_INC_FN(diag_fail_dec_refill, fail_dec_refill)
DIAG_INC_FN(diag_fail_dec_open, fail_dec_open)
DIAG_INC_FN(diag_fail_gl_draw, fail_gl_draw)
DIAG_INC_FN(diag_fail_mirror, mirror_fail)
DIAG_INC_FN(diag_fail_mirror_open, mirror_open_fail)

static void buf_ch(text_buf *b, char c)
{
  if (b->len < b->cap) b->buf[b->len++] = c;
}

static void buf_str(text_buf *b, const char *s)
{
  while (*s && b->len < b->cap) b->buf[b->len++] = *s++;
}

static void buf_u32(text_buf *b, u32 v)
{
  char tmp[12];
  int n = 0;
  do {
    tmp[n++] = (char)('0' + (int)(v % 10u));
    v /= 10u;
  } while (v && n < 12);
  while (n > 0) buf_ch(b, tmp[--n]);
}

static void buf_u64(text_buf *b, u64 v)
{
  char tmp[24];
  int n = 0;
  do {
    u64 q = u64_div(v, 10u);
    tmp[n++] = (char)('0' + (int)(v - q * 10u));
    v = q;
  } while (v && n < 24);
  while (n > 0) buf_ch(b, tmp[--n]);
}

void diag_handoff(unsigned event, unsigned from, unsigned to, unsigned reason)
{
  if (!diag_ready || !g_data_dir) return;
  sys_lock_enter(&flush_lock);
  char line[192];
  text_buf b = { line, 0, sizeof line };
  buf_str(&b, "handoff v" APP_VERSION " launch=");
  buf_u32(&b, launch_tick);
  buf_str(&b, " tick_ms=");
  buf_u32(&b, GetTickCount());
  buf_str(&b, " event=");
  buf_u32(&b, event);
  buf_str(&b, " from=");
  buf_u32(&b, from);
  buf_str(&b, " to=");
  buf_u32(&b, to);
  buf_str(&b, " reason=");
  buf_u32(&b, reason);
  buf_ch(&b, '\n');
  if (handoff_len + b.len > HANDOFF_CAP) {
    u32 drop = handoff_len + b.len - HANDOFF_CAP;
    while (drop < handoff_len && handoffs[drop - 1] != '\n') drop++;
    handoff_len -= drop;
    memmove(handoffs, handoffs + drop, handoff_len);
  }
  memcpy(handoffs + handoff_len, line, b.len);
  handoff_len += b.len;
  handoff_dirty = 1;
  sys_lock_leave(&flush_lock);
}

static void save_handoffs(void)
{
  if (!handoff_dirty) return;
  wchar_t path[320], next[320];
  wsprintfW(next, L"%shandoff.next.txt", g_data_dir);
  if (!handoff_pending) {
    u32 trailer = sizeof handoff_end - 1;
    memcpy(handoffs + handoff_len, handoff_end, trailer);
    if (!sys_write_file(next, handoffs, handoff_len + trailer)) return;
    handoff_pending = 1;
  }
  wsprintfW(path, L"%shandoff.txt", g_data_dir);
  if (!sys_write_file(path, handoffs, handoff_len)) return;
  handoff_pending = handoff_dirty = 0;
  DeleteFileW(next);
}

void diag_checkpoint(unsigned stage)
{
  static const char *const labels[] = {
    "launch", "qt", "shell", "cluster", "qml", "show", "worker", "event_loop",
    "first_swap", "fullscreen_request", "fullscreen", "shutdown", "exit",
    "usb_wait", "usb_connecting", "usb_early_live", "usb_native",
    "usb_request", "usb_grant", "usb_expired", "usb_cancel",
    "discovery", "early_phone"
  };
  wchar_t path[320];
  if (!g_data_dir) return;
  sys_lock_enter(&flush_lock);
  if (milestones & (1u << stage)) {
    sys_lock_leave(&flush_lock);
    return;
  }
  milestones |= 1u << stage;
  wsprintfW(path, L"%sstartup.txt", g_data_dir);
  text_buf b = { startup, startup_len, sizeof startup };
  if (!startup_writable) {
    int readable = 0;
    wchar_t backup[320];
    wsprintfW(backup, L"%sstartup.prev.txt", g_data_dir);
    previous_len = read_log(path, previous, sizeof previous, startup_header, &readable);
    startup_writable = readable && (!previous_len || sys_write_file(backup, previous, previous_len));
    if (!previous_len) previous_len = read_log(backup, previous, sizeof previous, startup_header, 0);
  }
  if (!startup_len) {
    buf_str(&b, startup_header);
    buf_str(&b, APP_VERSION " ===\n");
  }
  buf_str(&b, "tick_ms=");
  buf_u32(&b, GetTickCount());
  buf_str(&b, " stage=");
  buf_str(&b, labels[stage]);
  buf_ch(&b, '\n');
  if (startup_writable) {
    HANDLE h = CreateFileW(path, GENERIC_WRITE, 0, 0, startup_written ? OPEN_EXISTING : CREATE_ALWAYS,
                           FILE_ATTRIBUTE_NORMAL | 0x80000000u, 0);
    if (h != INVALID_HANDLE_VALUE) {
      if (!startup_written || SetFilePointer(h, 0, 0, FILE_END) == startup_written) {
        while (startup_written < b.len) {
          DWORD left = b.len - startup_written, written = 0;
          int ok = WriteFile(h, startup + startup_written, left, &written, 0);
          if (!written || written > left) break;
          startup_written += written;
          if (!ok) break;
        }
        FlushFileBuffers(h);
      }
      CloseHandle(h);
    }
  }
  startup_len = b.len;
  save_handoffs();
  sys_lock_leave(&flush_lock);
}

static const char *reason_name(int reason)
{
  switch (reason) {
    case CARPLAY_LIVE_IDLE: return "idle";
    case CARPLAY_LIVE_NO_RING: return "no_ring";
    case CARPLAY_LIVE_NO_ANSWER: return "no_answer";
    case CARPLAY_LIVE_NO_PICTURE: return "no_picture";
    case CARPLAY_LIVE_NO_DECODER: return "no_decoder";
    case CARPLAY_LIVE_INTERRUPTED: return "interrupted";
    case CARPLAY_LIVE_RESTORE_FAILED: return "restore_failed";
    case CARPLAY_LIVE_NO_TOUCH: return "no_touch";
    default: return "shutdown";
  }
}

static const char *mirror_name(int mode)
{
  switch (mode) {
    case DIAG_MIRROR_ON: return "on";
    case DIAG_MIRROR_OFF_DIAG: return "off (diag)";
    case DIAG_MIRROR_OFF_CLUSTER: return "off (cluster)";
    case DIAG_MIRROR_OFF_HELD: return "off (held)";
    case DIAG_MIRROR_OFF_FAILED: return "off (failed)";
    default: return "off (idle)";
  }
}

static void buf_stat_line(text_buf *b, const char *label, const diag_stat *st)
{
  buf_str(b, "  ");
  buf_str(b, label);
  buf_str(b, ": n=");
  buf_u32(b, st->count);
  if (!st->count) {
    buf_str(b, " p50=- p95=- min=- max=-\n");
    return;
  }
  buf_str(b, " p50=");
  buf_u32(b, st->p50_us);
  buf_str(b, " p95=");
  buf_u32(b, st->p95_us);
  buf_str(b, " min=");
  buf_u32(b, st->min_us);
  buf_str(b, " max=");
  buf_u32(b, st->max_us);
  buf_ch(b, '\n');
}

static void buf_probe(text_buf *b, unsigned index, const diag_buffer *buf)
{
  if (!buf->count) return;
  const diag_bgra_probe *p = &buf->last;
  buf_str(b, "\ncluster_buffer_");
  buf_u32(b, index);
  buf_str(b, ": probes=");
  buf_u32(b, buf->count);
  buf_str(b, " enabled=");
  buf_u32(b, p->enabled);
  buf_str(b, " writable=");
  buf_u32(b, p->writable);
  buf_str(b, " direct=");
  buf_u32(b, p->direct);
  buf_str(b, " alignment_ok=");
  buf_u32(b, p->alignment_ok);
  buf_str(b, " query_ok=");
  buf_u32(b, p->query_ok);
  buf_str(b, " mapping_ok=");
  buf_u32(b, p->mapping_ok);
  buf_str(b, " protection_ok=");
  buf_u32(b, p->protection_ok);
  buf_str(b, " mod16=");
  buf_u32(b, p->mod16);
  buf_str(b, " query_bytes=");
  buf_u32(b, p->query_bytes);
  buf_str(b, " available=");
  buf_u32(b, p->available);
  buf_str(b, " state=");
  buf_u32(b, p->state);
  buf_str(b, " type=");
  buf_u32(b, p->type);
  buf_str(b, " protect=");
  buf_u32(b, p->protect);
}

static u32 format_summary(const diag_summary *s, char *out, u32 cap)
{
  text_buf b = { out, 0, cap };
  u32 sup_total = sat_add(sat_add(s->sup_ring, s->sup_dec_queue), sat_add(s->sup_dec_batch, s->sup_gl));
  u32 fail_total = sat_add(sat_add(s->fail_ring_invalid, s->fail_ring_lost),
                   sat_add(sat_add(s->fail_dec_queue_full, s->fail_dec_alloc),
                   sat_add(sat_add(s->fail_dec_feed, s->fail_dec_omx_err),
                   sat_add(sat_add(s->fail_dec_incomplete, s->fail_dec_refill),
                           sat_add(s->fail_dec_open, s->fail_gl_draw)))));

  buf_str(&b, "=== iPlayView diag v" APP_VERSION " run=");
  buf_u32(&b, s->run_id);
  buf_str(&b, " ===\nsession: reason=");
  buf_str(&b, s->disconnected && !s->end_reason ? "disconnected" : reason_name(s->end_reason));
  buf_str(&b, " duration_ms=");
  buf_u64(&b, s->duration_ms);
  buf_str(&b, " size=");
  buf_u32(&b, (u32)s->width);
  buf_ch(&b, 'x');
  buf_u32(&b, (u32)s->height);
  buf_str(&b, " mirror=");
  buf_str(&b, mirror_name(s->mirror_mode));
  buf_str(&b, " clock=");
  buf_str(&b, clock_is_qpc ? "qpc" : "tick");
  buf_str(&b, " freq_hz=");
  buf_u64(&b, clock_freq);
  if (s->restore_issues) {
    static const char *const issues[] = {
      "input_read", "input_changed", "input_rect", "thread_read", "thread_changed", "thread_rect",
      "disconnect_uncertain", "display_identity", "display_read", "display_owner", "display_stream",
      "display_handoff", "grant_timeout", "grant_changed", "grant_unanswered", "connect_mark",
      "size", "dipo_lost", "reclaim", "claim", "decoder_failed", "decoder_timeout", "cluster_timeout"
    };
    buf_str(&b, "\nrestore_failures:");
    for (unsigned i = 0; i < sizeof issues / sizeof issues[0]; i++) {
      if (!(s->restore_issues & (1u << i))) continue;
      buf_ch(&b, ' ');
      buf_str(&b, issues[i]);
      buf_str(&b, "=1");
    }
  }
  buf_str(&b, "\ncenter_frames: arrived=");
  buf_u32(&b, s->arrived);
  buf_str(&b, " decoded=");
  buf_u32(&b, s->decoded);
  buf_str(&b, " drawn=");
  buf_u32(&b, s->drawn);
  buf_str(&b, " redraws=");
  buf_u32(&b, s->redraws);
  buf_str(&b, "\ncenter_superseded: total=");
  buf_u32(&b, sup_total);
  buf_str(&b, " ring=");
  buf_u32(&b, s->sup_ring);
  buf_str(&b, " dec_queue=");
  buf_u32(&b, s->sup_dec_queue);
  buf_str(&b, " dec_batch=");
  buf_u32(&b, s->sup_dec_batch);
  buf_str(&b, " gl=");
  buf_u32(&b, s->sup_gl);
  buf_str(&b, "\ngl_superseded: callback_pending=");
  buf_u32(&b, s->sup_callback);
  buf_str(&b, " render_pending=");
  buf_u32(&b, s->sup_render);
  buf_str(&b, " other=");
  buf_u32(&b, s->sup_gl - sat_add(s->sup_callback, s->sup_render));
  buf_str(&b, " before_first_draw=");
  buf_u32(&b, s->sup_before_first);
  buf_str(&b, "\ncenter_skipped: wait_sps=");
  buf_u32(&b, s->skip_wait_sps);
  buf_str(&b, " covered=");
  buf_u32(&b, s->skip_covered);
  buf_str(&b, " gl_size=");
  buf_u32(&b, s->skip_gl_size);
  buf_str(&b, " gl_probe=");
  buf_u32(&b, s->skip_gl_probe);
  buf_str(&b, "\ncenter_failures: total=");
  buf_u32(&b, fail_total);
  buf_str(&b, " ring_invalid=");
  buf_u32(&b, s->fail_ring_invalid);
  buf_str(&b, " ring_lost=");
  buf_u32(&b, s->fail_ring_lost);
  buf_str(&b, " dec_queue_full=");
  buf_u32(&b, s->fail_dec_queue_full);
  buf_str(&b, " dec_alloc=");
  buf_u32(&b, s->fail_dec_alloc);
  buf_str(&b, " dec_feed=");
  buf_u32(&b, s->fail_dec_feed);
  buf_str(&b, " dec_omx_err=");
  buf_u32(&b, s->fail_dec_omx_err);
  buf_str(&b, " dec_incomplete=");
  buf_u32(&b, s->fail_dec_incomplete);
  buf_str(&b, " dec_refill=");
  buf_u32(&b, s->fail_dec_refill);
  buf_str(&b, " dec_open=");
  buf_u32(&b, s->fail_dec_open);
  buf_str(&b, " gl_draw=");
  buf_u32(&b, s->fail_gl_draw);
  buf_str(&b, "\ncenter_timings_us:\n");
  for (int i = 0; i < M_MIRROR_CONVERT; i++) {
    buf_stat_line(&b, metric_labels[i], &s->stats[i]);
  }
  buf_str(&b, "cluster_frames: flips=");
  buf_u32(&b, s->mirror_flips);
  buf_str(&b, " superseded=");
  buf_u32(&b, s->mirror_superseded);
  buf_str(&b, " cancelled=");
  buf_u32(&b, s->mirror_cancelled);
  buf_str(&b, " failures=");
  buf_u32(&b, s->mirror_fail);
  buf_str(&b, " open_failures=");
  buf_u32(&b, s->mirror_open_fail);
  buf_str(&b, "\ncluster_bgra: direct=");
  buf_u32(&b, s->direct_flips);
  buf_str(&b, " staged=");
  buf_u32(&b, s->mirror_flips - s->direct_flips);
  for (unsigned i = 0; i < 2; i++) buf_probe(&b, i, &s->buffers[i]);
  buf_str(&b, "\ncluster_timings_us:\n");
  for (int i = M_MIRROR_CONVERT; i < M_COUNT; i++) {
    buf_stat_line(&b, metric_labels[i], &s->stats[i]);
  }
  return b.len;
}

static u32 find_next_entry(const char *buf, u32 len)
{
  static const char hdr[] = "\n=== iPlayView diag ";
  const u32 hlen = sizeof hdr - 1u;
  if (len <= hlen) return 0;
  for (u32 i = 1; i + hlen <= len; i++) {
    if (buf[i] == '\n' && memcmp(buf + i, hdr, hlen) == 0) return i + 1u;
  }
  return 0;
}

static u32 read_log(const wchar_t *path, char *buf, u32 cap, const char *header, int *readable)
{
  u32 kept = 0;
  HANDLE h = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ, 0, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, 0);
  if (h != INVALID_HANDLE_VALUE) {
    DWORD sz = GetFileSize(h, 0), got = 0;
    if (!sz && readable) *readable = 1;
    if (sz > 0 && sz <= cap && ReadFile(h, buf, sz, &got, 0) && got == sz) {
      kept = got;
      if (readable) *readable = 1;
    }
    CloseHandle(h);
  } else if (readable) {
    *readable = GetLastError() == 2;
  }
  if (header == startup_header || header == handoff_header) while (kept && buf[kept - 1] != '\n') kept--;
  u32 len = strlen(header);
  return kept >= len && !memcmp(buf, header, len) && buf[kept - 1] == '\n' ? kept : 0;
}

u32 report_snapshot(const char **data)
{
  if (!diag_ready || !g_data_dir) return 0;
  static char snapshot[DIAG_FILE_CAP + HANDOFF_CAP + 2 * STARTUP_CAP + 128];
  wchar_t path[320];
  wsprintfW(path, L"%sdiag.txt", g_data_dir);
  sys_lock_enter(&flush_lock);
  text_buf b = { snapshot, read_log(path, snapshot, DIAG_FILE_CAP, "=== iPlayView diag ", 0), sizeof snapshot };
  save_handoffs();
  memcpy(snapshot + b.len, handoffs, handoff_len);
  b.len += handoff_len;
  if (previous_len) {
    buf_str(&b, "previous startup\n");
    memcpy(snapshot + b.len, previous, previous_len);
    b.len += previous_len;
  }
  buf_str(&b, "current startup\n");
  memcpy(snapshot + b.len, startup, startup_len);
  b.len += startup_len;
  buf_str(&b, "report_complete=1\n");
  sys_lock_leave(&flush_lock);
  *data = snapshot;
  return b.len;
}

static void write_bounded_log(const char *entry, u32 entry_len)
{
  wchar_t path[320];
  if (!g_data_dir || !entry_len || entry_len > DIAG_FILE_CAP) return;
  wsprintfW(path, L"%sdiag.txt", g_data_dir);
  u32 kept = read_log(path, diag_file_buf, sizeof diag_file_buf, "=== iPlayView diag ", 0);
  while (kept > 0 && kept + entry_len > DIAG_FILE_CAP) {
    u32 next = find_next_entry(diag_file_buf, kept);
    if (!next || next >= kept) {
      kept = 0;
      break;
    }
    memmove(diag_file_buf, diag_file_buf + next, kept - next);
    kept -= next;
  }
  memcpy(diag_file_buf + kept, entry, entry_len);
  sys_write_file(path, diag_file_buf, kept + entry_len);
}

void diag_flush(void)
{
  diag_summary s;
  if (!diag_ready) return;
  sys_lock_enter(&flush_lock);
  save_handoffs();
  sys_lock_leave(&flush_lock);
  u64 now = diag_now();
  sys_lock_enter(&diag_lock);
  if (!cur.active || (!cur.has_data && (!cur.ended || cur.end_reason == CARPLAY_LIVE_IDLE))) {
    cur.active = 0;
    sys_lock_leave(&diag_lock);
    return;
  }
  memset(&s, 0, sizeof s);
  s.run_id = ++run_counter;
  s.end_reason = cur.restore_issues ? CARPLAY_LIVE_RESTORE_FAILED : cur.ended ? cur.end_reason : 99;
  s.restore_issues = cur.restore_issues;
  s.disconnected = cur.disconnected;
  s.width = cur.width;
  s.height = cur.height;
  s.mirror_mode = cur.mirror_mode;
  u64 stop_t = cur.ended ? cur.end_t : now;
  s.duration_ms = cur.start_t && stop_t >= cur.start_t ? ticks_to_ms(stop_t - cur.start_t) : 0;
  s.arrived = cur.arrived;
  s.decoded = cur.decoded;
  s.drawn = cur.drawn;
  s.redraws = cur.redraws;
  s.sup_ring = cur.sup_ring;
  s.sup_dec_queue = cur.sup_dec_queue;
  s.sup_dec_batch = cur.sup_dec_batch;
  s.sup_gl = cur.sup_gl;
  s.sup_callback = cur.sup_callback;
  s.sup_render = cur.sup_render;
  s.sup_before_first = cur.sup_before_first;
  s.skip_wait_sps = cur.skip_wait_sps;
  s.skip_covered = cur.skip_covered;
  s.skip_gl_size = cur.skip_gl_size;
  s.skip_gl_probe = cur.skip_gl_probe;
  s.fail_ring_invalid = cur.fail_ring_invalid;
  s.fail_ring_lost = cur.fail_ring_lost;
  s.fail_dec_queue_full = cur.fail_dec_queue_full;
  s.fail_dec_alloc = cur.fail_dec_alloc;
  s.fail_dec_feed = cur.fail_dec_feed;
  s.fail_dec_omx_err = cur.fail_dec_omx_err;
  s.fail_dec_incomplete = cur.fail_dec_incomplete;
  s.fail_dec_refill = cur.fail_dec_refill;
  s.fail_dec_open = cur.fail_dec_open;
  s.fail_gl_draw = cur.fail_gl_draw;
  s.mirror_flips = cur.mirror_flips;
  s.direct_flips = cur.direct_flips;
  s.mirror_superseded = cur.mirror_superseded;
  s.mirror_cancelled = cur.mirror_cancelled;
  s.mirror_fail = cur.mirror_fail;
  s.mirror_open_fail = cur.mirror_open_fail;
  memcpy(s.buffers, cur.buffers, sizeof s.buffers);
  for (int i = 0; i < M_COUNT; i++) {
    s.stats[i].count = cur.hist[i].count;
    s.stats[i].p50_us = hist_quantile(&cur.hist[i], 50);
    s.stats[i].p95_us = hist_quantile(&cur.hist[i], 95);
    s.stats[i].min_us = cur.hist[i].min_us;
    s.stats[i].max_us = cur.hist[i].max_us;
  }
  memset(&cur, 0, sizeof cur);
  sys_lock_leave(&diag_lock);

  sys_lock_enter(&flush_lock);
  u32 entry_len = format_summary(&s, diag_entry, sizeof diag_entry);
  write_bounded_log(diag_entry, entry_len);
  sys_lock_leave(&flush_lock);
}

#endif
