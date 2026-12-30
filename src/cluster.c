#include "dipo.h"
#include "navigation.h"

enum {
  DISP_W = MAP_W,
  DISP_H = 480,
  DISP_BYTES = DISP_W * DISP_H * 4,
  MAP_TOP = DISP_H / 12,
  REG_FIRST = 0x1B6,
  REG_SECOND = 0x1B7,
  REG_ORDER = 0x27D,
  ORDER_MASK = 0xF0,
  ORDER_OURS = 0x20,
  IOCTL_READ = (int)0x8000000Cu,
  IOCTL_WRITE = (int)0x80000008u,
  IOCTL_VER = 0x12090003,
  OBJ_BYTES = 0x400,
  MAX_OPEN_RETRIES = 3,
  REPAIR_RETRY_MS = 1500,
  MIN_FLIP_MS = 20,
  CADENCE_MS = 1000 / MAP_RATE
};

enum {
  OPEN_UNSUPPORTED = -1,
  OPEN_TRANSIENT = 0,
  OPEN_OK = 1,
  OPEN_HIDDEN = 2
};

enum {
  DEV_PERMANENT_FAIL = -2,
  DEV_RETRY_WAIT = -1,
  DEV_IDLE = 0,
  DEV_ACTIVE = 1
};

#define OBJ_GUARD 0x5AFE0B1Du

typedef struct {
  u32 body[OBJ_BYTES / 4];
  u32 guard[4];
} gfx_obj;

typedef struct {
  void *base, *alloc_base;
  u32 alloc_protect, size, state, protect, type;
} mem_info;

typedef struct {
  int w, h, zero;
  u32 shown, back, more;
} gfx_surface;

static struct {
  void (*surf_ctor)(void *);
  void (*surf_dtor)(void *);
  int (*surf_open)(void *, int, int);
  int (*surf_w)(void *);
  int (*surf_h)(void *);
  u32 (*surf_front)(void *);
  u32 (*surf_back)(void *);
  void *(*pix_create)(int, int, gfx_surface *);
  int (*pix_delete)(void *);
  void (*ugm_ctor)(void *);
  void (*ugm_dtor)(void *);
  int (*ugm_open)(void *, u32, u32, u32 *);
  int (*ugm_close)(void *);
  DWORD (*vquery)(const void *, mem_info *, DWORD);
  BOOL (*ioctl)(HANDLE, DWORD, void *, DWORD, void *, DWORD, DWORD *, void *);
} gfx;

static HANDLE dtd_handle, worker_event;
static gfx_obj ugm_obj[2] __attribute__((aligned(64)));
static int ugm_ctor_done[2], ugm_opened[2];
static void *pixmap[2];
static u8 *buf_virt[2];
static int direct_bgra[2];
static u32 buf_phys[2], car_phys[2];

static volatile int owning, writing_regs, stopping;
static int surfaces_in_use;
static volatile int dev_state, worker_started, worker_done;
static int held, playback, repair_pending, buf_idx, try_marked, own_marked;
static u32 generation, disconnects;
static u32 frame_count, last_flip_start;

static void path_try(wchar_t *w) { wsprintfW(w, L"%splane.try", g_data_dir); }
static void path_own(wchar_t *w) { wsprintfW(w, L"%splane.own", g_data_dir); }

static void set_try_marker(int on)
{
  wchar_t w[320];
  if (on == try_marked) return;
  try_marked = on;
  path_try(w);
  if (on) sys_write_file(w, "1", 1);
  else DeleteFileW(w);
}

static int reg_read(u32 reg, u32 *val)
{
  DWORD got = 0;
  return gfx.ioctl && gfx.ioctl(dtd_handle, IOCTL_READ, &reg, 4, val, 4, &got, 0) && got == 4;
}

static int reg_write_pair(u32 first, u32 second)
{
  u32 req[7] = { 2, REG_FIRST, first, 0xFFFFFFFFu, REG_SECOND, second, 0xFFFFFFFFu };
  u32 dummy[4];
  DWORD got = 0;
  return gfx.ioctl && gfx.ioctl(dtd_handle, IOCTL_WRITE, req, sizeof req, dummy, sizeof dummy, &got, 0) != 0;
}

