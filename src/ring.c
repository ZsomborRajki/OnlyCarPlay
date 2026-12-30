#include "dipo.h"
#include "h264.h"

#define RING_SIZE 0x70800u

enum { PLAYER_ALL, PLAYER_FIRST, PLAYER_NONE, MAX_SCAN_RECS = 256, MAX_SCAN_NALS = 32, PREFIX_CAP = 8192 };

typedef struct {
  u32 magic, put, got, used, readers, stop;
  u8 data[RING_SIZE];
} dipo_ring;

static volatile dipo_ring *ring_mem;
static HANDLE ring_mutex, ring_event, ev_ring;
static u8 *frame_scratch;
static u8 prefix[PREFIX_CAP];
static u32 prefix_len;
static int prefix_has_config;

static volatile int player_policy;
static const volatile u32 *guard_used;
static u32 guard_put;
static int guard_valid;

static u32 ring_at, ring_seen, ring_behind;
static u32 release_at, release_bytes, release_progress;
static u8 release_tail[16];
static int release_retry;
static int release_valid, native_reader;
static u32 cover_bytes, cover_mark_ts;
static u32 scan_at, scan_end;
static int scan_valid;
static u32 first_seen_at, got_prev, got_moved_at;
static int stream_begun, need_sps, ring_lost, active_has_pps;
static u32 frames_in;
static h264_sps active_sps;

static void clear_prefix(void)
{
  prefix_len = 0;
  prefix_has_config = 0;
}

static void ring_copy_out(u8 *dst, u32 from, u32 offset, u32 len)
{
  u32 at = (from + offset) % RING_SIZE;
  u32 part = RING_SIZE - at;
  if (len < part) part = len;
  if (part) sys_copy(dst, (const void *)(ring_mem->data + at), part);
  if (part < len) sys_copy(dst + part, (const void *)ring_mem->data, len - part);
}

static int probe_first_picture(u32 got, u32 used, h264_sps *s)
{
  if (got > RING_SIZE || (got & 3) || used < 16 || used > RING_SIZE) return 0;
  if (*(volatile u32 *)(ring_mem->data + got % RING_SIZE) != 8) return 0;
  u32 len = *(volatile u32 *)(ring_mem->data + (got + 12) % RING_SIZE);
  if (!len || len > used - 16) return 0;
  return h264_probe_sps(s, got + 16, len, ring_copy_out);
}

static int first_is_full_height(void)
{
  u32 got = ring_mem->got, used = ring_mem->used;
  h264_sps s;
  return probe_first_picture(got, used, &s) && s.width == FULL_W && s.height == FULL_H;
}

static DWORD guard_thread(void *unused)
{
  (void)unused;
  sys_touch_stack(2);
  for (;;) {
    if (player_policy == PLAYER_ALL) {
      Sleep(20);
      continue;
    }
    DWORD r = WaitForSingleObject(ring_event, 100);
    if (r && r != WAIT_TIMEOUT) {
      player_policy = PLAYER_ALL;
      continue;
    }
    if (!dipo_wait_mutex(ring_mutex, 1000)) continue;
    int wake_other = 0, wake_worker = 0;
    if (ring_mem->used) {
      if (player_policy == PLAYER_FIRST) {
        int next = (!ring_mem->stop && first_is_full_height()) ? PLAYER_NONE : PLAYER_ALL;
        __sync_bool_compare_and_swap(&player_policy, PLAYER_FIRST, next);
      }
      if (player_policy == PLAYER_NONE && *(volatile u32 *)(ring_mem->data + ring_mem->got % RING_SIZE) == 8) {
        u32 p = ring_mem->put;
        ring_mem->got = p;
        ring_mem->used = 0;
        __atomic_store_n(&guard_put, p, __ATOMIC_RELEASE);
        __atomic_store_n(&guard_valid, 1, __ATOMIC_RELEASE);
        wake_worker = 1;
      }
    }
    wake_other = ring_mem->used || ring_mem->stop;
    if (wake_other) SetEvent(ring_event);
    ReleaseMutex(ring_mutex);
    if (wake_worker && ev_ring) SetEvent(ev_ring);
    if (wake_other) Sleep(10);
  }
  return 0;
}

