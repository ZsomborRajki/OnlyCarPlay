#include "dipo.h"

typedef struct {
  u32 finger, time, down, x, y;
} touch_sample;

enum { PRESS_LEAD_MS = 32, PRESS_WAIT_MS = 400, PRESS_RETRY_MS = 4, PRESS_GRACE_MS = 12,
       PRESS_JITTER = 2, PRESS_RADIUS = 24 };

typedef struct {
  u32 at, point, picture;
} touch_press;

static touch_press presses[2];
static u32 press_seq;
static u32 overlay_closed_at;
static u32 overlay_closed_seq;
static u32 overlay_closed_gen;
static HANDLE ev_touch;
static const volatile int *g_ending;
static const volatile u32 *g_live_since;
static int (*notify_touch)(BYTE, const u32 *, u32);

static u32 load_seq(void)
{
  return __atomic_load_n(&press_seq, __ATOMIC_ACQUIRE);
}

static int (*resolve_notify(void))(BYTE, const u32 *, u32)
{
  static u32 ipi_buf[512];
  static HANDLE ipi;
  if (!ipi) ipi = sys_load_dll("IPILib.dll");
  void *(*get_inst)(void) = sys_sym(ipi, "?GetInstance@IPI_ExternalInterface@@KAPAV1@XZ");
  void (*ctor)(void *) = sys_sym(ipi, "??_FIPI_ExternalInterface@@QAAXXZ");
  int (*notify)(BYTE, const u32 *, u32) = sys_sym(ipi, "?NotifyTouchEvent@IPI_DiPO@@SA?AW4IPI_RESULT@@EPAKK@Z");
  if (!get_inst || !ctor || !notify) return 0;
  if (!get_inst()) ctor(ipi_buf);
  return get_inst() ? notify : 0;
}

int touch_prepare(void)
{
  if (__atomic_load_n(&notify_touch, __ATOMIC_ACQUIRE)) return 1;
  int (*notify)(BYTE, const u32 *, u32) = resolve_notify();
  if (!notify) return 0;
  __atomic_store_n(&notify_touch, notify, __ATOMIC_RELEASE);
  return 1;
}

static u32 expand_time16(u32 t16, u32 now)
{
  now += 1000;
  return now - (u16)(now - t16);
}

static void update_history(touch_sample *hist, const touch_sample *samples, int n, int retained, u32 now)
{
  int i = 0;
  while (i < n && i < retained && samples[i].time == (u16)hist[i].time &&
         samples[i].finger == hist[i].finger && samples[i].down == hist[i].down &&
         samples[i].x == hist[i].x && samples[i].y == hist[i].y) i++;
  for (; i < n; i++) {
    hist[i] = samples[i];
    hist[i].time = expand_time16(samples[i].time, now);
  }
}

static int abs_diff(u32 a, u32 b)
{
  int d = (int)(a - b);
  return d < 0 ? -d : d;
}

static int press_distance(u32 point, const touch_sample *sample, int *exact)
{
  if (point == 1) return 0;
  u32 x = (point >> 16) - 1, y = point & 0xffff;
  if (x >= (u32)carplay_w || y >= (u32)carplay_h) return -1;
  int dx = abs_diff(sample->x, carplay_x + x), dy = abs_diff(sample->y, carplay_y + y);
  if (dx > PRESS_RADIUS || dy > PRESS_RADIUS) return -1;
  *exact = dx == 0 && dy == 0;
  if (dx <= PRESS_JITTER && dy <= PRESS_JITTER) return 0;
  return dx * dx + dy * dy;
}

typedef struct {
  u32 fingers[64];
  int count;
} touch_prefix;

static int prefix_index(const touch_prefix *prefix, u32 finger)
{
  int i = 0;
  while (i < prefix->count && prefix->fingers[i] != finger) i++;
  return i;
}

static void evict_samples(touch_prefix *prefix, const touch_sample *hist, int n, u32 named)
{
  for (int i = 0; i < n; i++) {
    int index = prefix_index(prefix, hist[i].finger);
    if (hist[i].down && hist[i].finger != named) {
      if (index == prefix->count && index < 64) prefix->fingers[prefix->count++] = hist[i].finger;
    } else if (index < prefix->count) {
      prefix->fingers[index] = prefix->fingers[--prefix->count];
    }
  }
}