static int open_dtd(void)
{
  static const wchar_t ver[] = L"11.103";
  DWORD got = 0;
  if (dtd_handle) return 1;
  if (!gfx.ioctl) return 0;
  HANDLE h = CreateFileW(L"DTD1:", GENERIC_READ | GENERIC_WRITE, 0, 0, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, 0);
  if (h == INVALID_HANDLE_VALUE) return 0;
  if (!gfx.ioctl(h, IOCTL_VER, (void *)ver, sizeof ver, 0, 0, &got, 0)) {
    CloseHandle(h);
    return 0;
  }
  dtd_handle = h;
  return 1;
}

static int load_graphics(void)
{
  static int resolved;
  static HANDLE g, core;
  if (resolved) return 1;
  if (!g) g = sys_load_dll("GraphicsLib.dll");
  if (!core) core = sys_load_dll("coredll.dll");
  if (!g || !core) return 0;
  gfx.surf_ctor = sys_sym(g, "??0NPrimarySurface@@QAA@XZ");
  gfx.surf_dtor = sys_sym(g, "??1NPrimarySurface@@UAA@XZ");
  gfx.surf_open = sys_sym(g, "?Open@NPrimarySurface@@QAAHHH@Z");
  gfx.surf_w = sys_sym(g, "?GetWidth@NSurface@@QAAHXZ");
  gfx.surf_h = sys_sym(g, "?GetHeight@NSurface@@QAAHXZ");
  gfx.surf_front = sys_sym(g, "?GetCurrentDisplayingAddress@NSurface@@QAAKXZ");
  gfx.surf_back = sys_sym(g, "?GetCurrent3DRenderAddress@NSurface@@QAAKXZ");
  gfx.pix_create = sys_sym(g, "NGFX_CreatePixmapSurface");
  gfx.pix_delete = sys_sym(g, "NGFX_DeletePixmapSurface");
  gfx.ugm_ctor = sys_sym(g, "??0NUGMAccess@@QAA@XZ");
  gfx.ugm_dtor = sys_sym(g, "??1NUGMAccess@@UAA@XZ");
  gfx.ugm_open = sys_sym(g, "?Open@NUGMAccess@@QAAHKKPAK@Z");
  gfx.ugm_close = sys_sym(g, "?Close@NUGMAccess@@QAAHXZ");
  gfx.vquery = sys_sym(core, "VirtualQuery");
  gfx.ioctl = sys_sym(core, "DeviceIoControl");
  if (!gfx.surf_ctor || !gfx.surf_dtor || !gfx.surf_open ||
      !gfx.surf_w || !gfx.surf_h || !gfx.surf_front || !gfx.surf_back ||
      !gfx.pix_create || !gfx.pix_delete ||
      !gfx.ugm_ctor || !gfx.ugm_dtor || !gfx.ugm_open || !gfx.ugm_close ||
      !gfx.vquery || !gfx.ioctl) return 0;
  resolved = 1;
  return 1;
}

static void init_obj(gfx_obj *o)
{
  memset(o, 0, sizeof *o);
  for (int i = 0; i < 4; i++) o->guard[i] = OBJ_GUARD;
}

static int obj_intact(const gfx_obj *o)
{
  for (int i = 0; i < 4; i++) {
    if (o->guard[i] != OBJ_GUARD) return 0;
  }
  return 1;
}

static int disjoint_bufs(u32 a, u32 b)
{
  return a && b && !((a | b) & 15u) &&
         a <= 0xFFFFFFFFu - DISP_BYTES && b <= 0xFFFFFFFFu - DISP_BYTES &&
         (a < b ? b - a : a - b) >= DISP_BYTES;
}

static int read_car_surface(u32 *a, u32 *b)
{
  static gfx_obj s __attribute__((aligned(64)));
  init_obj(&s);
  gfx.surf_ctor(s.body);
  int ok = gfx.surf_open(s.body, 1, 0) == 1 && obj_intact(&s) &&
           s.body[2] == 2 && gfx.surf_w(s.body) == DISP_W && gfx.surf_h(s.body) == DISP_H;
  if (ok) {
    u32 front = gfx.surf_front(s.body);
    *a = s.body[8];
    *b = s.body[9];
    ok = disjoint_bufs(*a, *b) && (front == *a || front == *b);
  }
  gfx.surf_dtor(s.body);
  return ok;
}

