#include "dipo.h"
#include "pinch.h"
#include "pinch_live.h"

enum { PRESS_LEAD_MS = 32, PRESS_WAIT_MS = 400, PRESS_RETRY_MS = 4, PRESS_GRACE_MS = 12,
       PRESS_JITTER = 2, PRESS_RADIUS = 24 };

typedef struct {
  u32 at, point, picture;
} touch_press;

static touch_press presses[2];
static u32 press_seq;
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

static int same_sample(const touch_sample *a, const touch_sample *b)
{
  return (u16)a->time == (u16)b->time && a->finger == b->finger && a->down == b->down &&
         a->x == b->x && a->y == b->y;
}

static void update_history(touch_sample *hist, const touch_sample *samples, int n, int retained, u32 now)
{
  int i = 0;
  while (i < n && i < retained && same_sample(&samples[i], &hist[i])) i++;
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
  u32 fingers[64], times[64];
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
      if (index == 64) continue;
      if (index == prefix->count) prefix->fingers[prefix->count++] = hist[i].finger;
      prefix->times[index] = hist[i].time;
    } else if (index < prefix->count) {
      prefix->fingers[index] = prefix->fingers[--prefix->count];
      prefix->times[index] = prefix->times[prefix->count];
    }
  }
}

static int continues(u32 previous, u32 time, u32 picture, int paired_press)
{
  return !paired_press || ((int)(previous - picture) >= 0 && time - previous < CONTACT_MS);
}

static int already_down(const touch_sample *hist, int at, const touch_prefix *prefix, u32 picture, int paired_press)
{
  const touch_sample *sample = &hist[at];
  for (int i = at - 1; i >= 0; i--) {
    if (hist[i].finger == sample->finger)
      return hist[i].down && continues(hist[i].time, sample->time, picture, paired_press);
  }
  int index = prefix_index(prefix, sample->finger);
  return index < prefix->count && continues(prefix->times[index], sample->time, picture, paired_press);
}

static int in_picture(const touch_sample *sample)
{
  return sample->x - carplay_x <= (u32)carplay_w && sample->y - carplay_y <= (u32)carplay_h;
}

static int moved(const touch_sample *hist, int at, int n, int paired)
{
  const touch_sample *first = &hist[at];
  if (paired && (!first->finger || !in_picture(first))) return 0;
  for (int i = at + 1; i < n; i++) {
    if (hist[i].finger != first->finger) continue;
    if (paired && (!hist[i].down || !in_picture(&hist[i]))) break;
    if (hist[i].down && abs_diff(hist[i].x, first->x) + abs_diff(hist[i].y, first->y) > 24) return 1;
  }
  return 0;
}

static int find_gesture(const touch_sample *hist, int n, const touch_prefix *prefix,
                        u32 now, u32 before, u32 picture, u32 seq, int pressed, int paired)
{
  const touch_press *press = &presses[seq & 1];
  u32 at = __atomic_load_n(&press->at, __ATOMIC_RELAXED);
  u32 point = __atomic_load_n(&press->point, __ATOMIC_RELAXED);
  if (pressed && __atomic_load_n(&press->picture, __ATOMIC_RELAXED) != picture) return -1;
  int paired_press = paired && pressed;
  int best = -1, distance = 0;
  for (int end = n, from; end > 0; end = from) {
    from = end - 1;
    u32 finger = hist[from].finger;
    while (from && hist[from - 1].finger == finger && hist[from - 1].down) {
      if (!continues(hist[from - 1].time, hist[from].time, picture, paired_press)) break;
      from--;
    }
    const touch_sample *first = &hist[from], *last = &hist[end - 1];
    if ((before && (int)(first->time - before) <= 0) || (int)(first->time - picture) < 0 ||
        (int)(now - first->time) > 1500) break;
    if (!pressed && finger != hist[n - 1].finger) continue;
    if (already_down(hist, from, prefix, picture, paired_press)) continue;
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
    if (i < n || (!paired && last->down && delta < 0 && last != &hist[n - 1])) continue;
    best = from;
    distance = d;
    if (point != 1 && d == 0 && (delta >= 0 || (exact && last->down))) return best;
  }
  return (int)(now - at) < PRESS_GRACE_MS ? -1 : best;
}

enum { DISPATCH_RETRY = -1, DISPATCH_REJECT, DISPATCH_READY };