static int find_gesture(const touch_sample *hist, int n, const touch_prefix *prefix,
                        u32 now, u32 before, u32 picture, u32 seq, int pressed)
{
  const touch_press *press = &presses[seq & 1];
  u32 at = __atomic_load_n(&press->at, __ATOMIC_RELAXED);
  u32 point = __atomic_load_n(&press->point, __ATOMIC_RELAXED);
  if (pressed && __atomic_load_n(&press->picture, __ATOMIC_RELAXED) != picture) return -1;
  int best = -1, distance = 0;
  for (int end = n, from; end > 0; end = from) {
    from = end - 1;
    u32 finger = hist[from].finger;
    while (from && hist[from - 1].finger == finger && hist[from - 1].down) from--;
    const touch_sample *first = &hist[from], *last = &hist[end - 1];
    if ((before && (int)(first->time - before) <= 0) || (int)(first->time - picture) < 0 ||
        (int)(now - first->time) > 1500) break;
    if (!pressed && finger != hist[n - 1].finger) continue;
    int prev = from - 1;
    while (prev >= 0 && hist[prev].finger != finger) prev--;
    if (prev >= 0 && hist[prev].down) continue;
    if (prev < 0 && prefix_index(prefix, finger) < prefix->count) {
      if (!pressed) return -1;
      continue;
    }
    if (!pressed) return first->down ? from : -1;
    int delta = (int)(first->time - at);
    if (delta < -PRESS_LEAD_MS) break;
    if (delta > PRESS_WAIT_MS || !first->down) continue;
    int exact = 0;
    int d = press_distance(point, first, &exact);
    if (d < 0 || (best >= 0 && d >= distance)) continue;
    int i = end;
    for (; i < n; i++) {
      if (hist[i].finger != finger) continue;
      if (!last->down) break;
      last = &hist[i];
    }
    if (i < n || (last->down && delta < 0 && last != &hist[n - 1])) continue;
    best = from;
    distance = d;
    if (point != 1 && d == 0 && (delta >= 0 || (exact && last->down))) return best;
  }
  return (int)(now - at) < PRESS_GRACE_MS ? -1 : best;
}

enum { DISPATCH_RETRY = -1, DISPATCH_REJECT, DISPATCH_READY };

static int check_dispatch(u32 input, u32 thread, u32 session)
{
  u32 value;
  if (session != 3 && session != 4) return DISPATCH_REJECT;
  if (!carplay_is_showing() || carplay_overlay || gl_view_state <= 0) return DISPATCH_REJECT;
  if (!dipo_read(DIPO_SESSION, &value, 4)) return DISPATCH_RETRY;
  if (value != session) return DISPATCH_REJECT;
  if (!dipo_read(DIPO_INPUT, &value, 4)) return DISPATCH_RETRY;
  if (value != input) return DISPATCH_REJECT;
  if (!dipo_read(input + 8, &value, 4)) return DISPATCH_RETRY;
  if (value != thread) return DISPATCH_REJECT;
  if (!dipo_read(DIPO_STATUS, &value, 4)) return DISPATCH_RETRY;
  return dipo_status_available(value) ? DISPATCH_READY : DISPATCH_REJECT;
}

static void touch_wait(u32 handled)
{
  DWORD ms = carplay_live != CARPLAY_LIVE_ACTIVE ? 200u : (handled != load_seq() ? PRESS_RETRY_MS : 16u);
  if (ev_touch) WaitForSingleObject(ev_touch, ms);
  else Sleep(ms);
}