static int restore_plane(const u32 *saved, const u32 *factory)
{
  u32 cur[2];
  for (int pass = 0; pass < 2; pass++) {
    if (!reg_read(REG_FIRST, &cur[0]) || !reg_read(REG_SECOND, &cur[1])) return 0;
    int changed = 0;
    for (int i = 0; i < 2; i++) {
      if (cur[i] != factory[i] && (cur[i] == saved[0] || cur[i] == saved[1])) {
        cur[i] = factory[i];
        changed = 1;
      }
    }
    if (!changed) return 1;
    if (pass || !reg_write_pair(cur[0], cur[1])) return 0;
  }
  return 0;
}

static int is_writable(const u8 *p, int index)
{
  mem_info m;
  memset(&m, 0, sizeof m);
  u32 addr = (u32)(size_t)p;
  int valid = addr && !(addr & 3u) && addr <= 0xFFFFFFFFu - DISP_BYTES;
  DWORD queried = valid ? gfx.vquery(p, &m, sizeof m) : 0;
  u32 base = (u32)(size_t)m.base, off = addr - base;
  u32 available = addr >= base && off < m.size ? m.size - off : 0;
  int writable = queried && m.state == 0x1000 && !(m.protect & 0x101u) &&
                 (m.protect & 0x44u) && available >= DISP_BYTES;
  if (index >= 0) {
    int alignment_ok = valid && !(addr & 15u);
    int query_ok = queried == sizeof m;
    int mapping_ok = m.state == 0x1000 && available >= DISP_BYTES && (m.type == 0x20000 || m.type == 0x40000);
    int protection_ok = m.protect == 0x04;
    direct_bgra[index] = writable && alignment_ok && query_ok && mapping_ok && protection_ok;
#if IPLAYVIEW_DIAG
    diag_bgra_probe probe = {
      1, writable, direct_bgra[index], alignment_ok, query_ok, mapping_ok, protection_ok,
      addr & 15u, queried, available, m.state, m.type, m.protect
    };
    diag_on_bgra_probe(index, &probe);
#endif
  }
  return writable;
}

void cluster_emergency_restore(void)
{
  stopping = 1;
  __sync_synchronize();
  for (int i = 0; i < 50 && writing_regs; i++) Sleep(2);
  if (owning && dtd_handle) restore_plane(buf_phys, car_phys);
}

static int repair_leftover(void)
{
  wchar_t own_w[320], fix_w[320];
  DWORD n = 0;
  u32 factory[2];
  path_own(own_w);
  if (!ihu_file_exists(own_w)) return OPEN_OK;
  wsprintfW(fix_w, L"%splane.fix", g_data_dir);
  u8 *prev = ihu_file_exists(fix_w) ? ihu_read_file(fix_w, &n) : 0;
  u8 tries = prev && n ? prev[0] : 0;
  if (prev) ihu_free(prev);
  if (tries >= 2) return OPEN_UNSUPPORTED;
  tries++;
  if (!sys_write_file(fix_w, &tries, 1)) return OPEN_TRANSIENT;
  n = 0;
  u32 *saved = ihu_read_file(own_w, &n);
  int done = saved && n != 8;
  if (saved && !done && load_graphics() && open_dtd() && read_car_surface(&factory[0], &factory[1])) {
    done = restore_plane(saved, factory);
  }
  if (saved) ihu_free(saved);
  if (done) done = DeleteFileW(own_w);
  DeleteFileW(fix_w);
  return done ? OPEN_OK : OPEN_TRANSIENT;
}

static void release_surface(void)
{
  wchar_t w[320];
  if (owning) {
    u32 a = 0, b = 0;
    if (read_car_surface(&a, &b)) {
      car_phys[0] = a;
      car_phys[1] = b;
    }
    if (!restore_plane(buf_phys, car_phys)) return;
    Sleep(3 * MIN_FLIP_MS);
    owning = 0;
  }
  if (own_marked) {
    path_own(w);
    DeleteFileW(w);
    own_marked = 0;
  }
  for (int i = 1; i >= 0; i--) {
    if (ugm_opened[i]) gfx.ugm_close(ugm_obj[i].body);
    if (ugm_ctor_done[i]) gfx.ugm_dtor(ugm_obj[i].body);
    if (pixmap[i]) gfx.pix_delete(pixmap[i]);
    ugm_opened[i] = ugm_ctor_done[i] = 0;
    pixmap[i] = 0;
    buf_virt[i] = 0;
    buf_phys[i] = 0;
  }
  __atomic_store_n(&surfaces_in_use, 0, __ATOMIC_RELEASE);
}

