#include "app.h"
#include "h264.h"

enum {
  OMX_LOADED = 1,
  OMX_IDLE = 2,
  OMX_RUN = 3,
  OMX_CMD_STATE = 0,
  OMX_IDX_VIDEO_INIT = 0x01000004,
  OMX_IDX_PORT_DEF = 0x02000001,
  OMX_IDX_VIDEO_FMT = 0x06000001,
  OMX_IDX_REORDER = 0x7F004000,
  OMX_IDX_STORE_UNIT = 0x7F005000,
  OMX_FLAG_EOF = 0x10,
  OMX_COLOR_NV12 = 0x15,
  OMX_ERR_RETRY = (int)0x80001011
};

typedef struct {
  u32 size, version;
  u8 *data;
  u32 room, filled, offset;
  void *app, *platform, *in_priv, *out_priv, *mark, *mark_data;
  u32 ticks, pad, ts_lo, ts_hi, flags, out_port, in_port;
} omx_buf;

typedef char check_omx_buf[
  __builtin_offsetof(omx_buf, ticks) == 0x30 &&
  __builtin_offsetof(omx_buf, ts_lo) == 0x38 &&
  __builtin_offsetof(omx_buf, flags) == 0x40 ? 1 : -1
];

typedef struct omx_comp {
  u32 size, version;
  void *priv, *app, *get_ver;
  int (*send_cmd)(struct omx_comp *, u32, u32, void *);
  int (*get_param)(struct omx_comp *, u32, void *);
  int (*set_param)(struct omx_comp *, u32, void *);
  void *get_cfg, *set_cfg, *get_ext;
  int (*get_state)(struct omx_comp *, u32 *);
  void *tunnel, *use_buf;
  int (*alloc_buf)(struct omx_comp *, omx_buf **, u32, void *, u32);
  int (*free_buf)(struct omx_comp *, u32, omx_buf *);
  int (*empty_buf)(struct omx_comp *, omx_buf *);
  int (*fill_buf)(struct omx_comp *, omx_buf *);
} omx_comp;

typedef char check_omx_comp[
  __builtin_offsetof(omx_comp, send_cmd) == 0x14 &&
  __builtin_offsetof(omx_comp, alloc_buf) == 0x38 &&
  __builtin_offsetof(omx_comp, empty_buf) == 0x40 ? 1 : -1
];

enum {
  QUEUE_SLOTS = 24,
  PORT_WORDS = 24,
  MAX_BUFS = DECODER_MAX_DIRECT,
  OUT_QUEUE = 64,
  REFILL_RETRIES = 3,
  DIRECT_EXTRA = 4
};

typedef struct { int w, h, x, y, cw, ch; } stream_spec;

static stream_spec want_spec, active_spec;
static volatile int gen_asked, gen_done, running, shutdown_failed, threads_ready;
static sys_lock dec_lock, mirror_lock;
static int submitting, generation_pending;
static HANDLE ev_work, ev_room, ev_state, ev_filled, mirror_waiter;

volatile unsigned decoder_frames;
volatile int decoder_failed;
void (*volatile decoder_on_frame)(void);

typedef struct {
  u8 *buf;
  u32 len, cap, ts;
  int is_idr, has_config;
#if IPLAYVIEW_DIAG
  u64 arrive_t;
#endif
} dec_item;
static dec_item queue[QUEUE_SLOTS];
static volatile u32 q_in, q_out;

#if IPLAYVIEW_DIAG
enum {
  SLOT_GL_NEW = 0,
  SLOT_GL_TAKEN = 1,
  SLOT_GL_DRAWN = 2,
  DIAG_IN_FLIGHT = 64
};
typedef struct {
  u64 omx_us;
  u64 arrive_t;
  u64 feed_t;
  int gen;
  int valid;
} diag_flight;
static diag_flight flight_tab[DIAG_IN_FLIGHT];
static u32 flight_seq;
static u64 out_ready_t[OUT_QUEUE];
static u64 frame_arrive_t[MAX_BUFS];
static u64 frame_dec_out_t[MAX_BUFS];
static u8 slot_gl_state[MAX_BUFS];
#endif

static u32 frame_ts[MAX_BUFS];
static mirror_generation frame_gen[MAX_BUFS];
static int frame_w, frame_h;
static int slot_newest = -1, slot_gl = -1, slot_mirror = -1;
static u32 direct_gpu_busy;
static enum { FLIP_IDLE, FLIP_RESERVED, FLIP_OBSOLETE } mirror_flip;
static u8 *mirror_pixels;
static size_t mirror_bytes;
static int capture_on, copying, rendering, recovering;
static u32 rejected_outputs;
static u32 cover_ts, cover_gen;

static int direct_stride, direct_rows, direct_count;
static u32 direct_gen;
static int direct_back[OUT_QUEUE];
static u32 direct_back_in, direct_back_out;

static struct {
  HANDLE dll;
  int (*init)(void);
  int (*deinit)(void);
  int (*get)(omx_comp **, const char *, void *, void *);
  int (*release)(omx_comp *);
  int (*set_log)(u32);
} omx_lib;

static int core_up, omx_unsorted;
static u32 state_pending;
static int unsorted_input, raw_output;
static volatile int decoder_sorted;
static omx_comp *comp;
static volatile u32 cur_state;
static volatile int omx_errors;
static u32 port_def[2][PORT_WORDS];
static u32 base_port;
static u32 output_stride, output_rows, output_payload;
static u64 output_span;
static omx_buf *in_all[MAX_BUFS], *out_all[MAX_BUFS];
static omx_buf *in_free[MAX_BUFS], *out_ready[OUT_QUEUE];
static volatile u32 in_put, in_got, out_put, out_got;

static int on_event(omx_comp *h, void *app, u32 ev, u32 a, u32 b, void *p)
{
  (void)h; (void)app; (void)p;
  if (ev == 0 && a == OMX_CMD_STATE) {
    cur_state = b;
    SetEvent(ev_state);
  } else if (ev == 1 && a != 0x80001005u) {
    omx_errors++;
    diag_fail_dec_omx_err();
  }
  return 0;
}

static int on_empty_done(omx_comp *h, void *app, omx_buf *b)
{
  (void)h; (void)app;
  sys_lock_enter(&dec_lock);
  in_free[in_put++ % MAX_BUFS] = b;
  sys_lock_leave(&dec_lock);
  SetEvent(ev_room);
  return 0;
}