void ring_init(void)
{
  if (!ev_ring) ev_ring = CreateEventW(0, 0, 0, 0);
}

void ring_wake(void)
{
  if (ev_ring) SetEvent(ev_ring);
}

void ring_wait(DWORD ms)
{
  if (ev_ring) WaitForSingleObject(ev_ring, ms);
  else Sleep(ms);
}

void ring_capture_release(int retry)
{
  release_retry = retry;
  if (!retry) player_policy = PLAYER_ALL;
  release_progress = GetTickCount();
  release_at = ring_mem->put;
  release_bytes = 0;
  release_valid = release_at <= RING_SIZE && !(release_at & 3);
  if (release_valid) ring_copy_out(release_tail, release_at, RING_SIZE - sizeof release_tail, sizeof release_tail);
}

void ring_yield_release(void)
{
  player_policy = PLAYER_ALL;
  release_retry = 0;
  ring_track_release();
}

void ring_track_release(void)
{
  if (!release_valid) return;
  u32 put = ring_mem->put;
  u32 bytes = (put + RING_SIZE - release_at) % RING_SIZE;
  u32 now = GetTickCount();
  u8 tail[sizeof release_tail];
  ring_copy_out(tail, release_at, RING_SIZE - sizeof tail, sizeof tail);
  if (memcmp(tail, release_tail, sizeof tail) || put > RING_SIZE || (put & 3) || bytes < release_bytes || ring_mem->used >= RING_SIZE ||
      (release_retry && release_bytes && now - release_progress > 400)) {
    release_valid = 0;
    return;
  }
  if (bytes != release_bytes) release_progress = now;
  release_bytes = bytes;
}

void ring_log_release(unsigned origin)
{
  diag_handoff(DIAG_USB_BUFFER, origin, release_valid ? release_bytes : 0, release_valid);
#if IPLAYVIEW_DIAG
  if (origin == 2) {
    h264_sps s;
    int known = release_valid && probe_first_picture(release_at, release_bytes, &s);
    if (known) {
      u8 tail[sizeof release_tail];
      ring_copy_out(tail, release_at, RING_SIZE - sizeof tail, sizeof tail);
      known = !memcmp(tail, release_tail, sizeof tail);
    }
    diag_handoff(DIAG_USB_HANDOFF_SIZE, known ? s.width : 0, known ? s.height : 0, known);
  }
#endif
}

int ring_open(void)
{
  if (!ring_mem) {
    HANDLE map_h = 0;
    volatile dipo_ring *r = dipo_open_shared(L"DIPOQUEUEMEM", &map_h);
    if (!r) return 0;
    if (r->magic != 0x11435612u) {
      UnmapViewOfFile((const void *)r);
      CloseHandle(map_h);
      return 0;
    }
    HANDLE m = CreateMutexW(0, 0, L"DIPOQUEUELOCK");
    HANDLE e = CreateEventW(0, 0, 0, L"DIPOQUEUEEVENT");
    u8 *buf = (m && e) ? ihu_alloc(RING_SIZE + PREFIX_CAP) : 0;
    if (!buf) {
      if (m) CloseHandle(m);
      if (e) CloseHandle(e);
      UnmapViewOfFile((const void *)r);
      CloseHandle(map_h);
      return 0;
    }
    ring_mutex = m;
    ring_event = e;
    frame_scratch = buf + PREFIX_CAP;
    ring_mem = r;
  }
  if (!guard_used && sys_spawn_thread(guard_thread, 0, 0, 100)) guard_used = &ring_mem->used;
  if (!guard_used) return 0;
  u32 put = ring_mem->put;
  if (put > RING_SIZE || (put & 3)) return 0;
  native_reader = 0;
  if (!dipo_st.stream) player_policy = PLAYER_FIRST;
  ring_at = ring_seen = put;
  __atomic_store_n(&guard_valid, 0, __ATOMIC_RELEASE);
  ring_behind = 0;
  cover_bytes = 0;
  cover_mark_ts = 0;
  scan_valid = 0;
  got_prev = ring_mem->got;
  got_moved_at = GetTickCount();
  stream_begun = 0;
  first_seen_at = 0;
  clear_prefix();
  need_sps = 1;
  active_has_pps = 0;
  ring_lost = 0;
  return 1;
}