static int check_dispatch(u32 input, u32 thread, u32 session, int paired)
{
  u32 value;
  if (session != 3 && session != 4) return DISPATCH_REJECT;
  if (!carplay_touch_ready()) return DISPATCH_REJECT;
  if (!dipo_read(DIPO_SESSION, &value, 4)) return DISPATCH_RETRY;
  if (value != session) return DISPATCH_REJECT;
  if (!dipo_read(DIPO_INPUT, &value, 4)) return DISPATCH_RETRY;
  if (value != input) return DISPATCH_REJECT;
  if (!dipo_read(input + 8, &value, 4)) return DISPATCH_RETRY;
  if (value != thread) return DISPATCH_REJECT;
  if (paired) {
    u32 screen;
    if (!dipo_read(DIPO_SCREEN, &screen, 4)) return DISPATCH_RETRY;
    if (!screen || screen != dipo_st.screen) return DISPATCH_REJECT;
    if (!dipo_read(screen + 0x1C, &value, 4)) return DISPATCH_RETRY;
    if (value != OWNER_PHONE) return DISPATCH_REJECT;
    if (!dipo_read(input + 0x38, &value, 4)) return DISPATCH_RETRY;
    if (value != 1) return DISPATCH_REJECT;
  }
  if (!dipo_read(DIPO_STATUS, &value, 4)) return DISPATCH_RETRY;
  return dipo_status_available(value) ? DISPATCH_READY : DISPATCH_REJECT;
}

static void touch_wait(u32 handled)
{
  DWORD ms = carplay_live != CARPLAY_LIVE_ACTIVE ? 200u : (handled != load_seq() ? PRESS_RETRY_MS : 16u);
  if (ev_touch) WaitForSingleObject(ev_touch, ms);
  else Sleep(ms);
}

static int after_sample(const touch_sample *hist, int n, const touch_sample *tail)
{
  for (int i = n - 1; i >= 0; i--) {
    if ((int)(hist[i].time - tail->time) < 0 || (hist[i].time == tail->time && same_sample(&hist[i], tail)))
      return i + 1;
  }
  return 0;
}