static DWORD touch_worker(void *unused)
{
  static touch_sample hist[64], samples[64];
  int retained = 0;
  touch_prefix prefix = { 0 };
  u32 retained_offset = 0, history_input = 0, history_session = 0;
  int waits = 0;
  u32 seen = 0, handled = 0, before = 0, last_sent = 0, picture = 0, overlay_gen = 0;
  (void)unused;
  sys_touch_stack(4);
  for (; !*g_ending; touch_wait(handled)) {
    u32 hdr[5] = { 0 }, now = GetTickCount();
    int (*notify)(BYTE, const u32 *, u32) = __atomic_load_n(&notify_touch, __ATOMIC_ACQUIRE);
    int overlay = __atomic_load_n(&carplay_overlay, __ATOMIC_ACQUIRE);
    if (carplay_link == CARPLAY_LINK_READY && dipo_st.session <= 1) {
      prefix.count = 0;
      retained = 0;
    }
    if (!carplay_is_showing() || gl_view_state <= 0 || !notify) {
      waits = 0;
      handled = load_seq();
      continue;
    }
    u32 cur_gen = __atomic_load_n(&overlay_closed_gen, __ATOMIC_ACQUIRE);
    if (!overlay && overlay_gen != cur_gen) {
      u32 closed_at = __atomic_load_n(&overlay_closed_at, __ATOMIC_RELAXED);
      u32 closed_seq = __atomic_load_n(&overlay_closed_seq, __ATOMIC_RELAXED);
      overlay_gen = cur_gen;
      before = closed_at;
      last_sent = closed_at;
      waits = 0;
      handled = closed_seq;
    }
    u32 seq = load_seq();
    if (picture != *g_live_since) {
      picture = *g_live_since;
      waits = 0;
      before = picture - 1;
    }
    if (seen != seq) {
      seen = seq;
      waits = 0;
    }
    int pressed = handled != seq;
    u32 input = dipo_st.input, session = dipo_st.session;
    u32 thread = input ? dipo_u32(input + 8) : 0;
    int have_hdr, retries = 0;
  retry_history:
    have_hdr = thread && dipo_read(thread + 0x100, hdr, sizeof hdr);
    if (have_hdr && (input != history_input || session != history_session)) {
      history_input = input;
      history_session = session;
      prefix.count = 0;
      retained = 0;
    }
    if (have_hdr && retained && (hdr[0] || hdr[3] == hdr[2])) {
      evict_samples(&prefix, hist, retained, hdr[0]);
      retained = 0;
    }
    u32 start = hdr[2], end = hdr[3], limit = hdr[4];
    int n = 0;
    if (have_hdr && !hdr[0] && start && !(start & 3) && start < end && end <= limit &&
        (end - start) % sizeof(touch_sample) == 0 && (limit - start) % sizeof(touch_sample) == 0) {
      u32 bytes = end - start;
      if (bytes > sizeof hist) bytes = sizeof hist;
      u32 base = end - bytes, offset = base - start;
      if (dipo_read(base, samples, bytes)) {
        n = (int)(bytes / sizeof(touch_sample));
        now = GetTickCount();
        if (offset < retained_offset || n < retained) {
          evict_samples(&prefix, hist, retained, 0);
          retained = 0;
        } else if (offset > retained_offset) {
          int skipped = (int)((offset - retained_offset) / sizeof(touch_sample));
          if (skipped > retained) skipped = retained;
          evict_samples(&prefix, hist, skipped, 0);
          retained -= skipped;
          for (int i = 0; i < retained; i++) hist[i] = hist[i + skipped];
        }
        update_history(hist, samples, n, retained, now);
        retained_offset = offset;
        retained = n;
      }
    }
    if (overlay) {
      handled = seq;
      waits = 0;
      continue;
    }
    int from = find_gesture(hist, n, &prefix, now, before, picture, seq, pressed);
    if (from == 0 && end - start > sizeof hist) from = -1;
    int swipe = 0;
    if (from >= 0 && !pressed && now - last_sent > 100) {
      const touch_sample *f = &hist[from];
      int in_pill = f->x >= (u32)(FULL_X + (FULL_W - 124) / 2) &&
                    f->x < (u32)(FULL_X + (FULL_W + 124) / 2) &&
                    f->y >= (u32)FULL_Y && f->y < (u32)(FULL_Y + 52);
      if (!in_pill) {
        for (int i = from + 1; i < n; i++) {
          if (hist[i].finger == f->finger && hist[i].down && abs_diff(hist[i].x, f->x) + abs_diff(hist[i].y, f->y) > 24) swipe = 1;
        }
        if (from && !f[-1].down && f[-1].x == (u32)carplay_x && f[-1].y == (u32)carplay_y &&
            f->time - f[-1].time < 60) {
          swipe = 0;
        }
      }
    }
    if (from < 0 || (!pressed && !swipe)) {
      if (pressed && ++waits > PRESS_WAIT_MS / PRESS_RETRY_MS) {
        handled = seq;
        waits = 0;
      }
      continue;
    }
    int dispatch = check_dispatch(input, thread, session);
    if (picture != *g_live_since || carplay_overlay) dispatch = DISPATCH_REJECT;
    if (load_seq() != seq || overlay_gen != __atomic_load_n(&overlay_closed_gen, __ATOMIC_ACQUIRE)) continue;
    if (dispatch == DISPATCH_RETRY && retries++ < 2) {
      Sleep(PRESS_RETRY_MS);
      goto retry_history;
    }
    before = hist[n - 1].time;
    last_sent = now;
    handled = seq;
    waits = 0;
    if (dispatch != DISPATCH_READY) continue;
    evict_samples(&prefix, hist, n, hist[from].finger);
    retained = 0;
    notify(1, &hist[from].finger, (u16)hist[from].time);
  }
  return 0;
}

int touch_start(const volatile int *ending_flag, const volatile u32 *live_since_ptr)
{
  g_ending = ending_flag;
  g_live_since = live_since_ptr;
  if (!ev_touch) ev_touch = CreateEventW(0, 0, 0, 0);
  return sys_spawn_thread(touch_worker, 0, 0, 249);
}

void touch_on_press(u32 point)
{
  if (!carplay_is_showing() || carplay_overlay || gl_view_state <= 0) return;
  u32 seq = load_seq() + 1;
  touch_press *press = &presses[seq & 1];
  __atomic_store_n(&press->at, GetTickCount(), __ATOMIC_RELAXED);
  __atomic_store_n(&press->point, point, __ATOMIC_RELAXED);
  __atomic_store_n(&press->picture, *g_live_since, __ATOMIC_RELAXED);
  __atomic_store_n(&press_seq, seq, __ATOMIC_RELEASE);
  if (ev_touch) SetEvent(ev_touch);
}

void touch_on_overlay_closed(void)
{
  u32 now = GetTickCount();
  u32 seq = __atomic_load_n(&press_seq, __ATOMIC_RELAXED);
  __atomic_store_n(&overlay_closed_at, now, __ATOMIC_RELAXED);
  __atomic_store_n(&overlay_closed_seq, seq, __ATOMIC_RELAXED);
  __atomic_add_fetch(&overlay_closed_gen, 1, __ATOMIC_RELEASE);
}
