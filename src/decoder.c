#include "app.h"

enum {
  OMX_LOADED = 1,
  OMX_IDLE = 2,
  OMX_RUN = 3,
  OMX_CMD_STATE = 0,
  OMX_IDX_VIDEO_INIT = 0x01000004,
  OMX_IDX_PORT_DEF = 0x02000001,
  OMX_IDX_VIDEO_FMT = 0x06000001,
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
  BENCH_TRIES = 60,
  DIRECT_BASE = 4,
  DIRECT_EXTRA = 4
};

typedef struct { int w, h, x, y, cw, ch; } stream_spec;

static stream_spec want_spec, active_spec;
static volatile int gen_asked, gen_done, running, shutdown_failed, threads_ready;
static sys_lock dec_lock;
static HANDLE ev_work, ev_room, ev_state, ev_filled;

volatile unsigned decoder_frames;
volatile int decoder_failed;
void (*volatile decoder_on_frame)(void);

typedef struct { u8 *buf; u32 len, cap, ts; int kind; u8 cfg_mask; } dec_item;
static dec_item queue[QUEUE_SLOTS];
static volatile u32 q_in, q_out;

static u8 *frame_buf[4];
static u32 frame_cap[4];
static u32 frame_ts[DIRECT_BASE + MAX_BUFS];
static int frame_w, frame_h;
static int slot_newest = -1, slot_gl = -1, slot_prev = -1, slot_mirror = -1;
static int gl_fresh, capture_on, copying;
static u32 cover_ts, cover_gen;

static volatile int direct_enabled;
static int omx_extra_bufs, direct_ready, direct_mode, direct_held = -1;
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

static int core_up, state_pending;
static omx_comp *comp;
static volatile u32 cur_state;
static volatile int omx_errors;
static u32 port_def[2][PORT_WORDS];
static u32 base_port;
static omx_buf *in_all[MAX_BUFS], *out_all[MAX_BUFS];
static omx_buf *in_free[MAX_BUFS], *out_ready[OUT_QUEUE];
static volatile u32 in_put, in_got, out_put, out_got;

static u32 bench_count, bench_ms[2];

