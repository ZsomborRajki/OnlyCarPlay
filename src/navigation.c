#include "dipo.h"
#include "h264.h"
#include "into.h"
#include "navigation.h"
#include "../third_party/carplay-core/core/inside.h"

#define OFFSET(what) ((u32)__builtin_offsetof(inside, what))
#define AT(what) (there + OFFSET(what))

enum {
  HELD_MS = 20000,
  MOST_FAILURES = 6,
  MOST_ASKS = 3,
  MOST_ASKS_ALL = 10,
  ASK_EVERY_MS = 2000,
  BEHIND_SHOW_MS = 500,
  LATE_MS = 3000,
  CONFIG_BYTES = INSIDE_SETTINGS + 64
};

static const inside MAP = {
  .width = MAP_W, .height = MAP_H, .wide_mm = 115, .high_mm = 69, .fps = MAP_RATE,
  .safe = { 96, 16, 448, 352 },
  .key_url = "initialURL", .key_features = "enabledFeatures", .alt = "altScreen", .areas = "viewAreas",
  .key_first = "initialViewArea", .key_safe = "safeArea", .key_x = "originXPixels", .key_y = "originYPixels",
  .show = "showUI", .extended = "extendedFeatures", .id = "b8000000-5056-4d41-8000-0000000000b8",
  .url = "maps:/car/instrumentcluster?showETA=yes&maneuverLayout=topAligned"
};

typedef struct { u32 infos, sessions, setups, asked, came, ended, bad, port, error, sealed; } counters;
typedef char counters_check[OFFSET(sealed) - OFFSET(infos) + 4 == sizeof(counters) ? 1 : -1];

static const u32 NONE[2];

volatile u32 map_stream;
static volatile int display;
static volatile int key_missing;

static u32 there;
static counters was;
static int off, armed, told, phone_was;
static u32 stale, stale_put;
static u32 told_at, told_came, held;
static int failures, drops, crashes;
static u32 trying;
static int asks, asks_all, asked_enough, no_asking, centre_was, centre_steady;
static u32 asked_at, began_at, keys_then;

static const wchar_t TRY[] = L"map.try", KEY[] = L"map.key", OFF[] = L"map.off";

static void mark(const wchar_t *name, const char *text)
{
  wchar_t w[320];
  wsprintfW(w, L"%s%s", g_data_dir, name);
  if (text) sys_write_file(w, text, strlen(text));
  else DeleteFileW(w);
}

static int marked(const wchar_t *name, const char *text)
{
  wchar_t w[320];
  DWORD n = 0;
  wsprintfW(w, L"%s%s", g_data_dir, name);
  char *is = ihu_file_exists(w) ? ihu_read_file(w, &n) : 0;
  int same = is && n == strlen(text) && !memcmp(is, text, n);
  if (is) ihu_free(is);
  return same;
}

int map_init(void)
{
  crashes = marked(TRY, "1");
  no_asking = marked(KEY, APP_VERSION);
  if (marked(TRY, "2")) {
    mark(OFF, APP_VERSION);
    mark(TRY, 0);
  }
  if (!marked(OFF, APP_VERSION)) return 1;
  diag_set_map_mode(DIAG_MAP_OFF_PHONE);
  return 0;
}

void map_allow(int is)
{
  display = is;
}

static void publish(u32 stream)
{
  if (stream == map_stream) return;
  __atomic_store_n(&map_stream, stream, __ATOMIC_RELEASE);
  began_at = GetTickCount();
  if (asks) {
    mark(KEY, 0);
    if (there) dipo_write(AT(key_wanted), NONE, 4);
  }
  asks = asks_all = asked_enough = 0;
  diag_set_map_mode(DIAG_MAP_UNKNOWN);
  cluster_wake();
}

static int tell(u32 on)
{
  if (on && (!dipo_write(AT(url), MAP.url, sizeof MAP.url) || !dipo_write(AT(fps), &MAP.fps, 4))) return 0;
  return dipo_write(AT(on), &on, 4);
}