static void configure_output_layout(void)
{
  const u32 *p = port_def[1];
  output_stride = p[14] ? p[14] : (u32)((active_spec.w + 31) & ~31);
  output_rows = p[15] ? p[15] : p[13];
  u32 w = (u32)active_spec.cw, h = (u32)active_spec.ch;
  u32 right = (u32)active_spec.x + w, bottom = (u32)active_spec.y + h;
  output_payload = w * h * 3u / 2u;
  output_span = 0;
  if (output_stride >= right && output_rows >= bottom)
    output_span = ((u64)output_rows + bottom / 2u - 1u) * output_stride + right;
}

static int complete_picture(const omx_buf *b)
{
  return b && b->data && !b->offset && output_span && b->filled >= output_payload &&
         b->filled >= output_span && b->filled <= b->room;
}

static int on_fill_done(omx_comp *h, void *app, omx_buf *b)
{
  (void)h; (void)app;
#if IPLAYVIEW_DIAG
  u64 done_t = diag_now();
#endif
  sys_lock_enter(&dec_lock);
  if (capture_on && !raw_output && complete_picture(b)) raw_output = 1;
  u32 idx = out_put++ % OUT_QUEUE;
  out_ready[idx] = b;
#if IPLAYVIEW_DIAG
  out_ready_t[idx] = done_t;
#endif
  sys_lock_leave(&dec_lock);
  SetEvent(ev_filled);
  return 0;
}

static void *const omx_callbacks[3] = {
  (void *)on_event,
  (void *)on_empty_done,
  (void *)on_fill_done
};

static int set_omx_state(u32 target)
{
  ResetEvent(ev_state);
  int err = comp->send_cmd(comp, OMX_CMD_STATE, target, 0);
  if (!err) state_pending = target;
  return err;
}

static int wait_omx_state(u32 target)
{
  for (u32 t = GetTickCount(); GetTickCount() - t < 2000; ) {
    if (cur_state == target) {
      state_pending = 0;
      return 1;
    }
    WaitForSingleObject(ev_state, 50);
  }
  return 0;
}

static int close_core(void)
{
  if (core_up && omx_lib.deinit && omx_lib.deinit()) return 0;
  core_up = 0;
  return 1;
}

static void direct_maybe_return(int slot)
{
  if (!capture_on || slot < 0 || slot >= MAX_BUFS) return;
  if (slot == slot_newest || slot == slot_gl || slot == slot_mirror) return;
  if (direct_gpu_busy & (1u << (unsigned)slot)) return;
  direct_back[direct_back_in++ % OUT_QUEUE] = slot;
  SetEvent(ev_filled);
}

static int find_out_buf(const omx_buf *b)
{
  for (int i = 0; i < direct_count; i++) {
    if (out_all[i] == b) return i;
  }
  return -1;
}

static int check_direct_ready(void)
{
  const u32 *p = port_def[1];
  u32 count = p[4], min_count = p[5], stride = p[14], rows = p[15];
  int ok = min_count <= MAX_BUFS - DIRECT_EXTRA && count >= min_count + DIRECT_EXTRA && count <= MAX_BUFS &&
           stride >= (u32)active_spec.cw && !(stride & 15u) &&
           rows >= (u32)active_spec.ch && !(rows & 1u) &&
           !active_spec.x && !active_spec.y;
  u64 need = (u64)stride * (rows + (u64)rows / 2u);
  for (u32 i = 0; i < count && ok; i++) {
    ok = out_all[i] && out_all[i]->data && !(((u32)(size_t)out_all[i]->data) & 15u) && out_all[i]->room >= need;
  }
  if (!ok) return 0;
  sys_lock_enter(&dec_lock);
  direct_gpu_busy = 0;
  direct_back_in = direct_back_out = 0;
  direct_count = (int)count;
  direct_stride = (int)stride;
  direct_rows = (int)rows;
  direct_gen++;
  sys_lock_leave(&dec_lock);
  return 1;
}

static int close_omx(void)
{
  omx_unsorted = 0;
  if (!comp) return close_core();
  sys_lock_enter(&dec_lock);
  capture_on = 0;
  direct_count = 0;
  direct_gpu_busy = 0;
  direct_back_out = direct_back_in;
  slot_newest = -1;
  slot_gl = -1;
#if IPLAYVIEW_DIAG
  memset(flight_tab, 0, sizeof flight_tab);
  memset(slot_gl_state, 0, sizeof slot_gl_state);
#endif
  sys_lock_leave(&dec_lock);
  for (u32 t = GetTickCount(); ; Sleep(2)) {
    sys_lock_enter(&dec_lock);
    int failed = rendering < 0;
    int busy = copying || rendering || slot_mirror >= 0;
    sys_lock_leave(&dec_lock);
    if (failed) return 0;
    if (!busy) break;
    if (GetTickCount() - t >= DECODER_COPY_STOP_MS) return 0;
  }
  if (!gl_view_release_direct()) return 0;
  if (state_pending && !wait_omx_state(state_pending)) return 0;
  if (cur_state == OMX_RUN && (set_omx_state(OMX_IDLE) || !wait_omx_state(OMX_IDLE))) return 0;
  if (cur_state == OMX_IDLE && set_omx_state(OMX_LOADED)) return 0;
  if (cur_state != OMX_IDLE && cur_state != OMX_LOADED) return 0;
  for (int i = 0; i < MAX_BUFS; i++) {
    if (in_all[i] && comp->free_buf(comp, base_port, in_all[i])) return 0;
    if (out_all[i] && comp->free_buf(comp, base_port + 1, out_all[i])) return 0;
    in_all[i] = out_all[i] = 0;
  }
  if (!wait_omx_state(OMX_LOADED) || omx_lib.release(comp)) return 0;
  comp = 0;
  return close_core();
}