int ring_open_replacement(void)
{
  if (!ring_open()) return 0;
  native_reader = 1;
  player_policy = PLAYER_ALL;
  ring_track_release();
  ring_log_release(release_retry);
  if (release_valid) {
    ring_at = release_at;
    ring_behind = release_bytes;
    u32 consumed = (got_prev + RING_SIZE - release_at) % RING_SIZE;
    if (got_prev <= RING_SIZE && !(got_prev & 3) && consumed && consumed <= release_bytes)
      stream_begun = 1;
  }
  return 1;
}

int ring_is_open(void) { return ring_mem != 0; }
void ring_set_all_policy(void) { player_policy = PLAYER_ALL; }
int ring_needs_sps(void) { return need_sps; }
int ring_was_lost(void) { return ring_lost; }
u32 ring_frames_in(void) { return frames_in; }

void ring_mark_fresh_key(void)
{
  clear_prefix();
  need_sps = 1;
  ring_lost = 0;
}

void ring_mark_covered(u32 covered_ts)
{
  if (!ring_mem) return;
  cover_bytes = (ring_mem->put - ring_at + RING_SIZE) % RING_SIZE;
  cover_mark_ts = covered_ts;
}

void ring_on_poll(int active, u32 stream)
{
  if (active && !native_reader && guard_used && !stream && (player_policy == PLAYER_ALL || !*guard_used)) {
    player_policy = PLAYER_FIRST;
  }
}

void ring_discard(void)
{
  ring_at = ring_seen = ring_mem->put;
  __atomic_store_n(&guard_valid, 0, __ATOMIC_RELEASE);
  ring_behind = 0;
  cover_bytes = 0;
  cover_mark_ts = 0;
  scan_valid = 0;
  clear_prefix();
  need_sps = 1;
  active_has_pps = 0;
  ring_lost = 0;
  diag_reset_intervals();
}

void ring_reset_stream(void)
{
  native_reader = 0;
  clear_prefix();
  memset(&active_sps, 0, sizeof active_sps);
  active_has_pps = 0;
  frames_in = 0;
}

static int sps_dimensions_ok(const h264_sps *s)
{
  return s->width == FULL_W && (s->height == FULL_H || s->height == STOCK_H);
}

static int apply_sps(const h264_sps *s)
{
  if (s->width != active_sps.width || s->height != active_sps.height || !carplay_w) {
    if (prefix_has_config) clear_prefix();
    active_has_pps = 0;
    if (carplay_live == CARPLAY_LIVE_ACTIVE) carplay_live = CARPLAY_LIVE_ASKING;
    if (!decoder_start((s->width + 15) & ~15, (s->height + 15) & ~15, 0, 0, s->width, s->height)) {
      diag_fail_dec_open();
      need_sps = 1;
      return 0;
    }
    active_sps = *s;
    carplay_x = FULL_X + (FULL_W - s->width) / 2;
    carplay_y = FULL_Y + (FULL_H - s->height) / 2;
    carplay_h = s->height;
    __sync_synchronize();
    carplay_w = s->width;
    diag_set_size(s->width, s->height);
    diag_reset_intervals();
  }
  need_sps = 0;
  return 1;
}

typedef struct {
  int valid;
  int has_idr;
  int has_vcl;
  int has_pps;
  int has_prefix;
  int has_sps;
  int sps_ok;
  h264_sps size;
} ring_rec_info;

typedef struct {
  u32 from;
  u32 len;
  u32 next;
  int transient;
} ring_rec_span;

