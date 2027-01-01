#include "dipo.h"

enum {
  FUNCTIONS = 0xBE878,
  WRITES_LINES = 0xE0004,
  LINES = 16,
  IDS = 3,
  KINDS = IDS + LINES,
  ALIGNS = KINDS + LINES,
  CUTS = ALIGNS + LINES,
  LENGTHS = IDS + 5 * LINES,
  TEXTS = IDS + 6 * LINES,
  TAIL = 5,
  NO_STREET_TAIL = TEXTS + 8 + LINES - 2,
  WORDS = 600,
  LETTERS = 60,
  PLACES = 5,
  PAUSED = 2,
  LOOK_MS = 1000,
  GAP_MS = 1000,
  READ_MS = 20,
  UNREAD_MS = 1000,
  QUIET_MS = 10000,
  LOCK_MS = 20,
  ANSWER_MS = 1000,
  WAIT_MS = 200,
  AGAIN_MS = 1000,
  GIVE_UP_MS = 12000,
  MOST_FAILURES = 3
};

static const u32 TABLE[] = {
  0x17204, 0x17338, 0x174F0, 0x17624, 0x17764, 0x178A4, 0x17A50, 0x168DC, 0x16920, 0x16964,
  0x169A4, 0x169EC, 0x16A94, 0x17D14, 0x17090, 0x170B8, 0x170FC, 0x1713C, 0x1717C, 0x171BC
};
static const struct { u32 at, words, sum; } CODE[] = { { 0x17764, 80, 0xDE8C749F }, { 0x34EE4, 120, 0x063A2CF1 } };
static const u32 NO_STREET[NO_STREET_TAIL + TAIL] = {
  0, 0, 4,
  [IDS] = 1, 2, 3, 4,
  [KINDS] = 1, 1,
  [ALIGNS] = 1, 1, 1, 1,
  [CUTS] = 1, 1,
  [LENGTHS] = 8, 3,
  [TEXTS] = 8, 'P' | 'o' << 16, 's' | 'i' << 16, 't' | 'i' << 16, 'o' | 'n' << 16, 3, '-' | '-' << 16, '-',
  [NO_STREET_TAIL] = ~0u, ~0u, ~0u, 1
};

static ipc_link dim;
static u32 dim_pid, marked;
static u32 street[WORDS], street_words, held[WORDS], held_words, there[WORDS];
static wchar_t plays[2][LETTERS + 1], written[2][LETTERS + 1];
static int known, leads, up, left, off, failures, changed;
static u32 watched, polled, looked, gone, failed_at;
static u32 was[4], was_since;
static int unread = 1;
static u32 asked;
static int asked_song;

static void mark(u32 pid)
{
  wchar_t w[320];
  if (pid == marked) return;
  wsprintfW(w, L"%ssong.own", g_data_dir);
  if (pid ? !sys_write_file(w, &pid, sizeof pid) : !DeleteFileW(w)) return;
  marked = pid;
}

int song_init(void)
{
  wchar_t w[320];
  DWORD n = 0;
  wsprintfW(w, L"%ssong.own", g_data_dir);
  u32 *pid = ihu_file_exists(w) ? ihu_read_file(w, &n) : 0;
  if (pid && n == sizeof *pid) marked = *pid;
  if (pid) ihu_free(pid);
  return up = left = marked != 0;
}

static int is_known(HANDLE process)
{
  u32 table[sizeof TABLE / sizeof *TABLE], code[120];
  if (!dipo_read_process(process, FUNCTIONS, table, sizeof table) || memcmp(table, TABLE, sizeof table)) return 0;
  for (int k = 0; k < 2; k++) {
    u32 sum = 0x811C9DC5u;
    if (!dipo_read_process(process, CODE[k].at, code, 4 * CODE[k].words)) return 0;
    for (u32 i = 0; i < CODE[k].words; i++) sum = (sum ^ code[i]) * 0x01000193u;
    if (sum != CODE[k].sum) return 0;
  }
  return 1;
}