static int open_omx(int w, int h, int gen)
{
  u32 init_param[4] = { 16, 0 }, store_unit[4] = { 16, 0 };
  if (!omx_lib.dll) {
    omx_lib.dll = sys_load_dll("libomxr_core.dll");
    if (!omx_lib.dll) return 0;
    omx_lib.init = sys_sym(omx_lib.dll, "OMX_Init");
    omx_lib.deinit = sys_sym(omx_lib.dll, "OMX_Deinit");
    omx_lib.get = sys_sym(omx_lib.dll, "OMX_GetHandle");
    omx_lib.release = sys_sym(omx_lib.dll, "OMX_FreeHandle");
    omx_lib.set_log = sys_sym(omx_lib.dll, "OMXR_SetLogMode");
    if (!omx_lib.init || !omx_lib.get || !omx_lib.release) {
      omx_lib.dll = 0;
      return 0;
    }
  }
  if (omx_lib.set_log) omx_lib.set_log(0);
  omx_errors = 0;
  cur_state = OMX_LOADED;
  sys_lock_enter(&dec_lock);
  in_put = in_got = out_put = out_got = 0;
#if IPLAYVIEW_DIAG
  memset(flight_tab, 0, sizeof flight_tab);
  memset(slot_gl_state, 0, sizeof slot_gl_state);
#endif
  sys_lock_leave(&dec_lock);
  if (omx_lib.init()) return 0;
  core_up = 1;
  if (omx_lib.get(&comp, "OMX.RENESAS.VIDEO.DECODER.H264", 0, (void *)omx_callbacks) || !comp) {
    comp = 0;
    return 0;
  }
  if (comp->get_param(comp, OMX_IDX_VIDEO_INIT, init_param)) return 0;
  base_port = init_param[3];
  for (u32 i = 0; i < 2; i++) {
    u32 *p = port_def[i];
    memset(p, 0, sizeof port_def[i]);
    p[0] = 0x60;
    p[2] = base_port + i;
    if (comp->get_param(comp, OMX_IDX_PORT_DEF, p)) return 0;
    p[12] = (u32)w;
    p[13] = (u32)h;
    if (i) {
      p[14] = (u32)((w + 31) & ~31);
      p[15] = (u32)((h + 31) & ~31);
      p[20] = OMX_COLOR_NV12;
      if (p[5] > MAX_BUFS - DIRECT_EXTRA) return 0;
      p[4] = p[5] + DIRECT_EXTRA;
    }
    if (comp->set_param(comp, OMX_IDX_PORT_DEF, p)) return 0;
  }
  u32 fmt[7] = { 0x1C, 0, base_port + 1, 0, 0, OMX_COLOR_NV12, 0 };
  comp->set_param(comp, OMX_IDX_VIDEO_FMT, fmt);
  store_unit[2] = base_port;
  if (!comp->get_param(comp, OMX_IDX_STORE_UNIT, store_unit)) {
    store_unit[3] = 0;
    comp->set_param(comp, OMX_IDX_STORE_UNIT, store_unit);
  }
  omx_unsorted = 0;
  if (!__atomic_load_n(&decoder_sorted, __ATOMIC_ACQUIRE)) {
    u32 reorder[4] = { 0x10, 0, base_port + 1, 0 };
    if (!comp->get_param(comp, OMX_IDX_REORDER, reorder)) {
      reorder[3] = 0;
      if (!comp->set_param(comp, OMX_IDX_REORDER, reorder)) omx_unsorted = 1;
    }
  }
  for (u32 i = 0; i < 2; i++) {
    port_def[i][0] = 0x60;
    port_def[i][2] = base_port + i;
    if (comp->get_param(comp, OMX_IDX_PORT_DEF, port_def[i])) return 0;
  }
  if (!port_def[0][4] || !port_def[1][4] || port_def[0][4] > MAX_BUFS || port_def[1][4] > MAX_BUFS) return 0;
  if (set_omx_state(OMX_IDLE)) return 0;
  int allocation_failed = 0;
  for (u32 k = 0; k < 2; k++) {
    for (u32 i = 0; i < port_def[k][4]; i++) {
      omx_buf *b = 0;
      if (comp->alloc_buf(comp, &b, base_port + k, 0, port_def[k][6]) || !b) {
        if (allocation_failed || b) return 0;
        allocation_failed = 1;
        if (comp->alloc_buf(comp, &b, base_port + k, 0, port_def[k][6]) || !b) return 0;
      }
      (k ? out_all : in_all)[i] = b;
      if (!k) {
        sys_lock_enter(&dec_lock);
        in_free[in_put++ % MAX_BUFS] = b;
        sys_lock_leave(&dec_lock);
      }
    }
  }
  if (allocation_failed && omx_unsorted) {
    __atomic_store_n(&decoder_sorted, 1, __ATOMIC_RELEASE);
    return 0;
  }
  if (!wait_omx_state(OMX_IDLE)) return 0;
  if (set_omx_state(OMX_RUN) || !wait_omx_state(OMX_RUN)) return 0;
  if (!check_direct_ready()) return 0;
  sys_lock_enter(&dec_lock);
  configure_output_layout();
  rejected_outputs = 0;
  capture_on = running && gen == gen_asked;
  sys_lock_leave(&dec_lock);
  for (u32 i = 0; i < port_def[1][4]; i++) {
    if (comp->fill_buf(comp, out_all[i])) return 0;
  }
  return 1;
}

static int head_superseded_locked(void)
{
  if (q_in - q_out < 2) return 0;
  const dec_item *head = &queue[q_out % QUEUE_SLOTS];
  return !head->has_config && !head->is_idr && queue[(q_out + 1) % QUEUE_SLOTS].is_idr;
}

enum { FEED_SUPERSEDED = -1, FEED_FAILED, FEED_READY };

static int take_input_buf(int gen, int first, omx_buf **buf)
{
  for (u32 t = GetTickCount(); GetTickCount() - t < 1000; ) {
    sys_lock_enter(&dec_lock);
    if (!running || gen != gen_asked) {
      sys_lock_leave(&dec_lock);
      return FEED_FAILED;
    }
    if (in_got != in_put) {
      if (first && head_superseded_locked()) {
        q_out++;
        sys_lock_leave(&dec_lock);
        diag_superseded_dec_queue(1);
        return FEED_SUPERSEDED;
      }
      *buf = in_free[in_got++ % MAX_BUFS];
      sys_lock_leave(&dec_lock);
      return FEED_READY;
    }
    sys_lock_leave(&dec_lock);
    WaitForSingleObject(ev_room, 50);
  }
  return FEED_FAILED;
}

static void request_generation_locked(void)
{
  if (submitting) generation_pending = 1;
  else gen_asked++;
}