static void inspect_ring_record(u32 from, u32 n, ring_rec_info *info)
{
  u8 hdr[5];
  u8 sps_buf[256];
  u32 at = 0;
  int nals = 0, bad = 0;
  memset(info, 0, sizeof *info);
  while (at + 5u <= n && nals < MAX_SCAN_NALS) {
    ring_copy_out(hdr, from, at, 5);
    u32 nal_len = ((u32)hdr[0] << 24) | ((u32)hdr[1] << 16) | ((u32)hdr[2] << 8) | hdr[3];
    if (!nal_len || nal_len > n - at - 4u) break;
    if (hdr[4] & 0x80) bad = 1;
    else {
      int type = hdr[4] & 31;
      if (type >= 1 && type <= 5) info->has_vcl = 1;
      if (type == 6 || type == 9) info->has_prefix = 1;
      if (type == 5) info->has_idr = 1;
      if (type == 8) info->has_pps = 1;
      if (type == 7 && !info->has_sps) {
        u32 copy_len = nal_len < sizeof sps_buf ? nal_len : (u32)sizeof sps_buf;
        info->has_sps = 1;
        ring_copy_out(sps_buf, from, at + 4u, copy_len);
        while (copy_len > 0 && !sps_buf[copy_len - 1]) copy_len--;
        info->sps_ok = h264_parse_sps(&info->size, sps_buf, copy_len) && sps_dimensions_ok(&info->size);
      }
    }
    at += 4u + nal_len;
    nals++;
  }
  if (n && at == n) {
    info->valid = !bad;
    return;
  }
  memset(info, 0, sizeof *info);
  if (n <= 4u) return;
  ring_copy_out(hdr, from, 0, 4);
  if (hdr[0] || hdr[1] || (hdr[2] != 1 && (hdr[2] || hdr[3] != 1))) return;
  h264_frame f;
  ring_copy_out(frame_scratch, from, 0, n);
  h264_parse_annexb(&f, frame_scratch, n);
  if (!f.valid) return;
  info->valid = 1;
  info->has_vcl = f.has_vcl;
  info->has_idr = f.has_idr;
  info->has_pps = f.has_pps;
  info->has_prefix = f.has_prefix;
  if (f.sps) {
    info->has_sps = 1;
    info->sps_ok = h264_parse_sps(&info->size, f.sps, f.sps_len) && sps_dimensions_ok(&info->size);
  }
}

static int is_video_record(const volatile u8 *p, u32 len)
{
  if (len != 8) return 1;
  return !p[0] && !p[1] && (p[2] == 1 || (!p[2] && (p[3] == 1 || p[3] == 4)));
}