int cluster_released(void)
{
  return !__atomic_load_n(&surfaces_in_use, __ATOMIC_ACQUIRE);
}

static int supported_build(void)
{
  return carplay_link > 0 && dipo_bld->sum == 0x4971FD1Fu;
}

static void wait_cluster(u32 ms)
{
  if (worker_event) WaitForSingleObject(worker_event, ms);
  else Sleep(ms);
}

static void wait_repair_retry(void)
{
  // Playback wakeups must not consume the repair budget early.
  u32 start = GetTickCount(), elapsed = 0;
  while (!stopping && elapsed < REPAIR_RETRY_MS) {
    wait_cluster(REPAIR_RETRY_MS - elapsed);
    elapsed = GetTickCount() - start;
  }
}

static int supported_cluster(void)
{
  static u32 setting[64];
  HANDLE dll = sys_load_dll("AppSettingLib.dll");
  void *(*ctor)(void *) = sys_sym(dll, "??0APS_SystemSetting@@QAA@XZ");
  unsigned char (*kind)(void *) = sys_sym(dll, "?GetCombinedInstrument@APS_SharedMemoryCarConfigGetter@@QAAEXZ");
  void (*dtor)(void *) = sys_sym(dll, "??1APS_SystemSetting@@UAA@XZ");
  if (!ctor || !kind || !dtor) {
    diag_set_map_mode(DIAG_MAP_OFF_CLUSTER);
    return OPEN_UNSUPPORTED;
  }
  ctor(setting);
  int k = kind(setting) & 0xFF;
  for (int i = 0; !k && i < 300 && !stopping && (repair_pending || carplay_requested()); i++) {
    Sleep(10);
    k = kind(setting) & 0xFF;
  }
  // Without a provider there may never be another playback session to retry on.
  while (!k && repair_pending && !stopping && supported_build()) {
    wait_repair_retry();
    if (!stopping && supported_build()) k = kind(setting) & 0xFF;
  }
  dtor(setting);
  if (stopping || !k) return OPEN_TRANSIENT;
  if (k != 2) {
    diag_set_map_mode(DIAG_MAP_OFF_CLUSTER);
    return OPEN_UNSUPPORTED;
  }
  return OPEN_OK;
}