#if IPLAYVIEW_DIAG
static int feed_omx(int gen, const u8 *cfg, u32 cfg_len, const u8 *frame, u32 len, u32 insert_at, u32 ts, u64 arrive_t)
#else
static int feed_omx(int gen, const u8 *cfg, u32 cfg_len, const u8 *frame, u32 len, u32 insert_at, u32 ts)
#endif
{
  u32 at = 0, total = len + cfg_len;
#if IPLAYVIEW_DIAG
  u32 tag = flight_seq++ & (DIAG_IN_FLIGHT - 1u);
  u64 us = (u64)ts * 1000u + tag;
  u64 feed_t = 0;
#else
  u64 us = (u64)ts * 1000u;
#endif
  while (at < total) {
    omx_buf *buf;
    int result = take_input_buf(gen, !at, &buf);
    if (result != FEED_READY) return result;
    u32 n = 0;
    while (n < buf->room && at < total) {
      const u8 *src;
      u32 chunk;
      if (at < insert_at) {
        src = frame + at;
        chunk = insert_at - at;
      } else if (at < insert_at + cfg_len) {
        src = cfg + (at - insert_at);
        chunk = insert_at + cfg_len - at;
      } else {
        src = frame + (at - cfg_len);
        chunk = total - at;
      }
      if (chunk > buf->room - n) chunk = buf->room - n;
      sys_copy(buf->data + n, src, chunk);
      n += chunk;
      at += chunk;
    }
    buf->filled = n;
    buf->offset = 0;
    buf->ticks = 0;
    buf->ts_lo = (u32)us;
    buf->ts_hi = (u32)(us >> 32);
    buf->flags = at == total ? OMX_FLAG_EOF : 0;
    int err = OMX_ERR_RETRY;
    for (int i = 0; ; i++) {
#if IPLAYVIEW_DIAG
      if (at == total) feed_t = diag_now();
#endif
      sys_lock_enter(&dec_lock);
      int active = running && gen == gen_asked;
      submitting = active;
#if IPLAYVIEW_DIAG
      if (active && at == total) {
        flight_tab[tag].omx_us = us;
        flight_tab[tag].arrive_t = arrive_t;
        flight_tab[tag].feed_t = feed_t;
        flight_tab[tag].gen = gen;
        flight_tab[tag].valid = 1;
      }
#endif
      sys_lock_leave(&dec_lock);
      if (!active) break;
      err = comp->empty_buf(comp, buf);
      sys_lock_enter(&dec_lock);
      submitting = 0;
      if (generation_pending) {
        generation_pending = 0;
        gen_asked++;
      }
      sys_lock_leave(&dec_lock);
      if (gen != gen_asked || err != OMX_ERR_RETRY || i == 500) break;
      Sleep(1);
    }
    if (err) {
      sys_lock_enter(&dec_lock);
#if IPLAYVIEW_DIAG
      if (flight_tab[tag].omx_us == us) flight_tab[tag].valid = 0;
#endif
      in_free[in_put++ % MAX_BUFS] = buf;
      sys_lock_leave(&dec_lock);
      return FEED_FAILED;
    }
  }
#if IPLAYVIEW_DIAG
  diag_on_decode_feed(arrive_t, feed_t);
#endif
  return FEED_READY;
}

static DWORD decoder_thread(void *unused)
{
  static h264_config cfg;
  static u8 missing[H264_CONFIG_CAP];
  int pending = 0;
  int seen_gen = 0, opened = 0, bad = 0;
  (void)unused;
  sys_touch_stack(16);
  for (;;) {
    WaitForSingleObject(ev_work, 250);
    if (seen_gen != gen_asked) {
      seen_gen = gen_asked;
      if (!close_omx()) goto fail;
      cfg.count = cfg.len = 0;
      pending = 0;
      opened = 0;
      bad = 0;
      sys_lock_enter(&dec_lock);
      if (!running) {
        slot_newest = -1;
        q_out = q_in;
      }
      recovering = 0;
      unsorted_input = raw_output = 0;
      gen_done = seen_gen;
      sys_lock_leave(&dec_lock);
    }
    while (running && seen_gen == gen_asked) {
      u32 idx, avail;
      int accepted_unsorted = 0;
      sys_lock_enter(&dec_lock);
      int degraded = opened > 0 && rejected_outputs;
      u32 live_limit = port_def[1][4] - (slot_newest >= 0 ? 1u : 0u);
      int exhausted = degraded && rejected_outputs >= live_limit;
      int can_recover = degraded && !recovering;
      avail = q_in - q_out;
      idx = q_out % QUEUE_SLOTS;
      sys_lock_leave(&dec_lock);
      if (exhausted) {
        if (!close_omx()) goto fail;
        sys_lock_enter(&dec_lock);
        if (seen_gen == gen_asked) decoder_failed = 1;
        sys_lock_leave(&dec_lock);
        opened = -1;
        continue;
      }
      if (!avail) break;
      dec_item *item = &queue[idx];
      int try_restart = can_recover && item->is_idr;
      u32 insert_at = 0, missing_len = 0;
      if (item->has_config || pending || try_restart) {
        missing_len = h264_update_config(&cfg, item->buf, item->len,
                                         pending || try_restart ? missing : 0, &insert_at, try_restart);
      }
      if (try_restart && h264_can_restart(missing, missing_len, item->buf, item->len, missing_len ? insert_at : 0)) {
        if (!close_omx()) goto fail;
        if (seen_gen != gen_asked) break;
        pending = 1;
        recovering = 1;
        opened = 0;
        bad = 0;
      }
      if (!opened) {
        sys_lock_enter(&dec_lock);
        active_spec = want_spec;
        sys_lock_leave(&dec_lock);
        opened = open_omx(active_spec.w, active_spec.h, seen_gen) ? 1 : -1;
        if (opened < 0 && omx_unsorted) {
          if (!close_omx()) goto fail;
          if (!running || seen_gen != gen_asked) break;
          __atomic_store_n(&decoder_sorted, 1, __ATOMIC_RELEASE);
          opened = open_omx(active_spec.w, active_spec.h, seen_gen) ? 1 : -1;
        }
        if (opened < 0) {
          diag_fail_dec_open();
          decoder_failed = 1;
          if (!close_omx()) goto fail;
        }
      }
      if (opened > 0) {
        if (!pending) missing_len = 0;
#if IPLAYVIEW_DIAG
        int fed = feed_omx(seen_gen, missing, missing_len, item->buf, item->len, missing_len ? insert_at : 0, item->ts, item->arrive_t);
#else
        int fed = feed_omx(seen_gen, missing, missing_len, item->buf, item->len, missing_len ? insert_at : 0, item->ts);
#endif
        if (seen_gen != gen_asked) break;
        if (fed == FEED_READY) {
          accepted_unsorted = omx_unsorted;
          pending = 0;
          bad = 0;
        } else if (fed == FEED_FAILED) {
          diag_fail_dec_feed();
          if (item->has_config) pending = 1;
          bad++;
        }
        if (bad > 3 || omx_errors > 20) {
          if (!close_omx()) goto fail;
          opened = 0;
          bad = 0;
          pending = 1;
        }
        if (fed == FEED_SUPERSEDED) continue;
      }
      sys_lock_enter(&dec_lock);
      if (seen_gen == gen_asked) {
        if (accepted_unsorted) unsorted_input = 1;
        q_out++;
      }
      sys_lock_leave(&dec_lock);
    }
  }
fail:
  sys_lock_enter(&dec_lock);
  shutdown_failed = decoder_failed = 1;
  sys_lock_leave(&dec_lock);
  return 1;
}

