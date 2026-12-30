#include "dipo.h"
#include "pinch.h"
#include "pinch_live.h"

#define CONTACT_FIELDS \
  0x05, 0x0d, 0x09, 0x22, 0xa1, 0x02, \
  0x09, 0x38, 0x15, 0x00, 0x25, 0x01, 0x75, 0x08, 0x95, 0x01, 0x81, 0x02, \
  0x09, 0x33, 0x15, 0x00, 0x25, 0x01, 0x75, 0x01, 0x95, 0x01, 0x81, 0x02, \
  0x75, 0x07, 0x95, 0x01, 0x81, 0x01, \
  0x05, 0x01, 0x09, 0x30, 0x15, 0x00, 0x26, 0xff, 0x7f, 0x75, 0x10, 0x95, 0x01, \
  0x81, 0x02, 0x09, 0x31, 0x81, 0x02, 0xc0

static const u8 descriptor[] = {
  0x05, 0x0d, 0x09, 0x04, 0xa1, 0x01, CONTACT_FIELDS, CONTACT_FIELDS, 0xc0
};

enum { CONTACT_BYTES = 6 };

typedef struct {
  u32 finger, time;
  u16 x, y;
} contact;

touch_provider multitouch;
static sys_lock lock;
static u32 pending, connection;
static int revalidate;
static contact slots[2];
static int release_pending;

void pinch_init(void)
{
  pinch_live_bind();
  if (multitouch.offer) sys_lock_init(&lock);
}

u32 pinch_connection(void)
{
  return __atomic_load_n(&connection, __ATOMIC_ACQUIRE);
}

static int held(void)
{
  return slots[0].finger || slots[1].finger;
}

static int send_report(void)
{
  u8 report[2 * CONTACT_BYTES];
  for (int i = 0; i < 2; i++) {
    u8 *p = report + i * CONTACT_BYTES;
    p[0] = (u8)i;
    p[1] = slots[i].finger != 0;
    p[2] = (u8)slots[i].x;
    p[3] = (u8)(slots[i].x >> 8);
    p[4] = (u8)slots[i].y;
    p[5] = (u8)(slots[i].y >> 8);
  }
  release_pending = multitouch.report(pinch_connection(), report, sizeof report) != 1;
  return !release_pending;
}

static void release(void)
{
  if (!held() && !release_pending) return;
  slots[0].finger = slots[1].finger = 0;
  send_report();
}

u32 pinch_cancel(void)
{
  sys_lock_enter(&lock);
  release();
  u32 retry = release_pending ? pinch_connection() : 0;
  sys_lock_leave(&lock);
  return retry;
}

void pinch_close(void)
{
  u32 token = pinch_connection();
  if (!pending && !token) return;
  sys_lock_enter(&lock);
  release();
  __atomic_store_n(&connection, 0, __ATOMIC_RELEASE);
  multitouch.close(token ? token : pending);
  pending = 0;
  revalidate = 0;
  release_pending = 0;
  sys_zero(slots, sizeof slots);
  sys_lock_leave(&lock);
}

void pinch_suspend(void)
{
  if (pinch_connection()) {
    pinch_cancel();
    revalidate = 1;
  } else if (dipo_st.session <= 1) pinch_close();
}

void pinch_poll(int waiting, u32 previous_session, u32 now)
{
  if (!multitouch.offer || !multitouch.accepted || !multitouch.report || !multitouch.close) return;
  if (dipo_bld->sum != 0x4971FD1Fu || dipo_st.session > 4) {
    pinch_close();
  } else if (dipo_st.session <= 1) {
    if (previous_session > 1 || !waiting) pinch_close();
    if (waiting && !pending) pending = multitouch.offer(descriptor, sizeof descriptor, now);
  } else if (dipo_st.session == 2) {
    /* A pending offer follows setup. An accepted token belongs to the previous phone. */
    if (pinch_connection()) pinch_close();
  } else if (carplay_link <= 0) {
    pinch_suspend();
  } else if (pending || revalidate) {
    u32 token = pending ? pending : pinch_connection();
    int ok = multitouch.accepted(token);
    if (ok == 1) {
      __atomic_store_n(&connection, token, __ATOMIC_RELEASE);
      pending = 0;
      revalidate = 0;
    } else if (ok >= 0) pinch_close();
  }
}

static int expire(u32 now)
{
  int changed = 0;
  for (int i = 0; i < 2; i++) {
    if (slots[i].finger && (int)(now - slots[i].time) >= CONTACT_MS) {
      slots[i].finger = 0;
      changed = 1;
    }
  }
  return changed;
}

static int contact_slot(const touch_sample *samples, int i, int down)
{
  u32 finger = samples[i].finger;
  if (!finger) return -1;
  if (slots[0].finger == finger) return 0;
  if (slots[1].finger == finger) return 1;
  if (!down || (slots[0].finger && slots[1].finger)) return -1;
  if (held()) {
    for (int j = i - 1; j >= 0; j--) {
      if (samples[j].finger != finger) continue;
      if (samples[j].down && samples[i].time - samples[j].time < CONTACT_MS) return -1;
      break;
    }
  }
  return slots[0].finger ? 1 : 0;
}

static int update(const touch_sample *samples, int from, int count, int start_at, u32 now)
{
  u32 left = carplay_x, top = carplay_y, w = carplay_w, h = carplay_h;
  if (w != FULL_W || (h != FULL_H && h != STOCK_H)) return 0;
  if (release_pending && !send_report()) return 0;
  for (int i = from; i < count;) {
    u32 time = samples[i].time;
    if (expire(time) && !send_report()) return 0;
    if (!held() && i != start_at) {
      if (start_at < i) break;
      i = start_at;
      continue;
    }
    int changed = 0;
    while (i < count && samples[i].time == time) {
      const touch_sample *s = &samples[i];
      u32 x = s->x - left, y = s->y - top;
      int down = s->down && x <= w && y <= h;
      int slot = contact_slot(samples, i, down);
      if (slot >= 0 && (changed & (1 << slot))) break;
      i++;
      if (slot < 0) continue;
      contact *c = &slots[slot];
      c->finger = down ? s->finger : 0;
      c->time = time;
      if (x <= w && y <= h) {
        c->x = (u16)(x * 32767 / w);
        c->y = (u16)(y * 32767 / h);
      }
      changed |= 1 << slot;
      if (!held()) break;
    }
    if (changed && !send_report()) return 0;
  }
  return !expire(now) || send_report();
}

u32 pinch_update(u32 token, const touch_sample *samples, int from, int count, int pressed_at, u32 now)
{
  sys_lock_enter(&lock);
  u32 tracking = 0;
  if (token && token == pinch_connection()) {
    if (!carplay_touch_ready() || !update(samples, from, count, pressed_at, now)) release();
    if (held() || release_pending) tracking = token;
  }
  sys_lock_leave(&lock);
  return tracking;
}