static void give_up(int why, int for_good)
{
  off = for_good ? 1 : -1;
  if (trying) mark(TRY, 0);
  trying = 0;
  if (there) tell(0);
  publish(0);
  diag_set_map_mode(why);
}

static void failed(int points)
{
  failures += points;
  if (failures < MOST_FAILURES) return;
  mark(OFF, APP_VERSION);
  give_up(DIAG_MAP_OFF_PHONE, 1);
}

static int describe(void)
{
  u32 at = into_room(INSIDE_ROOM + INSIDE_RING), ring = at + INSIDE_ROOM;
  return at &&
         dipo_write(AT(width), &MAP.width, OFFSET(room) - OFFSET(width)) &&
         dipo_write(AT(key_url), MAP.key_url, OFFSET(on) - OFFSET(key_url)) &&
         dipo_write(AT(ring), &ring, 4) && dipo_write(AT(room), &at, 4);
}

static int prepare(u32 now)
{
  u32 room;
  int is = into_ready(now);
  if (is < 0 || (is && !into_has_map)) {
    give_up(is == INTO_CLOSED ? DIAG_MAP_OFF_FAILED : DIAG_MAP_OFF_LIBRARY, 0);
    return 0;
  }
  there = into_at;
  if (!is || !dipo_read(AT(room), &room, 4) || !dipo_read(AT(infos), &was, sizeof was) ||
      !dipo_read(AT(put), &stale_put, 4)) {
    there = 0;
    return 0;
  }
  if (!room && !describe()) {
    give_up(DIAG_MAP_OFF_FAILED, 0);
    there = 0;
    return 0;
  }
  stale = was.came != was.ended ? was.came : 0;
  diag_on_map_phone(&was.infos);
  return 1;
}

static void ask_for_key(u32 now)
{
  static const u32 yes = 1;
  int ended = centre_was && !dipo_st.stream && carplay_requested() && !carplay_busy;
  centre_was = dipo_st.stream != 0;
  centre_steady &= centre_was && !carplay_busy;
  if (!map_stream) return;
  if (!key_missing) {
    if (asks) mark(KEY, 0);
    asks = asked_enough = 0;
    return;
  }
  if (asked_enough) return;
  if (asks && (ended || (centre_steady && now - asked_at >= ASK_EVERY_MS - 500 && ring_keys() != keys_then))) no_asking = 1;
  else if (asks && now - asked_at < ASK_EVERY_MS) return;
  if (no_asking || asks >= MOST_ASKS || asks_all >= MOST_ASKS_ALL) {
    if (asks) mark(KEY, 0);
    asked_enough = 1;
    diag_set_map_mode(DIAG_MAP_OFF_PICTURE);
    return;
  }
  if (dipo_st.session != 4 || carplay_live == CARPLAY_LIVE_ASKING || (int)(now - began_at) < 1000) return;
  if (!asks) mark(KEY, APP_VERSION);
  keys_then = ring_keys();
  centre_steady = 1;
  asked_at = now;
  asks++;
  asks_all++;
  dipo_write(AT(key_wanted), &yes, 4);
  diag_on_map_ask();
}