static void copy_plane_fast(u8 *dst, const u8 *src, u32 w, u32 h, u32 stride)
{
  if (w == stride) {
    w *= h;
    h = 1;
  }
  for (u32 r = 0; r < h; r++) {
    u8 *d = dst;
    const u8 *s = src;
    u32 blocks128 = w >> 7;
    if (blocks128) {
      __asm__ volatile(
        "1: pld [%1, #256]\n"
        "   pld [%1, #320]\n"
        "   vldmia %1!, {d0-d7}\n"
        "   vldmia %1!, {d8-d15}\n"
        "   vstmia %0!, {d0-d7}\n"
        "   vstmia %0!, {d8-d15}\n"
        "   subs %2, %2, #1\n"
        "   bne 1b"
        : "+r"(d), "+r"(s), "+r"(blocks128)
        :
        : "d0", "d1", "d2", "d3", "d4", "d5", "d6", "d7",
          "d8", "d9", "d10", "d11", "d12", "d13", "d14", "d15",
          "cc", "memory");
    }
    u32 rem = w & 127u;
    if (rem >= 64) {
      __asm__ volatile(
        "pld [%1, #256]\n"
        "pld [%1, #320]\n"
        "vldmia %1!, {d0-d7}\n"
        "vstmia %0!, {d0-d7}"
        : "+r"(d), "+r"(s)
        :
        : "d0", "d1", "d2", "d3", "d4", "d5", "d6", "d7", "memory");
      rem -= 64;
    }
    if (rem >= 32) {
      __asm__ volatile("vldmia %1!, {d0-d3}\n vstmia %0!, {d0-d3}"
                       : "+r"(d), "+r"(s) : : "d0", "d1", "d2", "d3", "memory");
      rem -= 32;
    }
    if (rem >= 16) {
      __asm__ volatile("vldmia %1!, {d0-d1}\n vstmia %0!, {d0-d1}"
                       : "+r"(d), "+r"(s) : : "d0", "d1", "memory");
      rem -= 16;
    }
    while (rem >= 4) {
      *(u32 *)(void *)d = *(const u32 *)(const void *)s;
      d += 4;
      s += 4;
      rem -= 4;
    }
    dst += w;
    src += stride;
  }
}

static u32 buf_timestamp(const omx_buf *b)
{
  u32 now = GetTickCount();
#if IPLAYVIEW_DIAG
  u64 us = (u64)now * 1000u + 999u - (((u64)b->ts_hi << 32) | b->ts_lo);
#else
  u64 us = (u64)now * 1000u - (((u64)b->ts_hi << 32) | b->ts_lo);
#endif
  return (us >> 32) ? 0 : now - (u32)us / 1000u;
}

#if IPLAYVIEW_DIAG
static void take_flight(const omx_buf *b, u32 ts, u64 *arrive_t, u64 *feed_t)
{
  u64 out_us = ((u64)b->ts_hi << 32) | b->ts_lo;
  u64 base_us = (u64)ts * 1000u;
  *arrive_t = 0;
  *feed_t = 0;
  sys_lock_enter(&dec_lock);
  if (out_us >= base_us && out_us - base_us < DIAG_IN_FLIGHT) {
    u32 idx = (u32)(out_us - base_us);
    if (flight_tab[idx].valid && flight_tab[idx].omx_us == out_us && flight_tab[idx].gen == gen_done) {
      *arrive_t = flight_tab[idx].arrive_t;
      *feed_t = flight_tab[idx].feed_t;
      flight_tab[idx].valid = 0;
      sys_lock_leave(&dec_lock);
      return;
    }
  }
  for (u32 i = 0; i < DIAG_IN_FLIGHT; i++) {
    if (flight_tab[i].valid && flight_tab[i].omx_us == out_us && flight_tab[i].gen == gen_done) {
      *arrive_t = flight_tab[i].arrive_t;
      *feed_t = flight_tab[i].feed_t;
      flight_tab[i].valid = 0;
      break;
    }
  }
  sys_lock_leave(&dec_lock);
}
#endif

static int is_covered_frame(u32 ts, u32 start_gen)
{
  u32 min_ts = __atomic_load_n(&cover_ts, __ATOMIC_ACQUIRE);
  if (__atomic_load_n(&carplay_busy, __ATOMIC_ACQUIRE) != 0) return 1;
  if (__atomic_load_n(&cover_gen, __ATOMIC_ACQUIRE) != start_gen) return 1;
  return min_ts && ts && (int)(ts - min_ts) <= 0;
}

static int capture_active_locked(void)
{
  return capture_on && running && !generation_pending && gen_done == gen_asked;
}