static int ring_skip_to_key(u32 end, u32 *behind, u32 now)
{
  if (prefix_len || !decoder_room()) return 0;
  if (scan_valid && scan_at == ring_at && scan_end == end) return 0;
  u32 pos = ring_at;
  u32 rem = (end - pos + RING_SIZE) % RING_SIZE;
  if (rem <= 4u) {
    scan_valid = 1;
    scan_at = ring_at;
    scan_end = end;
    return 0;
  }
  ring_rec_span cur_cfg[MAX_SCAN_NALS], best_cfg[MAX_SCAN_NALS], best_key = {0};
  u32 scanned_bytes = 0, best_key_start = 0, best_key_end = 0;
  int cur_cfg_n = 0, best_cfg_n = 0, found = 0;
  int mixed_prefix = 0, prior_n = 0, best_prior_n = 0;
#if IPLAYVIEW_DIAG
  u32 vcl_seen = 0, best_skipped_vcl = 0;
#endif
  h264_sps size = active_sps;
  int have_sps = !need_sps, have_pps = active_has_pps;
  int skipped_inline_sps = 0, skipped_inline_pps = 0;
  for (int recs = 0; recs < MAX_SCAN_RECS && rem > 4u; recs++) {
    if (pos == RING_SIZE) {
      if (end == RING_SIZE) break;
      pos = 0;
    }
    if (pos == end || pos + 4u == end) break;
    u32 n = *(volatile u32 *)(ring_mem->data + pos);
    if (!n || n > RING_SIZE - 8u) break;
    u32 padded = (n + 3u) & ~3u;
    u32 rec_bytes = 4u + padded;
    if (rec_bytes > rem) break;
    u32 from = pos + 4u;
    u32 part = RING_SIZE - from;
    u32 next = n > part ? padded - part : from + padded;
    if (is_video_record(ring_mem->data + (part ? from : 0), n)) {
      ring_rec_info info;
      ring_rec_span span = { from, n, next, 0 };
      inspect_ring_record(from, n, &info);
      if (info.valid) {
        if (info.has_sps) {
          if (!info.sps_ok) return 0;
          if (info.size.width != size.width || info.size.height != size.height) {
            if (cur_cfg_n) return 0;
            have_pps = 0;
            size = info.size;
          }
          have_sps = 1;
          skipped_inline_sps = 0;
        }
        if (info.has_pps) {
          have_pps = 1;
          skipped_inline_pps = 0;
        }
        if (!info.has_vcl) {
          if (info.has_sps || info.has_pps || info.has_prefix) {
            if (cur_cfg_n == MAX_SCAN_NALS) break;
            span.transient = !info.has_sps && !info.has_pps;
            if (info.has_prefix && !span.transient) mixed_prefix = 1;
            cur_cfg[cur_cfg_n++] = span;
          }
        } else {
          if (info.has_idr && have_sps && have_pps && !skipped_inline_sps && !skipped_inline_pps) {
            best_key = span;
            best_key_start = scanned_bytes;
            best_key_end = scanned_bytes + rec_bytes;
            best_prior_n = prior_n;
            best_cfg_n = cur_cfg_n;
            for (int i = 0; i < best_cfg_n; i++) best_cfg[i] = cur_cfg[i];
#if IPLAYVIEW_DIAG
            best_skipped_vcl = vcl_seen;
#endif
            found = 1;
          }
#if IPLAYVIEW_DIAG
          vcl_seen++;
#endif
          if (mixed_prefix) break;
          int keep = 0;
          for (int i = 0; i < cur_cfg_n; i++)
            if (!cur_cfg[i].transient) cur_cfg[keep++] = cur_cfg[i];
          prior_n = cur_cfg_n = keep;
          if (info.has_sps) skipped_inline_sps = 1;
          if (info.has_pps) skipped_inline_pps = 1;
        }
      }
    }
    pos = next;
    rem -= rec_bytes;
    scanned_bytes += rec_bytes;
  }
  if (!found) {
    scan_valid = 1;
    scan_at = ring_at;
    scan_end = end;
    return 0;
  }

  u32 cfg_len = 0, prior_len = 0;
  int have_cfg_sps = 0, have_cfg_pps = 0;
  h264_sps cfg_sps, key_sps;
  memset(&cfg_sps, 0, sizeof cfg_sps);
  memset(&key_sps, 0, sizeof key_sps);
  for (int i = 0; i < best_cfg_n; i++) {
    h264_frame cf;
    if (best_cfg[i].len > sizeof prefix - cfg_len) return 0;
    ring_copy_out(frame_scratch, best_cfg[i].from, 0, best_cfg[i].len);
    if (!h264_parse_avcc(&cf, frame_scratch, best_cfg[i].len)) h264_parse_annexb(&cf, frame_scratch, best_cfg[i].len);
    if (!cf.valid || cf.has_vcl) return 0;
    if (cf.sps) {
      if (!h264_parse_sps(&cfg_sps, cf.sps, cf.sps_len) || !sps_dimensions_ok(&cfg_sps)) return 0;
      have_cfg_sps = 1;
    }
    if (cf.has_pps) have_cfg_pps = 1;
    sys_copy(prefix + cfg_len, frame_scratch, best_cfg[i].len);
    cfg_len += best_cfg[i].len;
    if (i < best_prior_n) prior_len = cfg_len;
  }

  ring_copy_out(frame_scratch, best_key.from, 0, best_key.len);
  if ((ring_mem->put - ring_at + RING_SIZE) % RING_SIZE < *behind) {
    ring_at = ring_mem->put;
    cover_bytes = 0;
    cover_mark_ts = 0;
    ring_lost = 1;
    scan_valid = 0;
    diag_fail_ring_lost();
    return 0;
  }
#if IPLAYVIEW_DIAG
  u64 arrive_t = diag_now();
#endif
  h264_frame kf;
  if (!h264_parse_avcc(&kf, frame_scratch, best_key.len)) h264_parse_annexb(&kf, frame_scratch, best_key.len);
  if (!kf.valid || !kf.has_idr) return 0;
  if (kf.sps) {
    if (!h264_parse_sps(&key_sps, kf.sps, kf.sps_len) || !sps_dimensions_ok(&key_sps)) return 0;
    if (!apply_sps(&key_sps)) return 0;
  } else if (have_cfg_sps) {
    if (!apply_sps(&cfg_sps)) return 0;
  } else if (need_sps) {
    return 0;
  }
  if (have_cfg_pps || kf.has_pps) active_has_pps = 1;

  int has_config = have_cfg_sps || have_cfg_pps || kf.sps || kf.has_pps;
  u32 frame_ts = now;
  if (cover_bytes) {
    if (best_key_start < cover_bytes) frame_ts = cover_mark_ts;
    cover_bytes = best_key_end >= cover_bytes ? 0 : cover_bytes - best_key_end;
  }
  *behind = (ring_mem->put - best_key.next + RING_SIZE) % RING_SIZE;
  ring_at = best_key.next;
  scan_valid = 0;
  frames_in++;
  if (cfg_len) sys_copy(frame_scratch - cfg_len, prefix, cfg_len);
#if IPLAYVIEW_DIAG
  diag_on_frame_arrive(arrive_t, best_skipped_vcl);
  decoder_push_at(frame_scratch - cfg_len, cfg_len + best_key.len, frame_ts, 1, has_config, prior_len, arrive_t);
#else
  decoder_push(frame_scratch - cfg_len, cfg_len + best_key.len, frame_ts, 1, has_config, prior_len);
#endif
  return 1;
}

