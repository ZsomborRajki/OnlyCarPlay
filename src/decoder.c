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
  MAX_BUFS = 32,
  OUT_QUEUE = 64,
  REFILL_RETRIES = 3,
  DEFER_MS = 66,
  BENCH_TRIES = 60
};

typedef struct { int w, h, x, y, cw, ch; } stream_spec;

static stream_spec want_spec, active_spec;
static volatile int gen_asked, gen_done, running, shutdown_failed, threads_ready;
static sys_lock dec_lock, mirror_lock;
static int submitting, generation_pending;
static HANDLE ev_work, ev_room, ev_state, ev_filled, mirror_waiter;

volatile unsigned decoder_frames, decoder_deferred;
volatile int decoder_failed;
void (*volatile decoder_on_frame)(void);

typedef struct { u8 *buf; u32 len, cap, ts; int kind; u8 cfg_mask; } dec_item;
static dec_item queue[QUEUE_SLOTS];
static volatile u32 q_in, q_out;

static u8 *frame_buf[4];
static u32 frame_cap[4];
static u32 frame_ts[4];
static mirror_generation frame_gen[4];
static int frame_w, frame_h;
static int slot_newest = -1, slot_gl = -1, slot_mirror = -1;
static enum { FLIP_IDLE, FLIP_RESERVED, FLIP_OBSOLETE } mirror_flip;
static u8 *mirror_pixels;
static size_t mirror_bytes;
static int gl_fresh, capture_on, copying, recovering, mirror_requested;
static u32 rejected_outputs, out_done, requested_output;
static int frame_requested;
static u32 cover_ts, cover_gen;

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
static omx_buf *deferred;
static u32 deferred_at, deferred_gen;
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

static int close_omx(void)
{
  if (!comp) return close_core();
  sys_lock_enter(&dec_lock);
  capture_on = 0;
  frame_requested = 0;
  deferred = 0;
  sys_lock_leave(&dec_lock);
  for (u32 t = GetTickCount(); ; Sleep(2)) {
    sys_lock_enter(&dec_lock);
    int busy = copying;
    sys_lock_leave(&dec_lock);
    if (!busy) break;
    if (GetTickCount() - t >= DECODER_COPY_STOP_MS) return 0;
  }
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
  in_put = in_got = out_put = out_got = out_done = 0;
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
  rejected_outputs = 0;
  capture_on = 1;
  sys_lock_leave(&dec_lock);
  for (u32 i = 0; i < port_def[1][4]; i++) {
    if (comp->fill_buf(comp, out_all[i])) return 0;
  }
  return 1;
}

static omx_buf *take_input_buf(int gen)
{
  for (u32 t = GetTickCount(); GetTickCount() - t < 1000; ) {
    omx_buf *b = 0;
    sys_lock_enter(&dec_lock);
    int active = running && gen == gen_asked;
    if (active && in_got != in_put) b = in_free[in_got++ % MAX_BUFS];
    sys_lock_leave(&dec_lock);
    if (!active || b) return b;
    WaitForSingleObject(ev_room, 50);
  }
  return 0;
}

static void request_generation_locked(void)
{
  if (submitting) generation_pending = 1;
  else gen_asked++;
}