void map_poll(u32 now)
{
  static u32 looked, silenced;
  counters is;
  int phone = carplay_link == CARPLAY_LINK_PHONE, idle = carplay_link == CARPLAY_LINK_READY && dipo_st.session <= 1;
  if (!phone) publish(0);
  if (!there && (off || display <= 0) && into_at && into_has_map && silenced != into_at &&
      dipo_write(into_at + OFFSET(on), NONE, 4)) silenced = into_at;
  if (off || !display || (carplay_link <= 0 && !there)) return;
  u32 pause = (told_at && !phone) || dipo_st.session == 2 ? 100 : map_stream ? 250 : phone ? 1000 : 500;
  if (phone == phone_was && now - looked < pause) return;
  looked = now;
  if (display < 0) {
    if (trying) mark(TRY, 0);
    trying = 0;
    if (there && idle && tell(0)) off = 1;
    return;
  }
  if (!there) {
    phone_was = phone;
    armed |= carplay_requested();
    if (!armed || !prepare(now)) return;
  }
  if (idle && !told) told = tell(1);
  if (!dipo_read(AT(infos), &is, sizeof is)) return;
  if (memcmp(&is, &was, sizeof is)) {
    diag_on_map_phone(&is.infos);
    diag_handoff(DIAG_MAP_PHONE, is.infos, is.asked, is.came - is.ended);
  }

  if (is.came != was.came) stale = 0;
  if (phone_was && !phone && is.came != is.ended) stale = is.came;
  if (stale) {
    u32 put;
    if (!dipo_read(AT(put), &put, 4)) return;
    if (!phone) stale_put = put;
    else if (put != stale_put) stale = 0;
  }

  if (is.infos != was.infos && (!told_at || (int)(now - told_at) > 5000)) {
    if (told_at && !held) failed(2);
    told_at = now | 1;
    told_came = was.came;
    if (!off) mark(TRY, crashes ? "2" : "1");
  }
  if (phone) {
    if (!held) held = now | 1;
    else if ((int)(now - held) > HELD_MS && trying) failures = drops = crashes = told_at = 0;
  } else {
    if (told_at && (held || (int)(now - told_at) > HELD_MS)) {
      told_at = 0;
      if (is.came == told_came) failed(2);
      else if (++drops >= MOST_FAILURES) give_up(DIAG_MAP_OFF_PHONE, 0);
    }
    held = 0;
  }
  if (told_at) trying = now | 1;
  else if (trying && (int)(now - trying) > 5000) {
    mark(TRY, 0);
    trying = 0;
  }
  phone_was = phone;
  was = is;
  if (off) return;
  publish(phone && is.came != is.ended && !stale ? is.came : 0);
  ask_for_key(now);
}

void map_gone(void)
{
  int unseen = told && !held;
  publish(0);
  there = told = armed = phone_was = 0;
  if (off < 0) off = 0;
  if (told_at) failed(2);
  else if (unseen && (failures += 2) >= MOST_FAILURES) give_up(DIAG_MAP_OFF_PHONE, 0);
  told_at = held = stale = 0;
}

void map_end(void)
{
  if (there) dipo_write(AT(on), NONE, sizeof NONE);
  if (trying) mark(TRY, 0);
  trying = 0;
  told = told_at = 0;
  map_gone();
}

static u8 *packet;
static u8 config[CONFIG_BYTES];
static u32 config_bytes, source, ring, at, put;
static u32 due, due_since, due_took, shown_at;
static int decoding, need_key;

static int from_ring(u32 from, u8 *to, u32 n)
{
  u32 k = from & (INSIDE_RING - 1), first = INSIDE_RING - k < n ? INSIDE_RING - k : n;
  return dipo_read(ring + k, to, first) && (first == n || dipo_read(ring, to + first, n - first));
}

static void stop(void)
{
  if (decoding) soft_close();
  decoding = 0;
}

static int lost(void)
{
  stop();
  need_key = key_missing = 1;
  diag_on_map_lost();
  return MAP_LOST;
}

static void settings(const u8 *a, u32 n)
{
  u8 sets[CONFIG_BYTES];
  u32 m = 0, k = 6;
  h264_sps s = {0};
  if (n < 8 || n > INSIDE_SETTINGS || a[0] != 1) return;
  for (int pps = 0; pps < 2; pps++) {
    for (int left = pps ? (k < n ? a[k++] : 0) : a[5] & 31; left; left--) {
      u32 len = k + 2 <= n ? (u32)a[k] << 8 | a[k + 1] : 0;
      k += 2;
      if (!len || len > n - k || m + 4 + len > sizeof sets) return;
      if (!pps && (!h264_parse_sps(&s, a + k, len) || s.width != MAP_W || s.height != MAP_H)) return;
      memcpy(sets + m, "\0\0\0\1", 4);
      memcpy(sets + m + 4, a + k, len);
      m += 4 + len;
      k += len;
    }
  }
  if (!s.width || (m == config_bytes && !memcmp(sets, config, m))) return;
  memcpy(config, sets, m);
  config_bytes = m;
  need_key = 1;
}