static int open_dim(u32 now)
{
  static u32 tried;
  if (tried && (int)(now - tried) < 5000) return 0;
  tried = now | 1;
  HANDLE process = dipo_open_program(L"dimmanager.exe", &dim_pid);
  if (!process) return 0;
  off = !is_known(process);
  CloseHandle(process);
  if (off || !dipo_open_queue(dim_pid, &dim)) return 0;
  if (marked != dim_pid) up = left = 0;
  watched = gone = now;
  return 1;
}

static void read_text(u32 at, wchar_t *to)
{
  u32 text = dipo_u32(at + 4), n = text ? dipo_u32(text + 8) : 0;
  memset(to, 0, sizeof *plays);
  if (n > LETTERS) n = LETTERS;
  if (n && dipo_read(text + 12, to, 2 * n) && (to[n - 1] & 0xFC00) == 0xD800) to[n - 1] = 0;
}

static void look(void)
{
  static u32 seen;
  u32 is[12], place = 0, manager = dipo_u32(DIPO_CALLS);
  if (manager && dipo_read(manager, is, sizeof is) && is[2] == 1 && is[3] < PLACES && is[8] && is[8] != PAUSED && (is[11] & 0xFF00))
    place = is[0] + 0x2C + 0x30 * is[3];
  u32 text = place ? place ^ dipo_u32(place + 12) : 0;
  if (text != seen) {
    seen = text;
    changed = 1;
    return;
  }
  if (!changed) return;
  changed = 0;
  memset(plays, 0, sizeof plays);
  for (int i = 0; place && i < 2; i++) read_text(place + 8 + 8 * i, plays[i]);
}

static void take(void)
{
  u32 n = was[0] / 4, over = n < KINDS, at = TEXTS, lines;
  if (held_words && (over ? !memcmp(there + KINDS, held + KINDS, 4 * (held_words - KINDS)) : up && n == held_words && !memcmp(there, held, 4 * n))) {
    known = street_words != 0;
    return;
  }
  lines = there[2];
  if (over) {
    for (lines = 0; lines < LINES && there[ALIGNS + lines];) lines++;
    if (lines == 4 && !held_words && marked) return;
    memcpy(there, NO_STREET, 4 * KINDS);
  }
  if ((!over && n < TEXTS + LINES + TAIL) || lines - 1 > LINES - 2) return;
  for (u32 i = over ? LINES : 0; i < 6 * LINES; i++) {
    if (there[IDS + i] > (i % LINES < lines ? 0xFFFu : 0u)) return;
  }
  known = up = left = 0;
  leads = 1;
  for (int i = 0; i < LINES; i++) {
    if (at >= WORDS || there[at] > 0xFF) return;
    at += 1 + (there[at] + 1) / 2;
  }
  at += TAIL;
  if (at > WORDS || (!over && at != n)) return;
  memcpy(held, there, 4 * at);
  held_words = at;
  if (there[0] || lines != 4 || there[KINDS] != 1 || there[KINDS + 1] != 1) return;
  memcpy(street, there, 4 * at);
  street_words = at;
  known = 1;
  leads = 0;
}

static void snap(u32 *is)
{
  is[0] = dim.q->put;
  is[1] = dim.q->got;
  is[2] = dim.q->state;
  is[3] = 0;
  for (int i = 0; i < WORDS; i++) is[3] = (is[3] ^ (there[i] = dim.q->data[i])) * 0x01000193u;
}

static int at_rest(u32 now)
{
  u32 is[4];
  snap(is);
  if (memcmp(is, was, sizeof is)) {
    memcpy(was, is, sizeof is);
    was_since = now;
    unread = 1;
  }
  int since = now - was_since;
  if (left && is[2] > IPC_CALLED && since >= UNREAD_MS) asked = asked_song = now | 1;
  if (is[2] != IPC_FREE || since < (is[0] == is[1] ? READ_MS : UNREAD_MS)) return 0;
  if (unread) take();
  unread = 0;
  return 1;
}