static DWORD touch_worker(void *unused)
{
  static touch_sample hist[64], samples[64];
  int retained = 0;
  touch_prefix prefix = { 0 };
  u32 retained_offset = 0, history_input = 0, history_session = 0, history_thread = 0;
  touch_sample tail = { 0 };
  u32 tracking = 0;
  int waits = 0;
  u32 seen = 0, handled = 0, before = 0, last_sent = 0, picture = 0;
  (void)unused;
  sys_touch_stack(4);
  for (; !*g_ending; touch_wait(handled)) {
    u32 hdr[5] = { 0 }, now = GetTickCount();
    u32 token = pinch_connection();
    int (*notify)(BYTE, const u32 *, u32) = __atomic_load_n(&notify_touch, __ATOMIC_ACQUIRE);
    if (carplay_link == CARPLAY_LINK_READY && dipo_st.session <= 1) {
      prefix.count = 0;
      retained = 0;
    }
    if (!carplay_touch_ready() || !notify) {
      if (tracking) {
        tracking = pinch_cancel();
        before = now;
      }
      waits = 0;
      handled = load_seq();
      continue;
    }
    u32 seq = load_seq();
    if (picture != *g_live_since) {
      if (tracking) tracking = pinch_cancel();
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
    if (tracking && (tracking != token || input != history_input || thread != history_thread || session != history_session)) {
      tracking = pinch_cancel();
      before = now;
      handled = seq;
      continue;
    }
    int have_hdr, retries = 0;
  retry_history:
    have_hdr = thread && dipo_read(thread + 0x100, hdr, sizeof hdr);
    if (have_hdr && (input != history_input || session != history_session || thread != history_thread)) {
      history_input = input;
      history_session = session;
      history_thread = thread;
      prefix.count = 0;
      retained = 0;
    }
    if (have_hdr && retained && (hdr[0] || hdr[3] == hdr[2])) {
      evict_samples(&prefix, hist, retained, hdr[0]);
      retained = 0;
    }
    u32 start = hdr[2], end = hdr[3], limit = hdr[4];
    int n = 0;
    if (have_hdr && (token || !hdr[0]) && start && !(start & 3) && start < end && end <= limit &&
        (end - start) % sizeof(touch_sample) == 0 && (limit - start) % sizeof(touch_sample) == 0) {
      u32 bytes = end - start;
      if (bytes > sizeof hist) bytes = sizeof hist;
      u32 base = end - bytes, offset = base - start;
      if (dipo_read(base, samples, bytes)) {
        n = (int)(bytes / sizeof(touch_sample));
        now = GetTickCount();
        if (token) {
          for (int i = 0; i < n; i++) samples[i].down &= 0xff;
        }
        int skipped = 0;
        if (offset < retained_offset || n < retained) {
          skipped = retained;
        } else if (offset > retained_offset) {
          skipped = (int)((offset - retained_offset) / sizeof(touch_sample));
          if (skipped > retained) skipped = retained;
        } else if (token && retained && !same_sample(&samples[0], &hist[0])) {
          while (skipped < retained && !same_sample(&samples[0], &hist[skipped])) skipped++;
        }
        if (skipped) {
          evict_samples(&prefix, hist, skipped, 0);
          retained -= skipped;
          for (int i = 0; i < retained; i++) hist[i] = hist[i + skipped];
        }
        update_history(hist, samples, n, retained, now);
        retained_offset = offset;
        retained = n;
      }
    }
    int start_at = -1;
    if (!tracking || pressed) {
      start_at = find_gesture(hist, n, &prefix, now, before, picture, seq, pressed, token != 0);
      if (token && start_at > 0 && hist[start_at - 1].down && hist[start_at - 1].time == hist[start_at].time &&
          !already_down(hist, start_at - 1, &prefix, picture, pressed))
        start_at--;
      if (start_at == 0 && end - start > sizeof hist) start_at = -1;
    }
    int from = tracking ? after_sample(hist, n, &tail) : start_at;
    int swipe = 0;
    if (!tracking && from >= 0 && !pressed && now - last_sent > 100) {
      const touch_sample *f = &hist[from];
      swipe = moved(hist, from, n, token != 0);
      if (!swipe && token && from + 1 < n && f[1].down && f[1].time == f->time &&
          !already_down(hist, from + 1, &prefix, picture, 0))
        swipe = moved(hist, from + 1, n, 1);
      if (from && !f[-1].down && f[-1].x == (u32)carplay_x && f[-1].y == (u32)carplay_y &&
          f->time - f[-1].time < 60) {
        swipe = 0;
      }
    }
    if (pressed && start_at < 0) {
      if (++waits > PRESS_WAIT_MS / PRESS_RETRY_MS) {
        handled = seq;
        waits = 0;
      }
      /* Give a provisional landing the same grace as an idle press. Keep
         servicing the old gesture while the new press waits for samples. */
      if (!tracking || (waits && waits <= PRESS_GRACE_MS / PRESS_RETRY_MS)) continue;
    }
    if (!tracking && !pressed && !swipe) continue;
    int dispatch = check_dispatch(input, thread, session, token != 0);
    if (picture != *g_live_since || token != pinch_connection()) dispatch = DISPATCH_REJECT;
    if (load_seq() != seq) continue;
    if (dispatch == DISPATCH_RETRY && retries++ < 2) {
      Sleep(PRESS_RETRY_MS);
      goto retry_history;
    }
    if (n) before = hist[n - 1].time;
    last_sent = now;
    if (dispatch != DISPATCH_READY) {
      handled = seq;
      if (tracking) tracking = pinch_cancel();
      continue;
    }
    if (token && hdr[0] && !tracking && !pressed) continue;
    if (start_at >= 0) handled = seq;
    if (token) {
      if (n) tail = hist[n - 1];
      if (from >= 0 && from < n) pinch_live_sample(hist[from].finger, (u16)hist[from].time);
      else if (n) pinch_live_sample(hist[n - 1].finger, (u16)hist[n - 1].time);
      tracking = pinch_update(token, hist, from, n, start_at, now);
      continue;
    }
    evict_samples(&prefix, hist, n, hist[from].finger);
    retained = 0;
    notify(1, &hist[from].finger, (u16)hist[from].time);
  }
  if (tracking) pinch_cancel();
  return 0;
}

int touch_start(const volatile int *ending_flag, const volatile u32 *live_since_ptr)
{
  g_ending = ending_flag;
  g_live_since = live_since_ptr;
  pinch_init();
  if (!ev_touch) ev_touch = CreateEventW(0, 0, 0, 0);
  return sys_spawn_thread(touch_worker, 0, 0, 249);
}

int touch_name_finger(u32 finger, u32 time)
{
  int (*notify)(BYTE, const u32 *, u32) = __atomic_load_n(&notify_touch, __ATOMIC_ACQUIRE);
  if (!notify || !finger) return 0;
  notify(1, &finger, time);
  return 1;
}

void touch_on_press(u32 point)
{
  if (!carplay_touch_ready()) return;
  u32 seq = load_seq() + 1;
  touch_press *press = &presses[seq & 1];
  __atomic_store_n(&press->at, GetTickCount(), __ATOMIC_RELAXED);
  __atomic_store_n(&press->point, point, __ATOMIC_RELAXED);
  __atomic_store_n(&press->picture, *g_live_since, __ATOMIC_RELAXED);
  __atomic_store_n(&press_seq, seq, __ATOMIC_RELEASE);
  if (ev_touch) SetEvent(ev_touch);
}