int map_open(void)
{
  u32 range[2], kept = 0;
  source = there;
  if (!packet && !(packet = ihu_alloc(CONFIG_BYTES + INSIDE_ROOM + SOFT_PADDING))) return 0;
  if (!source || !dipo_read(source + OFFSET(ring), &ring, 4) || !dipo_read(source + OFFSET(put), range, 8)) return 0;
  config_bytes = 0;
  key_missing = 0;
  need_key = 1;
  put = due = range[0];
  at = range[1];
  due_since = shown_at = GetTickCount();
  due_took = ~0u;
  if (put - at <= INSIDE_RING) return 1;
  at = put;
  if (!dipo_read(source + OFFSET(settings_bytes), &kept, 4) || kept > INSIDE_SETTINGS ||
      !dipo_read(source + OFFSET(settings), packet, kept)) return 0;
  settings(packet, kept);
  key_missing = 1;
  return 1;
}

void map_close(void)
{
  stop();
  key_missing = 0;
  if (packet) ihu_free(packet);
  packet = 0;
}

static int decoded(u32 now)
{
  if (at != put) {
    if ((int)(at - due) >= 0) {
      u32 took = now - due_since;
      if (took > LATE_MS && took >= due_took) return MAP_LATE;
      due = put;
      due_since = now;
      due_took = took;
    }
    if (due_took == ~0u || now - shown_at < BEHIND_SHOW_MS) return MAP_BEHIND;
  }
  shown_at = now;
  return MAP_PICTURE;
}

static int decode(u8 *data, u32 n, map_picture *frame)
{
  h264_frame info;
  soft_picture *p = &frame->image;
  if (!h264_parse_avcc(&info, data, n) || !info.valid) return lost();
  if (!info.has_vcl) return MAP_BEHIND;
  if (need_key && !info.has_idr) {
    key_missing = 1;
    return MAP_BEHIND;
  }
  if (!config_bytes || (!decoding && !(decoding = soft_open()))) return lost();
  memset(data + n, 0, SOFT_PADDING);
  if (need_key) {
    data -= config_bytes;
    n += config_bytes;
    memcpy(data, config, config_bytes);
  }
  u64 start = diag_now();
  if (soft_decode(data, (int)n, p) != 1 || p->w != MAP_W || p->h != MAP_H) return lost();
  frame->decoded_at = diag_now();
  need_key = key_missing = 0;
  diag_on_map_decode(start, frame->decoded_at);
  return decoded(GetTickCount());
}

int map_next(map_picture *frame)
{
  u8 *data = packet + CONFIG_BYTES;
  u32 head[2], bytes;
  if (at == put) {
    if (!dipo_read(source + OFFSET(put), &put, 4) || at == put) return MAP_EMPTY;
    due = put;
    due_since = GetTickCount();
    due_took = ~0u;
  }
  int whole = from_ring(at, (u8 *)head, 8) && head[0] <= INSIDE_ROOM &&
              (bytes = (head[0] + 3) & ~3u) + 8 <= put - at && from_ring(at + 8, data, bytes);
  if (!dipo_read(source + OFFSET(put), &put, 4)) return MAP_EMPTY;
  if (!whole || put - at > INSIDE_RING) {
    at = put;
    return lost();
  }
  at += 8 + bytes;
  frame->read_at = diag_now();
  if (head[1] == 1) {
    settings(data, head[0]);
    return MAP_BEHIND;
  }
  diag_on_map_arrive();
  return decode(data, head[0], frame);
}