static int settle(u32 now)
{
  u32 state = dim.q->state;
  if (state != IPC_DONE && state != IPC_FREE && (int)(now - asked) < ANSWER_MS) return 0;
  if (!dipo_wait_mutex(dim.mutex, LOCK_MS)) return 0;
  int same = dim.q->state == state;
  for (u32 i = 0; same && state == IPC_DONE && i < held_words; i++) held[i] = dim.q->data[i];
  if (same && state != IPC_FREE) {
    dim.q->put = dim.q->got = 0;
    __sync_synchronize();
    dim.q->state = IPC_FREE;
  }
  ReleaseMutex(dim.mutex);
  if (!same) return 0;
  SetEvent(dim.event);
  asked = 0;
  left = state != IPC_DONE && state != IPC_FREE;
  if (left) {
    failed_at = now | 1;
    written[0][0] = 0;
    failures++;
  } else {
    up = asked_song;
    failures = 0;
  }
  return 1;
}

static u32 song_words(u32 *to, const u32 *head)
{
  u32 at = TEXTS;
  memcpy(to, head, 4 * TEXTS);
  for (int i = 0; i < LINES; i++) {
    u32 n = 0;
    while (i < 2 && plays[i][n]) n++;
    to[KINDS + i] = i < 2;
    to[LENGTHS + i] = to[at] = n;
    if (n) to[at + (n + 1) / 2] = 0;
    memcpy(to + at + 1, plays[i & 1], 2 * n);
    at += 1 + (n + 1) / 2;
  }
  memcpy(to + at, NO_STREET + NO_STREET_TAIL, 4 * TAIL);
  return at + TAIL;
}

static int call(u32 now, int song)
{
  u32 is[4], words[TEXTS + 2 * (LETTERS / 2) + LINES + TAIL];
  const u32 *line = known ? street : NO_STREET;
  u32 n = known ? street_words : sizeof NO_STREET / 4;
  if (song) {
    n = song_words(words, line);
    line = words;
  }
  if (!dipo_wait_mutex(dim.mutex, LOCK_MS)) return 0;
  snap(is);
  int ours = !memcmp(is, was, sizeof is);
  if (ours) {
    volatile u32 *to = dim.q->data;
    asked = now | 1;
    asked_song = song;
    memcpy(written, plays, sizeof plays);
    memcpy(held, line, 4 * n);
    held_words = n;
    dim.q->got = 0;
    to[0] = WRITES_LINES;
    to[1] = to[5] = 1;
    for (u32 i = 0; i < n; i++) to[i < IDS ? i + 2 : i + 3] = line[i];
    dim.q->put = 4 * (n + 3);
    __sync_synchronize();
    dim.q->state = IPC_CALLED;
    SetEvent(dim.event);
    SetEvent(dim.wake);
  }
  ReleaseMutex(dim.mutex);
  return ours;
}

static int step(int shown, u32 now)
{
  if (!dim.q && ((!shown && !up) || !open_dim(now))) return 0;
  if (!up && now - polled > GAP_MS) {
    known = plays[0][0] = 0;
    changed = unread = 1;
    watched = now;
  }
  polled = now;
  if (shown) gone = now;
  if (asked && !settle(now)) return 1;
  if (now - gone >= GIVE_UP_MS) return 0;
  int rests = at_rest(now);
  if (shown && now - looked >= LOOK_MS) {
    looked = now;
    look();
  }
  int song = shown && plays[0][0];
  if (!up && !left && (!song || leads)) mark(0);
  if (!song && !up && !left) return 0;
  if (song && up && !memcmp(plays, written, sizeof plays)) return 0;
  if (!rests || leads || (!song && !up) || failures == MOST_FAILURES || (!known && now - watched < QUIET_MS) ||
      (failed_at && (int)(now - failed_at) < AGAIN_MS)) return 1;
  if (song) mark(dim_pid);
  failed_at = 0;
  if ((song && marked != dim_pid) || !call(now, song)) failed_at = now | 1;
  return 1;
}

int song_poll(int shown, u32 now)
{
  static int inside;
  int more, before = asked != 0;
  u32 t = now;
  if (off) return 0;
  for (;;) {
    if (__atomic_exchange_n(&inside, 1, __ATOMIC_ACQUIRE)) return 1;
    more = step(shown, t);
    __atomic_store_n(&inside, 0, __ATOMIC_RELEASE);
    if (!asked) return more;
    if (before || t - now >= WAIT_MS) return SONG_ASKED;
    Sleep(1);
    t = GetTickCount();
  }
}

void song_emergency_restore(void)
{
  for (int i = 0; dim.q && i < 100 && song_poll(0, GetTickCount()); i++) Sleep(2);
}