static void dispatch_frame(u32 len, u32 now)
{
#if IPLAYVIEW_DIAG
  u64 arrive_t = diag_now();
#endif
  h264_frame f;
  if (!h264_parse_avcc(&f, frame_scratch, len)) h264_parse_annexb(&f, frame_scratch, len);
  if (!f.valid) {
    diag_fail_ring_invalid();
    return;
  }
  frames_in++;
#if IPLAYVIEW_DIAG
  if (f.has_vcl) diag_on_frame_arrive(arrive_t, 0);
#endif
  if (f.sps) {
    h264_sps s;
    if (!h264_parse_sps(&s, f.sps, f.sps_len) || !sps_dimensions_ok(&s)) {
      diag_fail_ring_invalid();
      need_sps = ring_lost = 1;
      return;
    }
    if (!apply_sps(&s)) return;
  }
  if (f.has_pps) active_has_pps = 1;
  int has_config = f.sps || f.has_pps;
  if (!f.has_vcl) {
    if (!has_config && !f.has_prefix) return;
    if (len > sizeof prefix - prefix_len) {
      if (!has_config) return;
      clear_prefix();
      if (len > sizeof prefix) return;
    }
    sys_copy(prefix + prefix_len, frame_scratch, len);
    prefix_len += len;
    prefix_has_config |= has_config;
    return;
  }
  if (!need_sps) {
    if (prefix_len) sys_copy(frame_scratch - prefix_len, prefix, prefix_len);
#if IPLAYVIEW_DIAG
    decoder_push_at(frame_scratch - prefix_len, prefix_len + len, now, f.has_idr, has_config || prefix_has_config, 0, arrive_t);
#else
    decoder_push(frame_scratch - prefix_len, prefix_len + len, now, f.has_idr, has_config || prefix_has_config, 0);
#endif
  } else {
    diag_skip_wait_sps();
  }
  clear_prefix();
}

