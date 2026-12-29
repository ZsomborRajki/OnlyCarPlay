#include "dipo.h"
#include "h264.h"

#define RING_SIZE 0x70800u

enum { PLAYER_ALL, PLAYER_FIRST, PLAYER_NONE };

typedef struct {
  u32 magic, put, got, used, readers, stop;
  u8 data[RING_SIZE];
} dipo_ring;

static volatile dipo_ring *ring_mem;
static HANDLE ring_mutex, ring_event, ev_ring;
static u8 *frame_scratch;
static volatile int player_policy;
static const volatile u32 *guard_used;
static u32 guard_put;
static int guard_valid;

static u32 ring_at, ring_seen, ring_behind;
static u32 cover_bytes, cover_mark_ts;
static u32 first_seen_at, got_prev, got_moved_at;
static int stream_begun, need_sps, ring_lost;
static u32 frames_in;
static h264_sps active_sps;

static int first_is_large(void)
{
  u8 hdr[64];
  h264_sps s;
  for (u32 i = 0; i < sizeof hdr; i++) hdr[i] = ring_mem->data[(ring_mem->got + 16 + i) % RING_SIZE];
  u32 n = ((u32)hdr[0] << 24) | ((u32)hdr[1] << 16) | ((u32)hdr[2] << 8) | hdr[3];
  return h264_parse_sps(&s, hdr + 4, n < 60 ? n : 60) && (s.width > STOCK_W || s.height > STOCK_H);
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
        player_policy = (!ring_mem->stop && first_is_large()) ? PLAYER_NONE : PLAYER_ALL;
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
    u8 *buf = (m && e) ? ihu_alloc(RING_SIZE) : 0;
    if (!buf) {
      if (m) CloseHandle(m);
      if (e) CloseHandle(e);
      UnmapViewOfFile((const void *)r);
      CloseHandle(map_h);
      return 0;
    }
    ring_mutex = m;
    ring_event = e;
    frame_scratch = buf;
    ring_mem = r;
  }
  if (!guard_used && sys_spawn_thread(guard_thread, 0, 0, 100)) guard_used = &ring_mem->used;
  if (!guard_used) return 0;
  if (!dipo_st.stream) player_policy = PLAYER_FIRST;
  ring_at = ring_seen = ring_mem->put;
  __atomic_store_n(&guard_valid, 0, __ATOMIC_RELEASE);
  ring_behind = 0;
  cover_bytes = 0;
  cover_mark_ts = 0;
  got_prev = ring_mem->got;
  got_moved_at = GetTickCount();
  stream_begun = 0;
  first_seen_at = 0;
  need_sps = 1;
  ring_lost = 0;
  return 1;
}

int ring_is_open(void) { return ring_mem != 0; }
void ring_set_all_policy(void) { player_policy = PLAYER_ALL; }
int ring_needs_sps(void) { return need_sps; }
int ring_was_lost(void) { return ring_lost; }
u32 ring_frames_in(void) { return frames_in; }

void ring_mark_fresh_key(void)
{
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
  if (active && guard_used && !stream && (player_policy == PLAYER_ALL || !*guard_used)) {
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
  need_sps = 1;
  ring_lost = 0;
}

void ring_reset_stream(void)
{
  memset(&active_sps, 0, sizeof active_sps);
  frames_in = 0;
}

static void dispatch_frame(u32 len, u32 now)
{
  h264_frame f;
  if (!h264_parse_avcc(&f, frame_scratch, len)) h264_parse_annexb(&f, frame_scratch, len);
  if (!f.valid) return;
  frames_in++;
  if (f.sps) {
    h264_sps s;
    if (!h264_parse_sps(&s, f.sps, f.sps_len) || s.width != FULL_W || (s.height != FULL_H && s.height != STOCK_H)) {
      need_sps = ring_lost = 1;
      return;
    }
    if (s.width != active_sps.width || s.height != active_sps.height || !carplay_w) {
      active_sps = s;
      if (carplay_live == CARPLAY_LIVE_ACTIVE) carplay_live = CARPLAY_LIVE_ASKING;
      decoder_start((s.width + 15) & ~15, (s.height + 15) & ~15, 0, 0, s.width, s.height);
      carplay_x = FULL_X + (FULL_W - s.width) / 2;
      carplay_y = FULL_Y + (FULL_H - s.height) / 2;
      carplay_h = s.height;
      __sync_synchronize();
      carplay_w = s.width;
    }
    need_sps = 0;
  }
  if (need_sps) return;
  int kind = !f.has_vcl ? 1 : (f.sps && f.has_idr) ? 2 : 0;
  decoder_push(frame_scratch, len, now, kind);
}

void ring_pump(u32 now)
{
  u32 cur_put = ring_mem->put;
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
    ring_lost = 1;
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
  while (decoder_room() > 1) {
    if (ring_at == RING_SIZE && end != RING_SIZE) ring_at = 0;
    if (ring_at == end || ring_at + 4 == end) break;
    u32 n = *(volatile u32 *)(ring_mem->data + ring_at);
    u32 from = ring_at + 4;
    u32 part = RING_SIZE - from;
    if (!n || n > RING_SIZE - 8) {
      ring_at = ring_seen;
      cover_bytes = 0;
      cover_mark_ts = 0;
      ring_lost = 1;
      break;
    }
    if (n < part) part = n;
    sys_copy(frame_scratch, (const void *)(ring_mem->data + from), part);
    if (part < n) sys_copy(frame_scratch + part, (const void *)ring_mem->data, n - part);
    u32 padded = (n + 3u) & ~3u;
    u32 next = part < n ? padded - part : from + padded;
    if ((ring_mem->put - ring_at + RING_SIZE) % RING_SIZE < behind) {
      ring_at = ring_mem->put;
      cover_bytes = 0;
      cover_mark_ts = 0;
      ring_lost = 1;
      break;
    }
    behind = (ring_mem->put - next + RING_SIZE) % RING_SIZE;
    ring_at = next;
    u32 rec_bytes = 4u + padded;
    u32 frame_ts = now;
    if (cover_bytes) {
      frame_ts = cover_mark_ts;
      cover_bytes = rec_bytes >= cover_bytes ? 0 : cover_bytes - rec_bytes;
    }
    if (n != 8) dispatch_frame(n, frame_ts);
  }
  ring_behind = (ring_mem->put - ring_at + RING_SIZE) % RING_SIZE;
  if (ring_mem->used > RING_SIZE / 2 && now - got_moved_at > 1000 && ring_behind < RING_SIZE / 4 && dipo_wait_mutex(ring_mutex, 20)) {
    ring_mem->got = ring_mem->put;
    ring_mem->used = 0;
    SetEvent(ring_event);
    ReleaseMutex(ring_mutex);
    got_moved_at = now;
  }
}