static int open_cluster(void)
{
  u32 a = 0, b = 0;
  wchar_t w[320];
  if (!load_graphics()) {
    diag_set_map_mode(DIAG_MAP_OFF_CLUSTER);
    return OPEN_UNSUPPORTED;
  }
  u32 order;
  if (!dtd_handle) set_try_marker(1);
  if (stopping || !open_dtd() || !reg_read(REG_ORDER, &order)) {
    if (!stopping) diag_fail_map_open();
    return OPEN_TRANSIENT;
  }
  if ((order & ORDER_MASK) != ORDER_OURS) return OPEN_HIDDEN;
  set_try_marker(1);
  if (!read_car_surface(&car_phys[0], &car_phys[1]) ||
      !reg_read(REG_FIRST, &a) || !reg_read(REG_SECOND, &b) || a != car_phys[0] || b != car_phys[1]) {
    diag_fail_map_open();
    return OPEN_TRANSIENT;
  }
  for (int i = 0; i < 2; i++) {
    gfx_surface s;
    u32 va = 0;
    memset(&s, 0, sizeof s);
    pixmap[i] = gfx.pix_create(DISP_W, DISP_H, &s);
    if (!pixmap[i]) {
      diag_fail_map_open();
      return OPEN_TRANSIENT;
    }
    buf_phys[i] = gfx.surf_back(pixmap[i]);
    init_obj(&ugm_obj[i]);
    gfx.ugm_ctor(ugm_obj[i].body);
    ugm_ctor_done[i] = 1;
    ugm_opened[i] = gfx.ugm_open(ugm_obj[i].body, buf_phys[i], DISP_BYTES, &va) == 1;
    if (!obj_intact(&ugm_obj[i]) || !ugm_opened[i] || !is_writable((u8 *)(size_t)va, i)) {
      int permanent = !obj_intact(&ugm_obj[i]) || ugm_opened[i];
      diag_fail_map_open();
      if (permanent) diag_set_map_mode(DIAG_MAP_OFF_FAILED);
      return permanent ? OPEN_UNSUPPORTED : OPEN_TRANSIENT;
    }
    buf_virt[i] = (u8 *)(size_t)va;
  }
  if (!disjoint_bufs(buf_phys[0], buf_phys[1]) ||
      !disjoint_bufs(buf_phys[0], a) || !disjoint_bufs(buf_phys[0], b) ||
      !disjoint_bufs(buf_phys[1], a) || !disjoint_bufs(buf_phys[1], b)) {
    diag_fail_map_open();
    diag_set_map_mode(DIAG_MAP_OFF_FAILED);
    return OPEN_UNSUPPORTED;
  }
  for (int i = 0; i < 2; i++) {
    sys_zero(buf_virt[i], MAP_TOP * DISP_W * 4);
    sys_zero(buf_virt[i] + (MAP_TOP + MAP_H) * DISP_W * 4, (DISP_H - MAP_TOP - MAP_H) * DISP_W * 4);
  }
  path_own(w);
  if (!sys_write_file(w, buf_phys, sizeof buf_phys)) {
    diag_fail_map_open();
    DeleteFileW(w);
    return OPEN_TRANSIENT;
  }
  own_marked = 1;
  frame_count = 0;
  buf_idx = 0;
  return OPEN_OK;
}

static void draw_map(const soft_picture *p)
{
  static u32 rows[DISP_W * 2] __attribute__((aligned(64)));
  u32 *dst = (u32 *)(void *)buf_virt[buf_idx] + DISP_W * MAP_TOP;
  for (int r = 0; r < MAP_H; r += 2, dst += DISP_W * 2) {
    u32 *out = direct_bgra[buf_idx] ? dst : rows;
    const u8 *y = p->y + r * p->row;
    int offset = (r / 2) * p->uv_row;
    map_rows_to_bgra(out, out + DISP_W, y, y + p->row, p->u + offset, p->v + offset, DISP_W);
    if (out != dst) sys_copy(dst, rows, sizeof rows);
  }
}

static void close_cluster(void)
{
  diag_map_reset_interval();
  if (dev_state < 0 && owning) release_surface();
  if (dev_state <= 0) return;
  release_surface();
  set_try_marker(0);
  dev_state = owning ? DEV_PERMANENT_FAIL : DEV_IDLE;
}

static int fail_cluster(void)
{
  diag_fail_map();
  diag_set_map_mode(DIAG_MAP_OFF_FAILED);
  diag_map_reset_interval();
  release_surface();
  set_try_marker(0);
  dev_state = DEV_PERMANENT_FAIL;
  return 0;
}

static int current(u32 token, u32 captured)
{
  return !stopping && carplay_is_showing() && carplay_link == CARPLAY_LINK_PHONE &&
         token == __atomic_load_n(&generation, __ATOMIC_ACQUIRE) && GetTickCount() - captured < MAP_STALE_MS;
}

static int submit_frame(const map_picture *p, u32 token)
{
  last_flip_start = GetTickCount();
  u64 start = diag_now();
  draw_map(&p->image);
  u64 converted = diag_now();
  u32 a, b, order;
  if (!reg_read(REG_FIRST, &a) || !reg_read(REG_SECOND, &b) || !reg_read(REG_ORDER, &order)) return fail_cluster();
  if ((order & ORDER_MASK) != ORDER_OURS ||
      (owning ? a != buf_phys[buf_idx ^ 1] || b != a : a != car_phys[0] || b != car_phys[1])) {
    close_cluster();
    if (dev_state == DEV_IDLE) diag_set_map_mode(DIAG_MAP_UNKNOWN);
    return 0;
  }
  writing_regs = 1;
  __sync_synchronize();
  if (!current(token, p->captured)) {
    writing_regs = 0;
    diag_map_cancelled();
    close_cluster();
    return 0;
  }
  owning = 1;
  int ok = reg_write_pair(buf_phys[buf_idx], buf_phys[buf_idx]);
  __sync_synchronize();
  writing_regs = 0;
  if (!ok) return fail_cluster();
  if (!current(token, p->captured)) {
    diag_map_cancelled();
    close_cluster();
    return 0;
  }
  diag_on_map_flip(p->read_at, p->decoded_at, start, converted, diag_now(), direct_bgra[buf_idx]);
  buf_idx ^= 1;
  if (++frame_count == 30) set_try_marker(0);
  return 1;
}