void ring_pump(u32 now)
{
  u32 cur_put = ring_mem->put;
  if (cur_put > RING_SIZE || (cur_put & 3)) {
    ring_lost = 1;
    return;
  }
  u32 end = ring_seen;
  u32 behind = (cur_put - ring_at + RING_SIZE) % RING_SIZE;
  ring_seen = cur_put;
  if (__atomic_load_n(&guard_valid, __ATOMIC_ACQUIRE) &&
      __atomic_load_n(&guard_put, __ATOMIC_ACQUIRE) == cur_put) {
    end = cur_put;
  }
  __sync_synchronize();
  if (behind < ring_behind) {
    ring_at = ring_seen;
    ring_behind = 0;
    cover_bytes = 0;
    cover_mark_ts = 0;
    scan_valid = 0;
    ring_lost = 1;
    diag_fail_ring_lost();
    return;
  }
  if (ring_mem->got != got_prev || !ring_mem->used) {
    got_prev = ring_mem->got;
    got_moved_at = now;
    if (first_seen_at) stream_begun = 1;
  }
  if (!stream_begun) {
    ring_behind = behind;
    if (behind && !first_seen_at) {
      first_seen_at = now;
      got_moved_at = now;
    }
    if (!first_seen_at || now - first_seen_at < 2000) return;
    stream_begun = 1;
  }
  for (;;) {
    while (decoder_room() > 1) {
      if (ring_at == RING_SIZE && end != RING_SIZE) ring_at = 0;
      if (ring_at == end || ring_at + 4 == end) break;
      u32 n = *(volatile u32 *)(ring_mem->data + ring_at);
      u32 from = ring_at + 4;
      u32 part = RING_SIZE - from;
      if (!n || n > RING_SIZE - 8 || (native_reader && 4u + ((n + 3u) & ~3u) > (end + RING_SIZE - ring_at) % RING_SIZE)) {
        ring_at = ring_seen;
        cover_bytes = 0;
        cover_mark_ts = 0;
        ring_lost = 1;
        diag_fail_ring_lost();
        break;
      }
      if (n < part) part = n;
      if (part) sys_copy(frame_scratch, (const void *)(ring_mem->data + from), part);
      if (part < n) sys_copy(frame_scratch + part, (const void *)ring_mem->data, n - part);
      u32 padded = (n + 3u) & ~3u;
      u32 next = part < n ? padded - part : from + padded;
      if ((ring_mem->put - ring_at + RING_SIZE) % RING_SIZE < behind) {
        ring_at = ring_mem->put;
        cover_bytes = 0;
        cover_mark_ts = 0;
        ring_lost = 1;
        diag_fail_ring_lost();
        break;
      }
      behind = (ring_mem->put - next + RING_SIZE) % RING_SIZE;
      ring_at = next;
      scan_valid = 0;
      u32 rec_bytes = 4u + padded;
      u32 frame_ts = now;
      if (cover_bytes) {
        frame_ts = cover_mark_ts;
        cover_bytes = rec_bytes >= cover_bytes ? 0 : cover_bytes - rec_bytes;
      }
      if (is_video_record(frame_scratch, n)) dispatch_frame(n, frame_ts);
    }
    if (ring_lost || decoder_room() > 1) break;
    if (!ring_skip_to_key(end, &behind, now)) break;
  }
  ring_behind = (ring_mem->put - ring_at + RING_SIZE) % RING_SIZE;
  if ((!native_reader || (dipo_taken && carplay_is_showing() && carplay_h == FULL_H && !need_sps && !ring_lost)) &&
      ring_mem->used > RING_SIZE / 2 && now - got_moved_at > 1000 &&
      ring_behind < RING_SIZE / 4 && dipo_wait_mutex(ring_mutex, 20)) {
    ring_mem->got = ring_mem->put;
    ring_mem->used = 0;
    SetEvent(ring_event);
    ReleaseMutex(ring_mutex);
    got_moved_at = now;
  }
}