#if IPLAYVIEW_DIAG
static void publish_batch(omx_buf **batch, const u64 *batch_t, u32 count)
#else
static void publish_batch(omx_buf **batch, u32 count)
#endif
{
  u32 w = (u32)active_spec.cw, h = (u32)active_spec.ch;
  if (!output_span) return;
  u32 start_gen = __atomic_load_n(&cover_gen, __ATOMIC_ACQUIRE);
  omx_buf **latest = 0;
#if IPLAYVIEW_DIAG
  u64 latest_arrive_t = 0, latest_dec_out_t = 0;
#endif
  for (u32 i = 0; i < count; i++) {
    const omx_buf *out = batch[i];
    if (!out || !out->filled) continue;
    omx_errors = 0;
    if (!complete_picture(out)) {
      diag_fail_dec_incomplete();
      continue;
    }
    u32 out_ts = buf_timestamp(out);
#if IPLAYVIEW_DIAG
    u64 arrive_t = 0, feed_t = 0;
    take_flight(out, out_ts, &arrive_t, &feed_t);
    diag_on_decode_out(arrive_t, feed_t, batch_t[i]);
#endif
    if (is_covered_frame(out_ts, start_gen)) {
      diag_skip_covered();
      continue;
    }
#if IPLAYVIEW_DIAG
    if (latest) diag_superseded_dec_batch();
    latest_arrive_t = arrive_t;
    latest_dec_out_t = batch_t[i];
#endif
    latest = &batch[i];
  }
  if (!latest) return;
  omx_buf *b = *latest;
  u32 ts = buf_timestamp(b);
  sys_lock_enter(&dec_lock);
  if (!capture_active_locked() || is_covered_frame(ts, start_gen)) {
    int covered = capture_active_locked();
    sys_lock_leave(&dec_lock);
    if (covered) diag_skip_covered();
    return;
  }
  int k = find_out_buf(b);
  if (k < 0) {
    sys_lock_leave(&dec_lock);
    return;
  }
  *latest = 0;
  int old = slot_newest;
#if IPLAYVIEW_DIAG
  int sup_gl = old >= 0 && slot_gl_state[old] == SLOT_GL_NEW;
  frame_arrive_t[k] = latest_arrive_t;
  frame_dec_out_t[k] = latest_dec_out_t;
  slot_gl_state[k] = SLOT_GL_NEW;
#endif
  frame_w = (int)w;
  frame_h = (int)h;
  slot_newest = k;
  direct_maybe_return(old);
  frame_ts[k] = ts;
  frame_gen[k] = (mirror_generation){ gen_done, start_gen };
  decoder_frames++;
  HANDLE wake = mirror_waiter;
  mirror_waiter = 0;
  sys_lock_leave(&dec_lock);
#if IPLAYVIEW_DIAG
  if (sup_gl) diag_superseded_gl();
#endif
  if (wake) SetEvent(wake);
}

static DWORD capture_thread(void *unused)
{
  (void)unused;
  sys_touch_stack(8);
  u32 wait = 250;
  for (;;) {
    WaitForSingleObject(ev_filled, wait);
    int polled = 0;
    for (;;) {
      omx_buf *batch[MAX_BUFS];
#if IPLAYVIEW_DIAG
      u64 batch_t[MAX_BUFS];
#endif
      u32 count = 0, pictures = 0;
      int need_poll = 0;
      wait = 250;
      sys_lock_enter(&dec_lock);
      if (capture_active_locked()) {
        while (out_got != out_put && count < MAX_BUFS) {
          u32 idx = out_got++ % OUT_QUEUE;
#if IPLAYVIEW_DIAG
          batch_t[count] = out_ready_t[idx];
#endif
          batch[count++] = out_ready[idx];
        }
        pictures = count;
        while (direct_back_out != direct_back_in && count < MAX_BUFS) {
          int k = direct_back[direct_back_out++ % OUT_QUEUE];
          batch[count++] = out_all[k];
        }
        if (!count && direct_gpu_busy) {
          if (!polled) need_poll = 1;
          else wait = direct_gpu_busy == (~0u >> (MAX_BUFS - direct_count)) ? 4 : 16;
        }
        copying = count != 0;
      }
      sys_lock_leave(&dec_lock);
      if (need_poll) {
        polled = 1;
        gl_view_poll_direct();
        continue;
      }
      if (!count) break;
      u32 before = decoder_frames;
#if IPLAYVIEW_DIAG
      if (pictures) publish_batch(batch, batch_t, pictures);
#else
      if (pictures) publish_batch(batch, pictures);
#endif
      if (before != decoder_frames && decoder_on_frame) decoder_on_frame();
      int rejected = 0;
      for (u32 n = 0; n < count; n++) {
        omx_buf *b = batch[n];
        if (!b) continue;
        int err = 0;
        b->filled = 0;
        b->offset = 0;
        b->flags = 0;
        for (int i = 0; ; i++) {
          sys_lock_enter(&dec_lock);
          int active = capture_active_locked();
          sys_lock_leave(&dec_lock);
          if (!active) break;
          err = comp->fill_buf(comp, b);
          if (err != OMX_ERR_RETRY || i == REFILL_RETRIES) break;
          Sleep(1);
        }
        int fail_refill = 0;
        sys_lock_enter(&dec_lock);
        if (err && capture_active_locked()) {
          rejected_outputs++;
          rejected = 1;
          fail_refill = 1;
        } else if (!err) {
          recovering = 0;
        }
        int more = capture_active_locked();
        sys_lock_leave(&dec_lock);
        if (fail_refill) diag_fail_dec_refill();
        if (!more) break;
      }
      sys_lock_enter(&dec_lock);
      copying = 0;
      sys_lock_leave(&dec_lock);
      if (rejected) SetEvent(ev_work);
    }
  }
  return 0;
}

void decoder_release_gl(int ok, int gpu_slot)
{
  if (!threads_ready) return;
  sys_lock_enter(&dec_lock);
  if (rendering < 0) {
    sys_lock_leave(&dec_lock);
    return;
  }
  if (!ok) {
    rendering = -1;
    capture_on = 0;
    decoder_failed = 1;
    sys_lock_leave(&dec_lock);
    return;
  }
  rendering = 0;
  if (gpu_slot >= 0 && gpu_slot < MAX_BUFS) {
#if IPLAYVIEW_DIAG
    slot_gl_state[gpu_slot] = SLOT_GL_DRAWN;
#endif
    direct_gpu_busy |= 1u << (unsigned)gpu_slot;
  } else if (gpu_slot == -2 && direct_gpu_busy) {
    u32 cleared = direct_gpu_busy;
    direct_gpu_busy = 0;
    for (int k = 0; cleared; k++, cleared >>= 1) {
      if (cleared & 1u) direct_maybe_return(k);
    }
  }
  sys_lock_leave(&dec_lock);
}

void decoder_direct_gpu_done(u32 gen, u32 mask)
{
  if (!threads_ready || !mask) return;
  sys_lock_enter(&dec_lock);
  if (capture_on && gen == direct_gen) {
    u32 cleared = direct_gpu_busy & mask;
    direct_gpu_busy &= ~cleared;
    for (int k = 0; cleared; k++, cleared >>= 1) {
      if (cleared & 1u) direct_maybe_return(k);
    }
  }
  sys_lock_leave(&dec_lock);
}