static int feed_omx(int gen, const u8 *a, u32 an, const u8 *b, u32 bn, u32 ts)
{
  u32 at = 0, total = an + bn;
  u64 us = (u64)ts * 1000u;
  while (at < total) {
    omx_buf *buf = take_input_buf(gen);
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
    int err = OMX_ERR_RETRY;
    for (int i = 0; ; i++) {
      sys_lock_enter(&dec_lock);
      int active = running && gen == gen_asked;
      submitting = active;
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
  int saved_mask = 0;
  const int full_cfg = DECODER_CFG_SPS | DECODER_CFG_PPS;
  int seen_gen = 0, opened = 0, bad = 0;
  (void)unused;
  sys_touch_stack(16);
  for (;;) {
    WaitForSingleObject(ev_work, 250);
    if (seen_gen != gen_asked) {
      seen_gen = gen_asked;
      if (!close_omx()) goto fail;
      cfg_len = cfg_saved = 0;
      saved_mask = 0;
      opened = 0;
      bad = 0;
      sys_lock_enter(&dec_lock);
      if (!running) {
        slot_newest = -1;
        q_out = q_in;
      }
      recovering = 0;
      gen_done = seen_gen;
      sys_lock_leave(&dec_lock);
    }
    while (running && seen_gen == gen_asked) {
      u32 idx, avail;
      sys_lock_enter(&dec_lock);
      int degraded = opened > 0 && rejected_outputs;
      int exhausted = degraded && rejected_outputs == port_def[1][4];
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
      int inline_mask = queue[idx].cfg_mask;
      if (can_recover && queue[idx].kind == 2 &&
          (inline_mask == full_cfg || (!inline_mask && saved_mask == full_cfg) ||
           (inline_mask == DECODER_CFG_PPS && cfg_len && saved_mask == DECODER_CFG_SPS)) &&
          h264_can_restart(cfg, inline_mask == full_cfg ? 0 : cfg_saved, queue[idx].buf, queue[idx].len)) {
        if (!close_omx()) goto fail;
        if (seen_gen != gen_asked) break;
        if (!inline_mask) cfg_len = cfg_saved;
        recovering = 1;
        opened = 0;
        bad = 0;
      }
      if (!opened) {
        sys_lock_enter(&dec_lock);
        active_spec = want_spec;
        sys_lock_leave(&dec_lock);
        opened = open_omx(active_spec.w, active_spec.h) ? 1 : -1;
        if (opened < 0) {
          decoder_failed = 1;
          if (!close_omx()) goto fail;
        }
      }
      if (queue[idx].kind == 1) {
        u32 offset = (inline_mask & DECODER_CFG_SPS) ? 0 : cfg_len;
        if (queue[idx].len <= sizeof cfg - offset) {
          memcpy(cfg + offset, queue[idx].buf, queue[idx].len);
          cfg_len = cfg_saved = offset + queue[idx].len;
          saved_mask = (offset ? saved_mask : 0) | inline_mask;
        } else {
          cfg_len = cfg_saved = 0;
          saved_mask = 0;
        }
      } else if (opened > 0) {
        if (queue[idx].kind == 2 && inline_mask == full_cfg) cfg_len = 0;
        if (inline_mask) {
          cfg_saved = 0;
          saved_mask = 0;
        }
        int fed = feed_omx(seen_gen, cfg, cfg_len, queue[idx].buf, queue[idx].len, queue[idx].ts);
        if (seen_gen != gen_asked) break;
        if (fed) {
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

static int spare_output_locked(void)
{
  const u32 *p = port_def[1];
  return p[5] && p[4] > p[5] && rejected_outputs < p[4] - p[5];
}

static void publish_batch(omx_buf **batch, u32 count, omx_buf *previous)
{
  const u32 *p = port_def[1];
  u32 stride = p[14] ? p[14] : (u32)((active_spec.w + 31) & ~31);
  u32 rows = p[15] ? p[15] : p[13];
  u32 w = (u32)active_spec.cw, h = (u32)active_spec.ch;
  u32 right = (u32)active_spec.x + w, bottom = (u32)active_spec.y + h;
  if (stride < right || rows < bottom) return;
  u64 span = ((u64)rows + bottom / 2u - 1u) * stride + right;
  u32 payload = w * h * 3u / 2u;
  u32 start_gen = __atomic_load_n(&cover_gen, __ATOMIC_ACQUIRE);
  omx_buf **latest = 0;
  for (u32 i = 0; i < count; i++) {
    const omx_buf *out = batch[i];
    if (!out || !out->filled) continue;
    if (out != previous) omx_errors = 0;
    if (!out->data || out->offset > out->room || out->filled < payload) continue;
    u32 available = out->room - out->offset;
    if (out == previous && deferred_gen != start_gen) continue;
    if (span <= out->filled && out->filled <= available && !is_covered_frame(buf_timestamp(out), start_gen)) latest = &batch[i];
  }
  if (!latest) return;
  omx_buf *b = *latest;
  if (__atomic_load_n(&carplay_overlay, __ATOMIC_ACQUIRE)) {
    sys_lock_enter(&dec_lock);
    if (capture_active_locked() && spare_output_locked() && slot_newest >= 0 && !mirror_requested &&
        carplay_is_showing() && __atomic_load_n(&carplay_overlay, __ATOMIC_ACQUIRE) &&
        (b != previous || GetTickCount() - deferred_at < DEFER_MS)) {
      if (b != previous) {
        decoder_deferred++;
        deferred_at = GetTickCount();
        deferred_gen = start_gen;
      }
      deferred = b;
      *latest = 0;
      sys_lock_leave(&dec_lock);
      return;
    }
    sys_lock_leave(&dec_lock);
  }
  u32 ts = buf_timestamp(b);
  int slot = pick_free_slot(payload);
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
  if (!capture_active_locked() || is_covered_frame(ts, start_gen)) {
    sys_lock_leave(&dec_lock);
    return;
  }
  frame_w = (int)w;
  frame_h = (int)h;
  slot_newest = slot;
  gl_fresh = 1;
  frame_ts[slot] = ts;
  frame_gen[slot] = (mirror_generation){ gen_done, start_gen };
  decoder_frames++;
  HANDLE wake = mirror_waiter;
  mirror_waiter = 0;
  mirror_requested = 0;
  sys_lock_leave(&dec_lock);
  if (wake) SetEvent(wake);
}

static DWORD capture_thread(void *unused)
{
  (void)unused;
  sys_touch_stack(8);
  u32 wait = 250;
  for (;;) {
    WaitForSingleObject(ev_filled, wait);
    for (;;) {
      omx_buf *batch[MAX_BUFS];
      omx_buf *previous = 0;
      u32 count = 0;
      wait = 250;
      sys_lock_enter(&dec_lock);
      if (capture_active_locked()) {
        if (deferred) {
          u32 age = GetTickCount() - deferred_at;
          if (out_got != out_put || mirror_requested || age >= DEFER_MS || !spare_output_locked() ||
              !__atomic_load_n(&carplay_overlay, __ATOMIC_ACQUIRE)) {
            batch[count++] = previous = deferred;
            deferred = 0;
          } else {
            wait = DEFER_MS - age;
          }
        }
        while (out_got != out_put && count < MAX_BUFS) batch[count++] = out_ready[out_got++ % OUT_QUEUE];
        copying = count != 0;
      }
      sys_lock_leave(&dec_lock);
      if (!count) break;
      u32 before = decoder_frames;
      publish_batch(batch, count, previous);
      sys_lock_enter(&dec_lock);
      if (!deferred) out_done = out_got;
      int acknowledged = frame_requested && (int)(out_done - requested_output) >= 0;
      if (acknowledged) frame_requested = 0;
      sys_lock_leave(&dec_lock);
      if ((acknowledged || before != decoder_frames) && decoder_on_frame &&
          !__atomic_load_n(&carplay_overlay, __ATOMIC_ACQUIRE)) decoder_on_frame();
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
        sys_lock_enter(&dec_lock);
        if (err && capture_active_locked()) {
          rejected_outputs++;
          rejected = 1;
        } else if (!err) {
          recovering = 0;
        }
        int more = capture_active_locked();
        sys_lock_leave(&dec_lock);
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

void decoder_request_frame(void)
{
  if (!threads_ready) return;
  sys_lock_enter(&dec_lock);
  requested_output = out_put;
  frame_requested = capture_active_locked() && out_done != requested_output;
  sys_lock_leave(&dec_lock);
  SetEvent(ev_filled);
}

int decoder_frame_pending(void)
{
  if (!threads_ready) return 0;
  sys_lock_enter(&dec_lock);
  int pending = capture_active_locked() && frame_requested;
  sys_lock_leave(&dec_lock);
  return pending;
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
      queue[idx1].kind = 2;
      queue[idx1].cfg_mask = (u8)idr_cfg_mask;
      q_in += 2u;
      pushed = 1;
    }
  } else if (running && cap0 >= idr_len) {
    queue[idx0].len = idr_len;
    queue[idx0].ts = ts;
    queue[idx0].kind = 2;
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

const u8 *decoder_take_gl(const u8 **uv, int *w, int *h, int *fresh)
{
  const u8 *y = 0;
  if (!threads_ready) return 0;
  sys_lock_enter(&dec_lock);
  if (slot_newest >= 0) {
    *fresh = gl_fresh || slot_gl != slot_newest;
    gl_fresh = 0;
    slot_gl = slot_newest;
    y = frame_buf[slot_gl];
    *w = frame_w;
    *h = frame_h;
    *uv = y + frame_w * frame_h;
  }
  sys_lock_leave(&dec_lock);
  return y;
}

static int mirror_current(mirror_generation generation)
{
  return running && !generation_pending && generation.decoder == gen_asked &&
         generation.cover == __atomic_load_n(&cover_gen, __ATOMIC_ACQUIRE);
}

const u8 *decoder_take_mirror(const u8 **uv, int *w, int *h, u32 *seq, HANDLE wake)
{
  const u8 *y = 0;
  if (!threads_ready) return 0;
  sys_lock_enter(&dec_lock);
  int pending = deferred != 0;
  if ((!pending || !wake) && slot_newest >= 0 && mirror_current(frame_gen[slot_newest]) && decoder_frames != *seq) {
    slot_mirror = slot_newest;
    y = frame_buf[slot_mirror];
    *w = frame_w;
    *h = frame_h;
    *uv = y + frame_w * frame_h;
    *seq = decoder_frames;
  }
  mirror_requested = !y;
  mirror_waiter = y ? 0 : wake;
  sys_lock_leave(&dec_lock);
  if (pending && !y) SetEvent(ev_filled);
  return y;
}

mirror_generation decoder_release_mirror(void)
{
  sys_lock_enter(&dec_lock);
  mirror_generation generation = frame_gen[slot_mirror];
  slot_mirror = -1;
  sys_lock_leave(&dec_lock);
  return generation;
}

int decoder_begin_mirror_flip(mirror_generation generation, u8 *pixels, size_t bytes)
{
  sys_lock_enter(&mirror_lock);
  sys_lock_enter(&dec_lock);
  int ok = mirror_flip == FLIP_IDLE && mirror_current(generation);
  sys_lock_leave(&dec_lock);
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