void cluster_wake(void)
{
  __atomic_add_fetch(&generation, 1, __ATOMIC_RELEASE);
  if (worker_event) SetEvent(worker_event);
}

void cluster_disconnect(void)
{
  __atomic_add_fetch(&disconnects, 1, __ATOMIC_RELEASE);
  cluster_wake();
}

static int load_stage(u32 now, int disconnected)
{
  static u32 since;
  static int stage, waiting;
  if (disconnected || carplay_link != CARPLAY_LINK_PHONE) stage = waiting = 0;
  if (!carplay_is_showing() || decoder_backlog() <= 10) waiting = 0;
  else if (!waiting) {
    since = now;
    waiting = 1;
  } else if (stage < 2 && now - since >= (stage ? 300u : 100u)) {
    stage++;
    since = now;
    diag_set_map_mode(DIAG_MAP_OFF_LOAD);
  }
  return stage;
}

static int start_surface(u32 token, u32 captured)
{
  static int attempts;
  if (dev_state != DEV_IDLE) return 0;
  __atomic_store_n(&surfaces_in_use, 1, __ATOMIC_SEQ_CST);
  if (!current(token, captured)) {
    release_surface();
    return 0;
  }
  int result = open_cluster();
  if (result == OPEN_OK) {
    attempts = 0;
    dev_state = DEV_ACTIVE;
    return OPEN_OK;
  }
  release_surface();
  set_try_marker(0);
  if (result == OPEN_HIDDEN) return OPEN_HIDDEN;
  if (result == OPEN_UNSUPPORTED || ++attempts > MAX_OPEN_RETRIES) {
    dev_state = DEV_PERMANENT_FAIL;
    diag_set_map_mode(DIAG_MAP_OFF_FAILED);
  } else dev_state = DEV_RETRY_WAIT;
  return 0;
}

