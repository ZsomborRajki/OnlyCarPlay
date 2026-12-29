#include "app.h"

enum {
  DISP_W = 640,
  DISP_H = 480,
  DISP_BYTES = DISP_W * DISP_H * 4,
  REG_FIRST = 0x1B6,
  REG_SECOND = 0x1B7,
  REG_ORDER = 0x27D,
  ORDER_MASK = 0xF0,
  ORDER_OURS = 0x20,
  IOCTL_READ = (int)0x8000000Cu,
  IOCTL_WRITE = (int)0x80000008u,
  IOCTL_VER = 0x12090003,
  OBJ_BYTES = 0x400,
  MAX_RECLAIMS = 10,
  MIN_FLIP_MS = 20,
  CADENCE_MS = 66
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
  void (*surf_show)(void *, int);
  int (*surf_w)(void *);
  int (*surf_h)(void *);
  u32 (*surf_front)(void *);
  u32 (*surf_back)(void *);
  void *(*pix_create)(int, int, gfx_surface *);
  int (*pix_delete)(void *);
  void (*surf_info)(int, unsigned, gfx_surface *);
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
static volatile int enabled = 1;
static u32 preferences = (1u << 16) | 32;
static u32 saved_preferences;
enum { CFG_PRIMARY, CFG_NEXT, CFG_BACKUP, CFG_SLOTS };
static int saved_slot = -1;
static HANDLE save_event;
static int save_started, save_pending, save_stop, save_result;
static volatile u32 cfg_rev;
static volatile int dev_state, held, worker_started, worker_done;
static int buf_idx, uncovered, try_marked, own_marked;
static u32 frame_count, reclaim_count, last_flip_at;

static void path_try(wchar_t *w) { wsprintfW(w, L"%splane.try", g_data_dir); }
static void path_own(wchar_t *w) { wsprintfW(w, L"%splane.own", g_data_dir); }

static void path_cfg(wchar_t *w, int slot)
{
  const wchar_t *name = slot == CFG_PRIMARY ? L"cluster.cfg" :
                        slot == CFG_NEXT ? L"cluster.next" : L"cluster.bak";
  wsprintfW(w, L"%s%s", g_data_dir, name);
}

static int next_slot(int slot)
{
  return (slot + 1) % CFG_SLOTS;
}

static void set_try_marker(int on)
{
  wchar_t w[320];
  if (on == try_marked) return;
  try_marked = on;
  path_try(w);
  if (on) sys_write_file(w, "1", 1);
  else DeleteFileW(w);
}

static u32 config_snapshot(void)
{
  return __atomic_load_n(&preferences, __ATOMIC_ACQUIRE);
}

static int write_config(u32 value)
{
  wchar_t path[320];
  int target = saved_slot < 0 ? CFG_NEXT : next_slot(saved_slot);
  u8 cfg[3] = { (u8)(value >> 16), (u8)(value >> 8), (u8)value };
  path_cfg(path, target);
  if (!sys_write_file(path, cfg, sizeof cfg)) {
    if (saved_slot < 0) DeleteFileW(path);
    return 0;
  }
  if (saved_slot >= 0) {
    path_cfg(path, saved_slot);
    if (!DeleteFileW(path)) return 0;
  }
  saved_slot = target;
  return 1;
}

static DWORD save_thread(void *unused)
{
  u32 saved = __atomic_load_n(&saved_preferences, __ATOMIC_ACQUIRE);
  (void)unused;
  sys_touch_stack(3);
  for (;;) {
    WaitForSingleObject(save_event, INFINITE);
    int final = __atomic_load_n(&save_stop, __ATOMIC_ACQUIRE);
    if (!final) Sleep(100);
    for (int attempt = 0; attempt < 3; attempt++) {
      if (attempt) Sleep(100);
      u32 value = config_snapshot();
      if (value == saved) break;
      if (!write_config(value)) continue;
      saved = value;
      __atomic_store_n(&saved_preferences, saved, __ATOMIC_RELEASE);
      break;
    }
    if (final) {
      __atomic_store_n(&save_result, saved == config_snapshot() ? 1 : -1, __ATOMIC_RELEASE);
      return 0;
    }
  }
}

static void wake_writer(void)
{
  if (!save_event) save_event = CreateEventW(0, 0, 0, 0);
  if (!save_event) return;
  if (!save_started) save_started = sys_spawn_thread(save_thread, 0, 32 * 1024, 254);
  if (save_started) SetEvent(save_event);
}

void cluster_settings_closed(void)
{
  if (save_pending && config_snapshot() != __atomic_load_n(&saved_preferences, __ATOMIC_ACQUIRE))
    wake_writer();
}

static void update_config(int mode, int trim)
{
  u32 next = ((u32)enabled << 16) | ((u32)mode << 8) | (u32)trim;
  if (next == config_snapshot()) return;
  __atomic_store_n(&preferences, next, __ATOMIC_RELEASE);
  save_pending = 1;
  wake_writer();
}

static int read_config(int slot, u32 *value)
{
  wchar_t path[320];
  path_cfg(path, slot);
  DWORD n = 0;
  if (!ihu_file_exists(path)) return 0;
  u8 *raw = ihu_read_file(path, &n);
  if (!raw) return 0;
  int valid = (n == 3 || (slot == CFG_PRIMARY && n == 2)) && raw[0] <= 1 && raw[1] < 4 &&
              (n == 2 || raw[2] <= 140);
  if (valid) *value = ((u32)raw[0] << 16) | (n == 2 ? 32 : ((u32)raw[1] << 8) | (raw[2] & ~1u));
  ihu_free(raw);
  return valid;
}

static void load_config(void)
{
  u32 values[CFG_SLOTS];
  int valid[CFG_SLOTS];
  for (int i = 0; i < CFG_SLOTS; i++) valid[i] = read_config(i, &values[i]);
  for (int i = 0; i < CFG_SLOTS; i++) {
    if (!valid[i]) continue;
    saved_slot = i;
    if (valid[next_slot(i)]) break;
  }
  if (saved_slot >= 0) {
    preferences = values[saved_slot];
    enabled = preferences >> 16;
  }
  saved_preferences = preferences;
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
  if (resolved) return resolved > 0;
  resolved = -1;
  HANDLE g = sys_load_dll("GraphicsLib.dll");
  HANDLE core = sys_load_dll("coredll.dll");
  if (!g || !core) return 0;
  gfx.surf_ctor = sys_sym(g, "??0NPrimarySurface@@QAA@XZ");
  gfx.surf_dtor = sys_sym(g, "??1NPrimarySurface@@UAA@XZ");
  gfx.surf_open = sys_sym(g, "?Open@NPrimarySurface@@QAAHHH@Z");
  gfx.surf_show = sys_sym(g, "?Show@NPrimarySurface@@QAAXH@Z");
  gfx.surf_w = sys_sym(g, "?GetWidth@NSurface@@QAAHXZ");
  gfx.surf_h = sys_sym(g, "?GetHeight@NSurface@@QAAHXZ");
  gfx.surf_front = sys_sym(g, "?GetCurrentDisplayingAddress@NSurface@@QAAKXZ");
  gfx.surf_back = sys_sym(g, "?GetCurrent3DRenderAddress@NSurface@@QAAKXZ");
  gfx.pix_create = sys_sym(g, "NGFX_CreatePixmapSurface");
  gfx.pix_delete = sys_sym(g, "NGFX_DeletePixmapSurface");
  gfx.surf_info = sys_sym(g, "NGFX_GetSurfaceInfo");
  gfx.ugm_ctor = sys_sym(g, "??0NUGMAccess@@QAA@XZ");
  gfx.ugm_dtor = sys_sym(g, "??1NUGMAccess@@UAA@XZ");
  gfx.ugm_open = sys_sym(g, "?Open@NUGMAccess@@QAAHKKPAK@Z");
  gfx.ugm_close = sys_sym(g, "?Close@NUGMAccess@@QAAHXZ");
  gfx.vquery = sys_sym(core, "VirtualQuery");
  gfx.ioctl = sys_sym(core, "DeviceIoControl");
  if (!gfx.surf_ctor || !gfx.surf_dtor || !gfx.surf_open || !gfx.surf_show ||
      !gfx.surf_w || !gfx.surf_h || !gfx.surf_front || !gfx.surf_back ||
      !gfx.pix_create || !gfx.pix_delete || !gfx.surf_info ||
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

static int read_car_surface(u32 *a, u32 *b, int show)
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
  if (ok && show) gfx.surf_show(s.body, -1);
  gfx.surf_dtor(s.body);
  return ok;
}

static int is_our_addr(u32 a)
{
  return a && (a == buf_phys[0] || a == buf_phys[1]);
}

static int is_writable(const u8 *p, int *direct)
{
  mem_info m;
  memset(&m, 0, sizeof m);
  u32 addr = (u32)(size_t)p;
  if (!addr || (addr & 3u) || addr > 0xFFFFFFFFu - DISP_BYTES) return 0;
  DWORD queried = gfx.vquery(p, &m, sizeof m);
  if (!queried || addr < (u32)(size_t)m.base) return 0;
  if (m.state != 0x1000 || (m.protect & 0x101u) || !(m.protect & 0x44u)) return 0;
  u32 off = addr - (u32)(size_t)m.base;
#if IPLAYVIEW_DIRECT_BGRA
  if (direct) *direct = queried == sizeof m && !(addr & 15u) && m.protect == 0x04 &&
                        (m.type == 0x20000 || m.type == 0x40000);
#else
  (void)direct;
#endif
  return off < m.size && DISP_BYTES <= m.size - off;
}

void cluster_emergency_restore(void)
{
  u32 a = 0, b = 0;
  stopping = 1;
  __sync_synchronize();
  for (int i = 0; i < 50 && writing_regs; i++) Sleep(2);
  if (!owning || !dtd_handle) return;
  int known = reg_read(REG_FIRST, &a) && reg_read(REG_SECOND, &b);
  if (!known || is_our_addr(a) || is_our_addr(b)) reg_write_pair(car_phys[0], car_phys[1]);
}

static void repair_leftover(void)
{
  wchar_t own_w[320], fix_w[320];
  DWORD n = 0;
  u32 a = 0, b = 0, cur[2];
  path_own(own_w);
  if (!ihu_file_exists(own_w)) return;
  wsprintfW(fix_w, L"%splane.fix", g_data_dir);
  u8 *prev = ihu_file_exists(fix_w) ? ihu_read_file(fix_w, &n) : 0;
  u8 tries = prev && n ? prev[0] : 0;
  if (prev) ihu_free(prev);
  if (tries >= 2) {
    DeleteFileW(own_w);
    DeleteFileW(fix_w);
    return;
  }
  tries++;
  sys_write_file(fix_w, &tries, 1);
  n = 0;
  u32 *saved = ihu_read_file(own_w, &n);
  int done = saved && n != 8;
  if (saved && !done && load_graphics() && open_dtd() && read_car_surface(&a, &b, 0) &&
      reg_read(REG_FIRST, &cur[0]) && reg_read(REG_SECOND, &cur[1])) {
    int left = (cur[0] == saved[0] || cur[0] == saved[1]) &&
               (cur[1] == saved[0] || cur[1] == saved[1]) &&
               !(cur[0] == a && cur[1] == b);
    done = !left || reg_write_pair(a, b);
  }
  if (saved) ihu_free(saved);
  if (done) DeleteFileW(own_w);
  DeleteFileW(fix_w);
}

static void release_surface(void)
{
  wchar_t w[320];
  if (owning) {
    u32 a = 0, b = 0;
    int known = reg_read(REG_FIRST, &a) && reg_read(REG_SECOND, &b);
    if (!known || is_our_addr(a) || is_our_addr(b)) {
      if (read_car_surface(&a, &b, 0)) {
        car_phys[0] = a;
        car_phys[1] = b;
      }
      gfx_surface info;
      memset(&info, 0, sizeof info);
      if (uncovered) gfx.surf_info(0, 1, &info);
      if (uncovered && info.w == DISP_W && info.h == DISP_H &&
          is_writable((u8 *)(size_t)info.shown, 0) && is_writable((u8 *)(size_t)info.back, 0)) {
        sys_zero((void *)(size_t)info.shown, DISP_BYTES);
        sys_zero((void *)(size_t)info.back, DISP_BYTES);
      }
      if (!reg_write_pair(car_phys[0], car_phys[1])) return;
    }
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
  uncovered = 0;
}

static int supported_cluster(void)
{
  static u32 setting[64];
  HANDLE dll = sys_load_dll("AppSettingLib.dll");
  void *(*ctor)(void *) = sys_sym(dll, "??0APS_SystemSetting@@QAA@XZ");
  unsigned char (*kind)(void *) = sys_sym(dll, "?GetCombinedInstrument@APS_SharedMemoryCarConfigGetter@@QAAEXZ");
  void (*dtor)(void *) = sys_sym(dll, "??1APS_SystemSetting@@UAA@XZ");
  if (!ctor || !kind || !dtor) return 0;
  ctor(setting);
  int k = kind(setting) & 0xFF;
  if (!k) set_try_marker(0);
  for (int i = 0; !k && i < 300 && !stopping && enabled; i++) {
    Sleep(10);
    k = kind(setting) & 0xFF;
  }
  dtor(setting);
  if (stopping || !enabled) return 0;
  set_try_marker(1);
  return k == 2;
}

static int open_cluster(void)
{
  u32 a = 0, b = 0;
  wchar_t w[320];
  if (!load_graphics()) return 0;
  set_try_marker(1);
  if (!supported_cluster()) {
    release_surface();
    return 0;
  }
  if (stopping || !enabled || !open_dtd()) return 0;
  if (!read_car_surface(&car_phys[0], &car_phys[1], 0)) {
    release_surface();
    return 0;
  }
  if (!reg_read(REG_FIRST, &a) || !reg_read(REG_SECOND, &b) || a != car_phys[0] || b != car_phys[1]) {
    release_surface();
    return 0;
  }
  for (int i = 0; i < 2; i++) {
    gfx_surface s;
    u32 va = 0;
    memset(&s, 0, sizeof s);
    pixmap[i] = gfx.pix_create(DISP_W, DISP_H, &s);
    if (!pixmap[i]) {
      release_surface();
      return 0;
    }
    buf_phys[i] = gfx.surf_back(pixmap[i]);
    init_obj(&ugm_obj[i]);
    gfx.ugm_ctor(ugm_obj[i].body);
    ugm_ctor_done[i] = 1;
    ugm_opened[i] = gfx.ugm_open(ugm_obj[i].body, buf_phys[i], DISP_BYTES, &va) == 1;
    if (!obj_intact(&ugm_obj[i]) || !ugm_opened[i] || !is_writable((u8 *)(size_t)va, &direct_bgra[i])) {
      release_surface();
      return 0;
    }
    buf_virt[i] = (u8 *)(size_t)va;
  }
  if (!disjoint_bufs(buf_phys[0], buf_phys[1]) ||
      !disjoint_bufs(buf_phys[0], a) || !disjoint_bufs(buf_phys[0], b) ||
      !disjoint_bufs(buf_phys[1], a) || !disjoint_bufs(buf_phys[1], b)) {
    release_surface();
    return 0;
  }
  path_own(w);
  if (!sys_write_file(w, buf_phys, sizeof buf_phys)) {
    DeleteFileW(w);
    release_surface();
    return 0;
  }
  own_marked = 1;
  frame_count = reclaim_count = 0;
  buf_idx = 0;
  last_flip_at = GetTickCount() - MIN_FLIP_MS;
  return 1;
}

static inline void render_row(u8 *dst, const u8 *y, const u8 *uv, int direct)
{
  static u32 row_bgra[DISP_W] __attribute__((aligned(64)));
  nv12_row_to_bgra(direct ? (u32 *)(void *)dst : row_bgra, y, uv, DISP_W);
  if (!direct) sys_copy(dst, row_bgra, sizeof row_bgra);
}

static void render_nv12(u8 *dst, const u8 *y, const u8 *uv, int w, int h, int pitch, int direct)
{
  static const u16 mode_w[4] = { 748, 704, 640, 748 };
  static const u16 mode_h[4] = { 560, 528, 480, 620 };
  static u8 scaled_y[DISP_W] __attribute__((aligned(64)));
  static u8 scaled_uv[DISP_W] __attribute__((aligned(64)));
  static u16 map_y[DISP_W], map_uv[DISP_W / 2];
  static int map_src_w;
#if IPLAYVIEW_NEON_SCALE
  static nv12_lookup lookup_y[DISP_W / 16], lookup_uv[DISP_W / 16];
  static int use_lookups;
#endif
  u32 cfg = config_snapshot();
  int mode = (cfg >> 8) & 3;
  int src_w = mode_w[mode];
  int src_h = mode_h[mode];
  if (src_w > w) src_w = w;
  if (src_h > h) src_h = h;
  int left = ((w - src_w) / 2) & ~1;
  int max_trim = h - src_h;
  int trim = (u8)cfg;
  if (trim > max_trim) trim = max_trim;
  int top = (h - src_h - trim) & ~1;
  if (top < 0) top = 0;
  if (src_w == DISP_W && src_h == DISP_H) {
    for (int r = 0; r < DISP_H; r++, dst += DISP_W * 4) {
      render_row(dst, y + (top + r) * pitch + left, uv + ((top + r) / 2) * pitch + left, direct);
    }
    return;
  }
  if (map_src_w != src_w) {
    for (int x = 0; x < DISP_W; x++) map_y[x] = (u16)((x * src_w) / DISP_W);
    for (int x = 0; x < DISP_W / 2; x++) map_uv[x] = (u16)((x * (src_w / 2)) / (DISP_W / 2));
#if IPLAYVIEW_NEON_SCALE
    use_lookups = nv12_build_lookups(lookup_y, lookup_uv, map_y, map_uv, src_w, DISP_W);
#endif
    map_src_w = src_w;
  }
  int prev_uv = -1;
  u16 *scaled_uv16 = (u16 *)(void *)scaled_uv;
  for (int r = 0; r < DISP_H; r++, dst += DISP_W * 4) {
    int sy = top + (r * src_h) / DISP_H;
    const u8 *yr = y + sy * pitch + left;
#if IPLAYVIEW_NEON_SCALE
    if (use_lookups) nv12_scale_row(scaled_y, yr, lookup_y, DISP_W);
    else
#endif
    for (int x = 0; x < DISP_W; x++) scaled_y[x] = yr[map_y[x]];
    int uv_row = sy >> 1;
    if (uv_row != prev_uv) {
      const u8 *uvr = uv + uv_row * pitch + left;
#if IPLAYVIEW_NEON_SCALE
      if (use_lookups) nv12_scale_row(scaled_uv, uvr, lookup_uv, DISP_W);
      else
#endif
      if (!((size_t)uvr & 1u)) {
        const u16 *uvr16 = (const u16 *)(const void *)uvr;
        for (int x = 0; x < DISP_W / 2; x++) scaled_uv16[x] = uvr16[map_uv[x]];
      } else {
        for (int x = 0; x < DISP_W / 2; x++) {
          u32 u = (u32)map_uv[x] * 2u;
          scaled_uv[2 * x] = uvr[u];
          scaled_uv[2 * x + 1] = uvr[u + 1];
        }
      }
      prev_uv = uv_row;
    }
    render_row(dst, scaled_y, scaled_uv, direct);
  }
}

static void close_cluster(void)
{
  if (dev_state < 0 && owning) release_surface();
  if (dev_state <= 0) return;
  release_surface();
  set_try_marker(0);
  dev_state = owning ? -1 : 0;
}

static int fail_cluster(void)
{
  release_surface();
  set_try_marker(0);
  dev_state = -1;
  return 0;
}

static int mirror_visible(int w, int h)
{
  return !stopping && enabled && carplay_is_showing() && w == carplay_w && h == carplay_h;
}

static int submit_frame(mirror_generation generation, int w, int h)
{
  u32 a = 0, b = 0, order = 0;
  if (!reg_read(REG_FIRST, &a) || !reg_read(REG_SECOND, &b) || !reg_read(REG_ORDER, &order)) return fail_cluster();
  if (owning && !(is_our_addr(a) && is_our_addr(b))) {
    u32 cur[2] = { 0, 0 };
    if (!read_car_surface(&cur[0], &cur[1], 0) || a != cur[0] || b != cur[1]) return fail_cluster();
    if (++reclaim_count > MAX_RECLAIMS) return fail_cluster();
    car_phys[0] = a;
    car_phys[1] = b;
  }
  if (!owning && (a != car_phys[0] || b != car_phys[1])) return fail_cluster();
  if (!mirror_visible(w, h) || !decoder_begin_mirror_flip(generation, buf_virt[buf_idx], DISP_BYTES)) {
    close_cluster();
    return 0;
  }
  writing_regs = 1;
  __sync_synchronize();
  if (!mirror_visible(w, h)) {
    writing_regs = 0;
    decoder_end_mirror_flip();
    close_cluster();
    return 0;
  }
  owning = 1;
  int ok = reg_write_pair(buf_phys[buf_idx], buf_phys[buf_idx]);
  __sync_synchronize();
  writing_regs = 0;
  int current = decoder_end_mirror_flip();
  if (!ok) return fail_cluster();
  if (!current || !mirror_visible(w, h)) {
    close_cluster();
    return 0;
  }
  last_flip_at = GetTickCount();
  buf_idx ^= 1;
  if ((order & ORDER_MASK) != ORDER_OURS) {
    if (order & ORDER_MASK) return fail_cluster();
    uncovered = 1;
    if (!read_car_surface(&a, &b, 1)) return fail_cluster();
  }
  if (++frame_count == 30) set_try_marker(0);
  return 1;
}

void cluster_wake(void)
{
  if (worker_event) SetEvent(worker_event);
}

static void wait_cluster(u32 ms)
{
  if (worker_event) WaitForSingleObject(worker_event, ms);
  else Sleep(ms);
}

static DWORD cluster_thread(void *unused)
{
  u32 seq = 0, seen_rev = 0, deadline = GetTickCount();
  (void)unused;
  sys_touch_stack(6);
  while (!stopping) {
    if (!enabled || !carplay_is_showing() || held || dev_state < 0) {
      if (dev_state > 0 || (dev_state < 0 && owning)) close_cluster();
      seq = 0;
      seen_rev = cfg_rev;
      wait_cluster(100);
      deadline = GetTickCount();
      continue;
    }
    u32 start = GetTickCount();
    if ((int)(deadline - start) > 0) {
      wait_cluster(deadline - start);
      continue;
    }
    if (seen_rev != cfg_rev) {
      seen_rev = cfg_rev;
      seq = decoder_frames - 1u;
    }
    const u8 *uv = 0;
    int w = 0, h = 0, pitch = 0;
    u32 next_seq = seq;
    const u8 *y = decoder_take_mirror(&uv, &w, &h, &pitch, &next_seq, worker_event);
    if (y && !dev_state && w >= DISP_W && h >= DISP_H) {
      decoder_release_mirror();
      if (stopping || !enabled || !carplay_is_showing()) continue;
      if (open_cluster()) {
        dev_state = 1;
        deadline = GetTickCount();
      } else {
        set_try_marker(0);
        if (enabled && !stopping) {
          dev_state = -1;
          enabled = 0;
        }
      }
      continue;
    }
    seq = next_seq;
    if (y) {
      int render = !held && dev_state > 0 && !stopping && enabled && w >= DISP_W && h >= DISP_H;
      if (render) render_nv12(buf_virt[buf_idx], y, uv, w, h, pitch, direct_bgra[buf_idx]);
      mirror_generation generation = decoder_release_mirror();
      if (stopping || !enabled) close_cluster();
      else if (render && !submit_frame(generation, w, h) && dev_state < 0) enabled = 0;
      u32 end = GetTickCount();
      deadline += ((end - deadline) / CADENCE_MS + 1u) * CADENCE_MS;
      if (frame_count && deadline - last_flip_at < MIN_FLIP_MS) deadline += CADENCE_MS;
    } else {
      wait_cluster(20);
      deadline = GetTickCount();
    }
  }
  close_cluster();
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

static void ensure_worker(void)
{
  if (worker_started) return;
  if (!worker_event) worker_event = CreateEventW(0, 0, 0, 0);
  if (!sys_spawn_thread(cluster_thread, 0, 64 * 1024, 253)) {
    dev_state = -1;
    return;
  }
  worker_started = 1;
}

void cluster_init(void)
{
  wchar_t w[320];
  path_try(w);
  if (ihu_file_exists(w)) held = try_marked = 1;
  repair_leftover();
  load_config();
  if (enabled && !held) ensure_worker();
}

void cluster_set_enabled(int on)
{
  if (stopping) return;
  if (!on) {
    enabled = 0;
    cluster_wake();
    if (dev_state < 0 && !owning) dev_state = 0;
    update_config(cluster_get_mode(), cluster_get_trim());
    return;
  }
  if (held) {
    wchar_t w[320];
    path_try(w);
    DeleteFileW(w);
    try_marked = 0;
    held = 0;
  }
  if (dev_state < 0 && !owning) dev_state = 0;
  ensure_worker();
  if (dev_state >= 0) {
    enabled = 1;
    cluster_wake();
    update_config(cluster_get_mode(), cluster_get_trim());
  }
}

int cluster_status(void)
{
  if (held) return -2;
  if (dev_state < 0) return -1;
  if (!enabled) return 0;
  return dev_state > 0 && owning ? 2 : 1;
}

void cluster_set_crop(int mode, int trim)
{
  if (stopping || (unsigned)mode >= 4 || (unsigned)trim > 140) return;
  trim &= ~1;
  if (mode == cluster_get_mode() && trim == cluster_get_trim()) return;
  update_config(mode, trim);
  cfg_rev++;
  cluster_wake();
}

int cluster_get_mode(void)
{
  return (config_snapshot() >> 8) & 3;
}

int cluster_get_trim(void)
{
  return (u8)config_snapshot();
}

int cluster_shutdown(u32 start)
{
  enabled = 0;
  stopping = 1;
  __sync_synchronize();
  cluster_wake();
  if (save_pending) {
    __atomic_store_n(&save_stop, 1, __ATOMIC_RELEASE);
    wake_writer();
  }
  while (worker_started && !worker_done && GetTickCount() - start < 4000) Sleep(20);
  if (worker_started && !worker_done) {
    cluster_emergency_restore();
    return 0;
  }
  return !owning;
}

int cluster_await_save(u32 start)
{
  while (save_started && !__atomic_load_n(&save_result, __ATOMIC_ACQUIRE) &&
         GetTickCount() - start < 4000) Sleep(20);
  return !save_pending || __atomic_load_n(&save_result, __ATOMIC_ACQUIRE) == 1;
}