static int on_event(omx_comp *h, void *app, u32 ev, u32 a, u32 b, void *p)
{
  (void)h; (void)app; (void)p;
  if (ev == 0 && a == OMX_CMD_STATE) {
    cur_state = b;
    SetEvent(ev_state);
  } else if (ev == 1 && a != 0x80001005u) {
    omx_errors++;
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

static int on_fill_done(omx_comp *h, void *app, omx_buf *b)
{
  (void)h; (void)app;
  sys_lock_enter(&dec_lock);
  out_ready[out_put++ % OUT_QUEUE] = b;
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
  if (!err) state_pending = 1;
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
  if (slot < DIRECT_BASE) return;
  if (slot == slot_newest || slot == slot_gl || slot == slot_prev || slot == slot_mirror) return;
  int k = slot - DIRECT_BASE;
  if (k == direct_held) return;
  direct_back[direct_back_in++ % OUT_QUEUE] = k;
  SetEvent(ev_filled);
}

static void forget_direct_gl(void)
{
  int a = slot_newest, b = slot_gl, c = slot_prev;
  if (slot_newest >= DIRECT_BASE) slot_newest = -1;
  if (slot_gl >= DIRECT_BASE) slot_gl = -1;
  if (slot_prev >= DIRECT_BASE) slot_prev = -1;
  direct_maybe_return(a);
  if (b != a) direct_maybe_return(b);
  if (c != a && c != b) direct_maybe_return(c);
}

static int find_out_buf(const omx_buf *b)
{
  for (int i = 0; i < direct_count; i++) {
    if (out_all[i] == b) return i;
  }
  return -1;
}

static void check_direct_ready(void)
{
  const u32 *p = port_def[1];
  u32 count = p[4], min_count = p[5], stride = p[14], rows = p[15];
  int ok = omx_extra_bufs && count >= min_count + DIRECT_EXTRA && count <= MAX_BUFS &&
           stride >= (u32)active_spec.cw && !(stride & 15u) &&
           rows >= (u32)active_spec.ch && !(rows & 1u) &&
           !active_spec.x && !active_spec.y;
  u32 need = stride * rows * 3u / 2u;
  for (u32 i = 0; i < count && ok; i++) {
    ok = out_all[i] && out_all[i]->data && !(((u32)(size_t)out_all[i]->data) & 15u) && out_all[i]->room >= need;
  }
  sys_lock_enter(&dec_lock);
  direct_ready = ok;
  direct_mode = DECODER_DIRECT_OFF;
  direct_held = -1;
  direct_back_in = direct_back_out = 0;
  direct_count = ok ? (int)count : 0;
  direct_stride = ok ? (int)stride : 0;
  direct_rows = ok ? (int)rows : 0;
  direct_gen++;
  sys_lock_leave(&dec_lock);
}

static int close_omx(void)
{
  omx_extra_bufs = 0;
  if (!comp) return close_core();
  sys_lock_enter(&dec_lock);
  capture_on = 0;
  direct_ready = 0;
  direct_mode = DECODER_DIRECT_OFF;
  direct_held = -1;
  direct_back_out = direct_back_in;
  if (slot_newest >= DIRECT_BASE) slot_newest = -1;
  if (slot_gl >= DIRECT_BASE) slot_gl = -1;
  if (slot_prev >= DIRECT_BASE) slot_prev = -1;
  sys_lock_leave(&dec_lock);
  for (u32 t = GetTickCount(); ; Sleep(2)) {
    sys_lock_enter(&dec_lock);
    int busy = copying || slot_mirror >= DIRECT_BASE;
    sys_lock_leave(&dec_lock);
    if (!busy) break;
    if (GetTickCount() - t >= DECODER_COPY_STOP_MS) return 0;
  }
  gl_view_release_direct();
  if (state_pending) return 0;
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

static int open_omx(int w, int h)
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
  sys_lock_leave(&dec_lock);
  if (omx_lib.init()) return 0;
  core_up = 1;
  if (omx_lib.get(&comp, "OMX.RENESAS.VIDEO.DECODER.H264", 0, (void *)omx_callbacks) || !comp) {
    comp = 0;
    return 0;
  }
  if (comp->get_param(comp, OMX_IDX_VIDEO_INIT, init_param)) return 0;
  base_port = init_param[3];
  omx_extra_bufs = 0;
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
      if (__atomic_load_n(&direct_enabled, __ATOMIC_ACQUIRE) && p[5] + DIRECT_EXTRA <= MAX_BUFS) {
        u32 orig = p[4];
        p[4] = p[5] + DIRECT_EXTRA;
        if (!comp->set_param(comp, OMX_IDX_PORT_DEF, p)) {
          omx_extra_bufs = 1;
          continue;
        }
        p[4] = orig;
      }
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
  for (u32 i = 0; i < 2; i++) {
    port_def[i][0] = 0x60;
    port_def[i][2] = base_port + i;
    if (comp->get_param(comp, OMX_IDX_PORT_DEF, port_def[i])) return 0;
  }
  if (!port_def[0][4] || !port_def[1][4] || port_def[0][4] > MAX_BUFS || port_def[1][4] > MAX_BUFS) return 0;
  if (set_omx_state(OMX_IDLE)) return 0;
  for (u32 k = 0; k < 2; k++) {
    for (u32 i = 0; i < port_def[k][4]; i++) {
      omx_buf *b = 0;
      if (comp->alloc_buf(comp, &b, base_port + k, 0, port_def[k][6]) || !b) return 0;
      (k ? out_all : in_all)[i] = b;
      if (!k) {
        sys_lock_enter(&dec_lock);
        in_free[in_put++ % MAX_BUFS] = b;
        sys_lock_leave(&dec_lock);
      }
    }
  }
  if (!wait_omx_state(OMX_IDLE)) return 0;
  if (set_omx_state(OMX_RUN) || !wait_omx_state(OMX_RUN)) return 0;
  sys_lock_enter(&dec_lock);
  capture_on = 1;
  sys_lock_leave(&dec_lock);
  for (u32 i = 0; i < port_def[1][4]; i++) {
    if (comp->fill_buf(comp, out_all[i])) return 0;
  }
  check_direct_ready();
  return 1;
}

static omx_buf *take_input_buf(void)
{
  for (u32 t = GetTickCount(); GetTickCount() - t < 1000; ) {
    omx_buf *b = 0;
    sys_lock_enter(&dec_lock);
    if (in_got != in_put) b = in_free[in_got++ % MAX_BUFS];
    sys_lock_leave(&dec_lock);
    if (b) return b;
    WaitForSingleObject(ev_room, 50);
  }
  return 0;
}

static int feed_omx(const u8 *a, u32 an, const u8 *b, u32 bn, u32 ts)
{
  u32 at = 0, total = an + bn;
  u64 us = (u64)ts * 1000u;
  while (at < total) {
    omx_buf *buf = take_input_buf();
    if (!buf) return 0;
    u32 n = 0;
    while (n < buf->room && at < total) {
      const u8 *src = at < an ? a + at : b + (at - an);
      u32 chunk = at < an ? an - at : total - at;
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
    int err;
    for (int i = 0; (err = comp->empty_buf(comp, buf)) == OMX_ERR_RETRY && i < 500; i++) Sleep(1);
    if (err) {
      sys_lock_enter(&dec_lock);
      in_free[in_put++ % MAX_BUFS] = buf;
      sys_lock_leave(&dec_lock);
      return 0;
    }
  }
  return 1;
}

static DWORD decoder_thread(void *unused)
{
  static u8 cfg[1024];
  u32 cfg_len = 0, cfg_saved = 0;
  int seen_gen = 0, opened = 0, bad = 0;
  (void)unused;
  sys_touch_stack(16);
  for (;;) {
    WaitForSingleObject(ev_work, 250);
    if (seen_gen != gen_asked) {
      seen_gen = gen_asked;
      if (!close_omx()) goto fail;
      cfg_len = cfg_saved = 0;
      opened = 0;
      bad = 0;
      sys_lock_enter(&dec_lock);
      if (!running) {
        slot_newest = -1;
        q_out = q_in;
      }
      gen_done = seen_gen;
      sys_lock_leave(&dec_lock);
    }
    while (running && seen_gen == gen_asked) {
      u32 idx, avail;
      sys_lock_enter(&dec_lock);
      avail = q_in - q_out;
      idx = q_out % QUEUE_SLOTS;
      sys_lock_leave(&dec_lock);
      if (!avail) break;
      if (!opened) {
        sys_lock_enter(&dec_lock);
        active_spec = want_spec;
        sys_lock_leave(&dec_lock);
        opened = open_omx(active_spec.w, active_spec.h) ? 1 : -1;
        if (opened < 0 && omx_extra_bufs) {
          if (!close_omx()) goto fail;
          decoder_set_direct_enabled(0);
          opened = open_omx(active_spec.w, active_spec.h) ? 1 : -1;
        }
        if (opened < 0) {
          decoder_failed = 1;
          if (!close_omx()) goto fail;
        }
      }
      if (queue[idx].kind == 1) {
        if (!cfg_len || (queue[idx].cfg_mask & DECODER_CFG_SPS)) {
          if (queue[idx].len <= sizeof cfg) {
            memcpy(cfg, queue[idx].buf, queue[idx].len);
            cfg_len = cfg_saved = queue[idx].len;
          }
        } else if (cfg_len + queue[idx].len <= sizeof cfg) {
          memcpy(cfg + cfg_len, queue[idx].buf, queue[idx].len);
          cfg_len = cfg_saved = cfg_len + queue[idx].len;
        }
      } else if (opened > 0) {
        if (queue[idx].kind == 2) cfg_len = 0;
        if (feed_omx(cfg, cfg_len, queue[idx].buf, queue[idx].len, queue[idx].ts)) {
          cfg_len = 0;
          bad = 0;
        } else {
          bad++;
        }
        if (bad > 3 || omx_errors > 20) {
          if (!close_omx()) goto fail;
          opened = 0;
          bad = 0;
          cfg_len = cfg_saved;
        }
      }
      sys_lock_enter(&dec_lock);
      if (seen_gen == gen_asked) q_out++;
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

static int use_fast_copy(void)
{
  return bench_count < BENCH_TRIES ? (int)(bench_count & 1u) : bench_ms[1] < bench_ms[0];
}

static u32 buf_timestamp(const omx_buf *b)
{
  u32 now = GetTickCount();
  u64 us = (u64)now * 1000u - (((u64)b->ts_hi << 32) | b->ts_lo);
  return (us >> 32) ? 0 : now - (u32)us / 1000u;
}

static int pick_free_slot(u32 need)
{
  int slot;
  u32 cap;
  u8 *retire[4] = { 0 };
  int retire_n = 0;
  sys_lock_enter(&dec_lock);
  for (slot = 0; slot == slot_newest || slot == slot_gl || slot == slot_mirror; slot++) ;
  cap = frame_cap[slot];
  sys_lock_leave(&dec_lock);

  u8 *replacement = 0;
  if (cap < need) {
    replacement = LocalAlloc(LMEM_FIXED, need);
    if (!replacement) return -1;
  }

  sys_lock_enter(&dec_lock);
  if (replacement) {
    if (frame_buf[slot]) retire[retire_n++] = frame_buf[slot];
    frame_buf[slot] = replacement;
    frame_cap[slot] = need;
  }
  for (int i = 0; i < 4; i++) {
    if (i == slot_newest || i == slot_gl || i == slot_mirror || !frame_buf[i] || frame_cap[i] >= need) continue;
    retire[retire_n++] = frame_buf[i];
    frame_buf[i] = 0;
    frame_cap[i] = 0;
  }
  sys_lock_leave(&dec_lock);

  for (int i = 0; i < retire_n; i++) ihu_free(retire[i]);
  return slot;
}

static int is_covered_frame(u32 ts, u32 start_gen, u32 *min_ts_out)
{
  u32 min_ts = __atomic_load_n(&cover_ts, __ATOMIC_ACQUIRE);
  if (min_ts_out) *min_ts_out = min_ts;
  if (__atomic_load_n(&carplay_busy, __ATOMIC_ACQUIRE) != 0) return 1;
  if (__atomic_load_n(&cover_gen, __ATOMIC_ACQUIRE) != start_gen) return 1;
  return min_ts && ts && (int)(ts - min_ts) <= 0;
}

static void store_frame(const omx_buf *b, u32 ts, u32 start_gen)
{
  const u32 *p = port_def[1];
  u32 stride = p[14] ? p[14] : (u32)((active_spec.w + 31) & ~31);
  u32 rows = p[15] ? p[15] : p[13];
  u32 w = (u32)active_spec.cw, h = (u32)active_spec.ch;
  if (b->room && stride * rows + stride * (h / 2u) > b->room) return;
  int slot = pick_free_slot(w * h * 3u / 2u);
  if (slot < 0) return;
  const u8 *y = b->data + b->offset + stride * (u32)active_spec.y + (u32)active_spec.x;
  const u8 *uv = b->data + b->offset + stride * rows + stride * (u32)(active_spec.y / 2) + (u32)active_spec.x;
  u8 *dst = frame_buf[slot];
  u32 started = GetTickCount();
  int fast = use_fast_copy() && !((w | stride | (u32)(size_t)y | (u32)(size_t)uv | (u32)(size_t)dst) & 3u);
  if (fast) {
    copy_plane_fast(dst, y, w, h, stride);
    copy_plane_fast(dst + w * h, uv, w, h / 2u, stride);
  } else {
    for (u32 r = 0; r < h; r++, y += stride, dst += w) sys_copy(dst, y, w);
    for (u32 r = 0; r < h / 2u; r++, uv += stride, dst += w) sys_copy(dst, uv, w);
  }
  if (bench_count < BENCH_TRIES) {
    bench_ms[bench_count & 1u] += GetTickCount() - started;
    bench_count++;
  }
  sys_lock_enter(&dec_lock);
  if (!capture_on || !running || is_covered_frame(ts, start_gen, 0)) {
    sys_lock_leave(&dec_lock);
    return;
  }
  int old = slot_newest;
  frame_w = (int)w;
  frame_h = (int)h;
  slot_newest = slot;
  gl_fresh = 1;
  frame_ts[slot] = ts;
  direct_maybe_return(old);
  sys_lock_leave(&dec_lock);
  decoder_frames++;
  if (decoder_on_frame) decoder_on_frame();
}

static DWORD capture_thread(void *unused)
{
  (void)unused;
  sys_touch_stack(8);
  for (;;) {
    WaitForSingleObject(ev_filled, 250);
    for (;;) {
      omx_buf *ret = 0;
      int active = 0;
      sys_lock_enter(&dec_lock);
      active = capture_on && running;
      if (direct_back_out != direct_back_in) {
        int k = direct_back[direct_back_out++ % OUT_QUEUE];
        if (k >= 0 && k < direct_count) ret = out_all[k];
      }
      sys_lock_leave(&dec_lock);
      if (ret) {
        ret->filled = 0;
        ret->offset = 0;
        ret->flags = 0;
        if (active && comp) comp->fill_buf(comp, ret);
        continue;
      }
      omx_buf *b = 0;
      int skip = 0;
      sys_lock_enter(&dec_lock);
      if (capture_on && running && out_got != out_put) {
        b = out_ready[out_got++ % OUT_QUEUE];
        if (b) {
          copying = 1;
          skip = out_got != out_put;
        }
      }
      sys_lock_leave(&dec_lock);
      if (!b) break;
      int held_direct = 0;
      if (b->filled) {
        omx_errors = 0;
        if (!__atomic_load_n(&carplay_busy, __ATOMIC_ACQUIRE)) {
          u32 start_gen = __atomic_load_n(&cover_gen, __ATOMIC_ACQUIRE);
          u32 min_ts = 0;
          u32 ts = buf_timestamp(b);
          if (!is_covered_frame(ts, start_gen, &min_ts)) {
            if (skip) {
              if (!min_ts) decoder_frames++;
            } else {
              int k = b->offset ? -1 : find_out_buf(b);
              int published_direct = 0;
              if (k >= 0) {
                sys_lock_enter(&dec_lock);
                if (capture_on && running && direct_mode == DECODER_DIRECT_ALL && !is_covered_frame(ts, start_gen, 0)) {
                  int old = slot_newest;
                  frame_w = active_spec.cw;
                  frame_h = active_spec.ch;
                  slot_newest = DIRECT_BASE + k;
                  gl_fresh = 1;
                  frame_ts[DIRECT_BASE + k] = ts;
                  direct_maybe_return(old);
                  published_direct = 1;
                  held_direct = 1;
                }
                sys_lock_leave(&dec_lock);
              }
              if (published_direct) {
                decoder_frames++;
                if (decoder_on_frame) decoder_on_frame();
              } else {
                store_frame(b, ts, start_gen);
                if (k >= 0) {
                  sys_lock_enter(&dec_lock);
                  if (capture_on && running && direct_mode == DECODER_DIRECT_PROBE && direct_held < 0) {
                    direct_held = k;
                    held_direct = 1;
                  }
                  sys_lock_leave(&dec_lock);
                }
              }
            }
          }
        }
      }
      if (!held_direct) {
        b->filled = 0;
        b->offset = 0;
        b->flags = 0;
        sys_lock_enter(&dec_lock);
        active = capture_on && running;
        sys_lock_leave(&dec_lock);
        if (active && comp) comp->fill_buf(comp, b);
      }
      sys_lock_enter(&dec_lock);
      copying = 0;
      sys_lock_leave(&dec_lock);
    }
  }
  return 0;
}

void decoder_set_direct_enabled(int on)
{
  __atomic_store_n(&direct_enabled, on ? 1 : 0, __ATOMIC_RELEASE);
}

int decoder_direct_buffers(u8 **data, int *stride, int *rows, u32 *gen)
{
  int n = 0;
  if (!threads_ready) return 0;
  sys_lock_enter(&dec_lock);
  if (direct_ready && capture_on && running) {
    n = direct_count;
    *stride = direct_stride;
    *rows = direct_rows;
    *gen = direct_gen;
    for (int i = 0; i < n; i++) data[i] = out_all[i]->data;
  }
  sys_lock_leave(&dec_lock);
  return n;
}

void decoder_set_direct_mode(int mode, u32 gen)
{
  if (!threads_ready) return;
  sys_lock_enter(&dec_lock);
  if (direct_ready && gen == direct_gen) {
    if (direct_held >= 0) {
      int k = direct_held;
      direct_held = -1;
      direct_maybe_return(DIRECT_BASE + k);
    }
    if (direct_mode == DECODER_DIRECT_ALL && mode != DECODER_DIRECT_ALL) forget_direct_gl();
    direct_mode = mode;
  }
  sys_lock_leave(&dec_lock);
  SetEvent(ev_filled);
}

int decoder_direct_held(void)
{
  int k = -1;
  if (!threads_ready) return -1;
  sys_lock_enter(&dec_lock);
  if (direct_ready && direct_mode == DECODER_DIRECT_PROBE) k = direct_held;
  sys_lock_leave(&dec_lock);
  return k;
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

void decoder_start(int w, int h, int crop_x, int crop_y, int crop_w, int crop_h)
{
  if (!threads_ready || shutdown_failed || decoder_failed) return;
  sys_lock_enter(&dec_lock);
  want_spec.w = w;
  want_spec.h = h;
  want_spec.x = crop_x;
  want_spec.y = crop_y;
  want_spec.cw = crop_w;
  want_spec.ch = crop_h;
  q_out = q_in;
  running = 1;
  gen_asked++;
  sys_lock_leave(&dec_lock);
  SetEvent(ev_work);
}

static u8 *stage_slot_buf(u8 *buf, u32 *cap, const u8 *data, u32 len)
{
  if (*cap < len) {
    u32 want = (len + 65536u) & ~65535u;
    if (buf) ihu_free(buf);
    buf = LocalAlloc(LMEM_FIXED, want);
    *cap = buf ? want : 0;
  }
  if (*cap >= len) sys_copy(buf, data, len);
  return buf;
}

void decoder_push_key(const u8 *cfg, u32 cfg_len, const u8 *idr, u32 idr_len, u32 ts, int cfg_mask, int idr_cfg_mask)
{
  u32 need_slots = cfg_len ? 2u : 1u;
  u32 idx0, idx1 = 0, cap0, cap1 = 0;
  u8 *buf0, *buf1 = 0;
  int supplied = (cfg_len ? cfg_mask : 0) | idr_cfg_mask;
  int need_cfg = (DECODER_CFG_SPS | DECODER_CFG_PPS) & ~supplied;
  sys_lock_enter(&dec_lock);
  if (!running) {
    sys_lock_leave(&dec_lock);
    return;
  }
  if (q_in - q_out >= 3 || q_in - q_out + need_slots > QUEUE_SLOTS) {
    if (need_cfg && q_in > q_out) {
      u32 last_sps = 0, last_pps = 0, keep_pos[2];
      int has_sps = 0, has_pps = 0, keep_n = 0;
      for (u32 p = q_out + 1u; p < q_in; p++) {
        u8 m = queue[p % QUEUE_SLOTS].cfg_mask;
        if (m & DECODER_CFG_SPS) {
          last_sps = p;
          has_sps = 1;
        }
        if (m & DECODER_CFG_PPS) {
          last_pps = p;
          has_pps = 1;
        }
      }
      if ((need_cfg & DECODER_CFG_SPS) && has_sps) keep_pos[keep_n++] = last_sps;
      if ((need_cfg & DECODER_CFG_PPS) && has_pps && (!keep_n || keep_pos[0] != last_pps)) {
        keep_pos[keep_n++] = last_pps;
      }
      if (keep_n == 2 && keep_pos[0] > keep_pos[1]) {
        u32 t = keep_pos[0];
        keep_pos[0] = keep_pos[1];
        keep_pos[1] = t;
      }
      for (int k = 0; k < keep_n; k++) {
        u32 dst_i = (q_out + 1u + (u32)k) % QUEUE_SLOTS;
        u32 src_i = keep_pos[k] % QUEUE_SLOTS;
        if (dst_i != src_i) {
          dec_item tmp = queue[dst_i];
          queue[dst_i] = queue[src_i];
          queue[src_i] = tmp;
        }
      }
      q_in = q_out + 1u + (u32)keep_n;
    } else if (q_in > q_out) {
      q_in = q_out + 1u;
    }
  }
  if (q_in - q_out + need_slots > QUEUE_SLOTS) {
    sys_lock_leave(&dec_lock);
    return;
  }
  idx0 = q_in % QUEUE_SLOTS;
  buf0 = queue[idx0].buf;
  cap0 = queue[idx0].cap;
  if (need_slots == 2u) {
    idx1 = (q_in + 1u) % QUEUE_SLOTS;
    buf1 = queue[idx1].buf;
    cap1 = queue[idx1].cap;
  }
  sys_lock_leave(&dec_lock);

  if (need_slots == 2u) {
    buf0 = stage_slot_buf(buf0, &cap0, cfg, cfg_len);
    buf1 = stage_slot_buf(buf1, &cap1, idr, idr_len);
  } else {
    buf0 = stage_slot_buf(buf0, &cap0, idr, idr_len);
  }

  int pushed = 0;
  sys_lock_enter(&dec_lock);
  queue[idx0].buf = buf0;
  queue[idx0].cap = cap0;
  if (need_slots == 2u) {
    queue[idx1].buf = buf1;
    queue[idx1].cap = cap1;
    if (running && cap0 >= cfg_len && cap1 >= idr_len) {
      queue[idx0].len = cfg_len;
      queue[idx0].ts = ts;
      queue[idx0].kind = 1;
      queue[idx0].cfg_mask = (u8)cfg_mask;
      queue[idx1].len = idr_len;
      queue[idx1].ts = ts;
      queue[idx1].kind = 0;
      queue[idx1].cfg_mask = (u8)idr_cfg_mask;
      q_in += 2u;
      pushed = 1;
    }
  } else if (running && cap0 >= idr_len) {
    queue[idx0].len = idr_len;
    queue[idx0].ts = ts;
    queue[idx0].kind = idr_cfg_mask == (DECODER_CFG_SPS | DECODER_CFG_PPS) ? 2 : 0;
    queue[idx0].cfg_mask = (u8)idr_cfg_mask;
    q_in++;
    pushed = 1;
  }
  sys_lock_leave(&dec_lock);
  if (pushed) SetEvent(ev_work);
}

void decoder_push(const u8 *data, u32 len, u32 ts, int kind, int cfg_mask)
{
  if (kind == 2) {
    decoder_push_key(0, 0, data, len, ts, 0, cfg_mask);
    return;
  }
  u8 *buf;
  u32 idx, cap;
  sys_lock_enter(&dec_lock);
  if (!running || q_in - q_out >= QUEUE_SLOTS) {
    sys_lock_leave(&dec_lock);
    return;
  }
  idx = q_in % QUEUE_SLOTS;
  buf = queue[idx].buf;
  cap = queue[idx].cap;
  sys_lock_leave(&dec_lock);

  buf = stage_slot_buf(buf, &cap, data, len);

  int pushed = 0;
  sys_lock_enter(&dec_lock);
  queue[idx].buf = buf;
  queue[idx].cap = cap;
  if (running && cap >= len) {
    queue[idx].len = len;
    queue[idx].ts = ts;
    queue[idx].kind = kind;
    queue[idx].cfg_mask = (u8)cfg_mask;
    q_in++;
    pushed = 1;
  }
  sys_lock_leave(&dec_lock);
  if (pushed) SetEvent(ev_work);
}

int decoder_room(void)
{
  return QUEUE_SLOTS - (int)(q_in - q_out);
}

int decoder_frame_since(u32 since)
{
  if (!threads_ready) return 0;
  sys_lock_enter(&dec_lock);
  int ok = slot_newest >= 0 && frame_ts[slot_newest] && (int)(frame_ts[slot_newest] - since) >= 0;
  sys_lock_leave(&dec_lock);
  return ok;
}

void decoder_set_cover_ts(u32 ts)
{
  __atomic_store_n(&cover_ts, ts, __ATOMIC_RELEASE);
  if (ts) __atomic_add_fetch(&cover_gen, 1, __ATOMIC_RELEASE);
}

void decoder_stop(void)
{
  __atomic_store_n(&cover_ts, 0, __ATOMIC_RELEASE);
  if (!threads_ready) return;
  sys_lock_enter(&dec_lock);
  running = 0;
  gen_asked++;
  sys_lock_leave(&dec_lock);
  SetEvent(ev_work);
}

int decoder_stopped(void)
{
  if (!threads_ready) return 1;
  sys_lock_enter(&dec_lock);
  int res = shutdown_failed ? -1 : (!running && gen_done == gen_asked);
  sys_lock_leave(&dec_lock);
  return res;
}

const u8 *decoder_take_gl(const u8 **uv, int *w, int *h, int *fresh, int *direct_idx)
{
  const u8 *y = 0;
  *direct_idx = -1;
  if (!threads_ready) return 0;
  sys_lock_enter(&dec_lock);
  if (slot_newest >= 0) {
    *fresh = gl_fresh || slot_gl != slot_newest;
    gl_fresh = 0;
    if (slot_gl != slot_newest) {
      int old_prev = slot_prev;
      slot_prev = slot_gl >= DIRECT_BASE ? slot_gl : -1;
      slot_gl = slot_newest;
      direct_maybe_return(old_prev);
    }
    *w = frame_w;
    *h = frame_h;
    if (slot_gl >= DIRECT_BASE) {
      int k = slot_gl - DIRECT_BASE;
      *direct_idx = k;
      y = out_all[k]->data;
      *uv = y + direct_stride * direct_rows;
    } else {
      y = frame_buf[slot_gl];
      *uv = y + frame_w * frame_h;
    }
  }
  sys_lock_leave(&dec_lock);
  return y;
}

const u8 *decoder_take_mirror(const u8 **uv, int *w, int *h, int *stride, u32 *seq)
{
  const u8 *y = 0;
  if (!threads_ready) return 0;
  sys_lock_enter(&dec_lock);
  if (slot_newest >= 0 && decoder_frames != *seq) {
    slot_mirror = slot_newest;
    *w = frame_w;
    *h = frame_h;
    if (slot_mirror >= DIRECT_BASE) {
      int k = slot_mirror - DIRECT_BASE;
      *stride = direct_stride;
      y = out_all[k]->data;
      *uv = y + direct_stride * direct_rows;
    } else {
      *stride = frame_w;
      y = frame_buf[slot_mirror];
      *uv = y + frame_w * frame_h;
    }
    *seq = decoder_frames;
  }
  sys_lock_leave(&dec_lock);
  return y;
}

void decoder_release_mirror(void)
{
  if (!threads_ready) return;
  sys_lock_enter(&dec_lock);
  int old = slot_mirror;
  slot_mirror = -1;
  direct_maybe_return(old);
  sys_lock_leave(&dec_lock);
}