void decoder_copy_uncached(u8 *dst, const u8 *src, u32 len)
{
  if (!((len | (u32)(size_t)dst | (u32)(size_t)src) & 3u)) {
    copy_plane_fast(dst, src, len, 1, len);
  } else {
    sys_copy(dst, src, len);
  }
}

int decoder_prepare(void)
{
  static int lock_ready, dec_started;
  if (decoder_stopped() != 1) return 0;
  if (!threads_ready) {
    if (!lock_ready) {
      sys_lock_init(&dec_lock);
      sys_lock_init(&mirror_lock);
      lock_ready = 1;
    }
    if (!ev_room) ev_room = CreateEventW(0, 0, 0, 0);
    if (!ev_state) ev_state = CreateEventW(0, 0, 0, 0);
    if (!ev_filled) ev_filled = CreateEventW(0, 0, 0, 0);
    if (!ev_work) ev_work = CreateEventW(0, 0, 0, 0);
    if (!ev_room || !ev_state || !ev_filled || !ev_work) return 0;
    if (!dec_started) dec_started = sys_spawn_thread(decoder_thread, 0, 256 * 1024, 246);
    if (!dec_started || !sys_spawn_thread(capture_thread, 0, 128 * 1024, 247)) return 0;
    __sync_synchronize();
    threads_ready = 1;
  }
  decoder_failed = 0;
  return 1;
}

void decoder_watch_output(void)
{
  sys_lock_enter(&dec_lock);
  unsorted_input = raw_output = 0;
  sys_lock_leave(&dec_lock);
}

void decoder_fallback_if_stalled(void)
{
  sys_lock_enter(&dec_lock);
  if (running && gen_done == gen_asked && unsorted_input && !raw_output)
    __atomic_store_n(&decoder_sorted, 1, __ATOMIC_RELEASE);
  sys_lock_leave(&dec_lock);
}

static void retire_mirror_locked(void)
{
  if (mirror_flip != FLIP_RESERVED) return;
  sys_zero(mirror_pixels, mirror_bytes);
  __sync_synchronize();
  mirror_flip = FLIP_OBSOLETE;
}

static void lock_generation(void)
{
  sys_lock_enter(&mirror_lock);
  if (mirror_flip == FLIP_RESERVED) {
    u32 start = GetTickCount();
    while (mirror_flip == FLIP_RESERVED && GetTickCount() - start < 100) {
      sys_lock_leave(&mirror_lock);
      Sleep(2);
      sys_lock_enter(&mirror_lock);
    }
    retire_mirror_locked();
  }
  sys_lock_enter(&dec_lock);
}

static void unlock_generation(void)
{
  sys_lock_leave(&dec_lock);
  sys_lock_leave(&mirror_lock);
}

int decoder_start(int w, int h, int crop_x, int crop_y, int crop_w, int crop_h)
{
  if (!threads_ready || shutdown_failed || decoder_failed) return 0;
  lock_generation();
  if (shutdown_failed || decoder_failed) {
    unlock_generation();
    return 0;
  }
  want_spec.w = w;
  want_spec.h = h;
  want_spec.x = crop_x;
  want_spec.y = crop_y;
  want_spec.cw = crop_w;
  want_spec.ch = crop_h;
  q_out = q_in;
  slot_newest = -1;
  running = 1;
  request_generation_locked();
  unlock_generation();
  SetEvent(ev_room);
  SetEvent(ev_work);
  return 1;
}

static u8 *reserve_slot_buf(u8 *buf, u32 *cap, u32 len)
{
  if (*cap < len) {
    u32 want = (len + 65536u) & ~65535u;
    if (buf) ihu_free(buf);
    buf = LocalAlloc(LMEM_FIXED, want);
    *cap = buf ? want : 0;
  }
  return buf;
}

static u32 trimmed_headers(u32 from, u32 end, const u8 *data, u32 len, u32 prior_len, u8 *headers, u32 *insert_at)
{
  static h264_config trimmed;
  trimmed.count = trimmed.len = 0;
  for (u32 pos = from; pos != end; pos++) {
    dec_item *item = &queue[pos % QUEUE_SLOTS];
    if (item->has_config) h264_update_config(&trimmed, item->buf, item->len, 0, insert_at, 0);
  }
  if (prior_len) h264_update_config(&trimmed, data, prior_len, 0, insert_at, 0);
  if (!trimmed.count) return 0;
  return h264_key_headers(&trimmed, data + prior_len, len - prior_len, headers, insert_at);
}

#if IPLAYVIEW_DIAG
void decoder_push_at(const u8 *data, u32 len, u32 ts, int is_idr, int has_config, u32 prior_len, u64 arrive_t)
#else
void decoder_push(const u8 *data, u32 len, u32 ts, int is_idr, int has_config, u32 prior_len)
#endif
{
  static u8 headers[H264_CONFIG_CAP];
  u8 *buf;
  u32 idx, cap, first, end;
  u32 trimmed = 0;
  sys_lock_enter(&dec_lock);
  end = q_in;
  if (running && is_idr && q_in - q_out > 1) {
    u32 keep = q_out + 1;
    if (!has_config && !prior_len) {
      dec_item *only = 0;
      for (u32 pos = keep; pos != q_in; pos++) {
        dec_item *item = &queue[pos % QUEUE_SLOTS];
        if (!item->has_config) continue;
        if (only) {
          only = 0;
          break;
        }
        only = item;
      }
      if (only) {
        dec_item *dst = &queue[keep++ % QUEUE_SLOTS];
        dec_item tmp = *dst;
        *dst = *only;
        *only = tmp;
      }
    }
    trimmed = end - keep;
    q_in = keep;
  }
  if (!running || q_in - q_out >= QUEUE_SLOTS) {
    int full_drop = running;
    sys_lock_leave(&dec_lock);
    if (trimmed) diag_superseded_dec_queue(trimmed);
    if (full_drop) diag_fail_dec_queue_full();
    return;
  }
  first = q_in;
  idx = first % QUEUE_SLOTS;
  buf = queue[idx].buf;
  cap = queue[idx].cap;
  sys_lock_leave(&dec_lock);
  if (trimmed) diag_superseded_dec_queue(trimmed);

  u32 insert_at = 0;
  u32 extra = first == end && !prior_len ? 0 :
              trimmed_headers(first, end, data, len, prior_len, headers, &insert_at);
  data += prior_len;
  len -= prior_len;
  buf = reserve_slot_buf(buf, &cap, len + extra);
  if (buf) {
    if (extra) {
      if (insert_at) sys_copy(buf, data, insert_at);
      sys_copy(buf + insert_at, headers, extra);
      sys_copy(buf + insert_at + extra, data + insert_at, len - insert_at);
      len += extra;
      has_config = 1;
    } else {
      sys_copy(buf, data, len);
    }
  }

  int pushed = 0, alloc_fail = 0;
  sys_lock_enter(&dec_lock);
  queue[idx].buf = buf;
  queue[idx].cap = cap;
  if (running && cap >= len) {
    queue[idx].len = len;
    queue[idx].ts = ts;
    queue[idx].is_idr = is_idr;
    queue[idx].has_config = has_config;
#if IPLAYVIEW_DIAG
    queue[idx].arrive_t = arrive_t;
#endif
    q_in++;
    pushed = 1;
  } else if (running) {
    alloc_fail = 1;
  }
  sys_lock_leave(&dec_lock);
  if (alloc_fail) diag_fail_dec_alloc();
  if (pushed) SetEvent(ev_work);
}