static DWORD cluster_thread(void *unused)
{
  int supported = 0, opened = 0, pending = 0;
  u32 token = 0, displayed = 0, session = 0;
  map_picture frame = {0};
  (void)unused;
  sys_touch_stack(16);
  int retries = 0;
  while (repair_pending && !stopping) {
    while (!stopping && (carplay_link == CARPLAY_LINK_NONE || carplay_link == CARPLAY_LINK_RIVAL)) wait_cluster(250);
    if (stopping || !supported_build()) break;
    supported = supported_cluster();
    if (stopping || supported == OPEN_UNSUPPORTED) break;
    if (supported != OPEN_OK || !supported_build()) continue;
    int result = repair_leftover();
    if (dtd_handle) CloseHandle(dtd_handle);
    dtd_handle = 0;
    repair_pending = result != OPEN_OK;
    if (!repair_pending) break;
    if (result == OPEN_UNSUPPORTED || ++retries > MAX_OPEN_RETRIES) {
      diag_set_map_mode(DIAG_MAP_OFF_HELD);
      break;
    }
    wait_repair_retry();
  }
  while (!stopping && playback && !repair_pending) {
    u32 now = GetTickCount();
    u32 serial = __atomic_load_n(&disconnects, __ATOMIC_ACQUIRE);
    int stage = load_stage(now, session != serial);
    if (session != serial) {
      session = serial;
      if (dev_state == DEV_ACTIVE) close_cluster();
      if (opened) map_close();
      pending = opened = 0;
    }
    int visible = carplay_is_showing();
    int eligible = (visible || carplay_is_connecting()) && supported_build();
    if (!eligible || stage == 2 || dev_state < 0) {
      if (dev_state == DEV_ACTIVE || owning) close_cluster();
      if (opened) map_close();
      pending = opened = 0;
      if (dev_state == DEV_PERMANENT_FAIL && !owning) break;
      if (!eligible && dev_state == DEV_RETRY_WAIT) dev_state = DEV_IDLE;
      wait_cluster(owning ? 100 : 500);
      continue;
    }
    if (supported != OPEN_OK) {
      supported = supported_cluster();
      if (supported == OPEN_UNSUPPORTED) break;
      if (supported != OPEN_OK) {
        dev_state = DEV_RETRY_WAIT;
        continue;
      }
    }
    if (!opened) {
      if (!map_open(worker_event)) {
        wait_cluster(500);
        continue;
      }
      opened = 1;
    }
    u32 epoch = __atomic_load_n(&generation, __ATOMIC_ACQUIRE);
    if (token != epoch || stage || !visible) {
      if (dev_state == DEV_ACTIVE) close_cluster();
      pending = 0;
      token = epoch;
    }
    if (dev_state == DEV_ACTIVE && now - displayed >= MAP_STALE_MS) {
      close_cluster();
      diag_set_map_mode(DIAG_MAP_UNKNOWN);
      map_reset();
      pending = 0;
    }
    // Either close above may still own the old buffers. Retry cleanup first.
    if (dev_state < 0) continue;
    int result = map_next(&frame);
    if (result == MAP_LOST) {
      if (dev_state == DEV_ACTIVE) {
        close_cluster();
        diag_set_map_mode(DIAG_MAP_UNKNOWN);
      }
      map_reset();
      pending = 0;
      wait_cluster(20);
      continue;
    }
    if (result == MAP_PICTURE) {
      if (pending) diag_superseded_map(1);
      pending = visible && !stage && current(token, frame.captured);
    }
    now = GetTickCount();
    if (pending && (dev_state == DEV_IDLE || now - last_flip_start >= CADENCE_MS)) {
      pending = 0;
      if (current(token, frame.captured)) {
        int state = dev_state == DEV_ACTIVE ? OPEN_OK : start_surface(token, frame.captured);
        if (state == OPEN_HIDDEN) pending = 1;
        else if (state == OPEN_OK && submit_frame(&frame, token)) displayed = frame.captured;
      }
    }
    if (result == MAP_EMPTY) {
      u32 delay = visible ? 50 : 250;
      if (pending && now - last_flip_start < CADENCE_MS) delay = CADENCE_MS - (now - last_flip_start);
      wait_cluster(delay);
    }
  }
  close_cluster();
  map_close();
  for (int attempt = 0; owning && attempt < 3; attempt++) {
    Sleep(20);
    close_cluster();
  }
  if (dtd_handle) {
    CloseHandle(dtd_handle);
    dtd_handle = 0;
  }
  worker_done = 1;
  return 0;
}

void cluster_init(void)
{
  wchar_t w[320];
  path_own(w);
  repair_pending = ihu_file_exists(w);
  path_try(w);
  held = ihu_file_exists(w);
  playback = !held && navigation.open && navigation.read && navigation.close;
  if (held) diag_set_map_mode(DIAG_MAP_OFF_HELD);
  else if (!playback) diag_set_map_mode(DIAG_MAP_OFF_SOURCE);
  if (!repair_pending && !playback) return;
  worker_event = CreateEventW(0, 0, 0, 0);
  if (worker_event && sys_spawn_thread(cluster_thread, 0, 512 * 1024, 253)) worker_started = 1;
  else {
    if (worker_event) CloseHandle(worker_event);
    worker_event = 0;
    diag_set_map_mode(DIAG_MAP_OFF_FAILED);
  }
}

int cluster_shutdown(u32 start)
{
  stopping = 1;
  __sync_synchronize();
  cluster_wake();
  while (worker_started && !worker_done && GetTickCount() - start < 4000) Sleep(20);
  if (worker_started && !worker_done) {
    cluster_emergency_restore();
    return 0;
  }
  if (held) {
    wchar_t w[320];
    path_own(w);
    if (!ihu_file_exists(w)) {
      path_try(w);
      DeleteFileW(w);
      held = 0;
    }
  }
  return !owning;
}