int decoder_room(void)
{
  return QUEUE_SLOTS - (int)(q_in - q_out);
}

int decoder_latest_frame(u32 *seq, u32 *ts)
{
  if (!threads_ready) return 0;
  sys_lock_enter(&dec_lock);
  int ok = slot_newest >= 0;
  *seq = decoder_frames;
  *ts = ok ? frame_ts[slot_newest] : 0;
  sys_lock_leave(&dec_lock);
  return ok;
}

void decoder_set_cover_ts(u32 ts)
{
  __atomic_store_n(&cover_ts, ts, __ATOMIC_RELEASE);
  if (!ts) return;
  diag_reset_intervals();
  __atomic_add_fetch(&cover_gen, 1, __ATOMIC_RELEASE);
  if (!threads_ready) return;
  sys_lock_enter(&mirror_lock);
  retire_mirror_locked();
  sys_lock_leave(&mirror_lock);
}

void decoder_stop(void)
{
  __atomic_store_n(&cover_ts, 0, __ATOMIC_RELEASE);
  if (!threads_ready) return;
  lock_generation();
  slot_newest = -1;
  running = 0;
  request_generation_locked();
  unlock_generation();
  SetEvent(ev_room);
  SetEvent(ev_work);
}

int decoder_stopped(void)
{
  if (!threads_ready) return 1;
  sys_lock_enter(&dec_lock);
  int res = shutdown_failed ? -1 : (!running && !submitting && gen_done == gen_asked);
  sys_lock_leave(&dec_lock);
  return res;
}

int decoder_take_gl(int *w, int *h, decoder_image *image)
{
  int ok = 0;
  if (!threads_ready) return 0;
  sys_lock_enter(&dec_lock);
  if (slot_newest >= 0 && !rendering && capture_on) {
    if (slot_gl != slot_newest) {
      int old = slot_gl;
      slot_gl = slot_newest;
      direct_maybe_return(old);
    }
    *w = frame_w;
    *h = frame_h;
    image->data = out_all[slot_gl]->data;
    image->idx = slot_gl;
    image->count = direct_count;
    image->stride = direct_stride;
    image->rows = direct_rows;
    image->gen = direct_gen;
#if IPLAYVIEW_DIAG
    image->arrive_t = frame_arrive_t[slot_gl];
    image->dec_out_t = frame_dec_out_t[slot_gl];
    image->is_fresh = slot_gl_state[slot_gl] != SLOT_GL_DRAWN;
    if (slot_gl_state[slot_gl] == SLOT_GL_NEW) slot_gl_state[slot_gl] = SLOT_GL_TAKEN;
#endif
    rendering = 1;
    ok = 1;
  }
  sys_lock_leave(&dec_lock);
  return ok;
}

static int mirror_current(mirror_generation generation)
{
  return running && !generation_pending && generation.decoder == gen_asked &&
         generation.cover == __atomic_load_n(&cover_gen, __ATOMIC_ACQUIRE);
}

#if IPLAYVIEW_DIAG
const u8 *decoder_take_mirror_timed(const u8 **uv, int *w, int *h, int *pitch, u32 *seq, HANDLE wake, u64 *arrive_t, u64 *dec_out_t)
#else
const u8 *decoder_take_mirror(const u8 **uv, int *w, int *h, int *pitch, u32 *seq, HANDLE wake)
#endif
{
  const u8 *y = 0;
  if (!threads_ready) return 0;
  sys_lock_enter(&dec_lock);
  if (capture_on && slot_newest >= 0 && mirror_current(frame_gen[slot_newest]) && decoder_frames != *seq) {
    slot_mirror = slot_newest;
    *w = frame_w;
    *h = frame_h;
    *pitch = direct_stride;
    y = out_all[slot_mirror]->data;
    *uv = y + direct_stride * direct_rows;
    *seq = decoder_frames;
#if IPLAYVIEW_DIAG
    if (arrive_t) *arrive_t = frame_arrive_t[slot_mirror];
    if (dec_out_t) *dec_out_t = frame_dec_out_t[slot_mirror];
#endif
  }
  mirror_waiter = y ? 0 : wake;
  sys_lock_leave(&dec_lock);
  return y;
}

mirror_generation decoder_release_mirror(void)
{
  sys_lock_enter(&dec_lock);
  int old = slot_mirror;
  mirror_generation generation = frame_gen[old];
  slot_mirror = -1;
  direct_maybe_return(old);
  sys_lock_leave(&dec_lock);
  return generation;
}

int decoder_mirror_current(mirror_generation generation)
{
  sys_lock_enter(&dec_lock);
  int current = mirror_current(generation);
  sys_lock_leave(&dec_lock);
  return current;
}

int decoder_begin_mirror_flip(mirror_generation generation, u8 *pixels, size_t bytes)
{
  sys_lock_enter(&mirror_lock);
  int ok = mirror_flip == FLIP_IDLE && decoder_mirror_current(generation);
  if (ok) {
    mirror_pixels = pixels;
    mirror_bytes = bytes;
    mirror_flip = FLIP_RESERVED;
  }
  sys_lock_leave(&mirror_lock);
  return ok;
}

int decoder_end_mirror_flip(void)
{
  sys_lock_enter(&mirror_lock);
  int current = mirror_flip == FLIP_RESERVED;
  mirror_flip = FLIP_IDLE;
  mirror_pixels = 0;
  mirror_bytes = 0;
  sys_lock_leave(&mirror_lock);
  return current;
}
