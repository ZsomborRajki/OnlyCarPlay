#include "app.h"

#ifndef IPLAYVIEW_DIRECT_BGRA
#define IPLAYVIEW_DIRECT_BGRA 0
#endif

enum {
  DISP_W = 640,
  DISP_H = 480,
  DISP_BYTES = DISP_W * DISP_H * 4,
  BOTTOM_TRIM = 38,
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
  MAX_OPEN_RETRIES = 3,
  MIN_FLIP_MS = 20,
  CADENCE_MS = 66
};

enum {
  OPEN_UNSUPPORTED = -1,
  OPEN_TRANSIENT = 0,
  OPEN_OK = 1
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
static int surfaces_in_use;
static volatile int dev_state, worker_started, worker_done;
static int held, buf_idx, uncovered, try_marked, own_marked;
static u32 frame_count, reclaim_count, last_flip_at;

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
#if IPLAYVIEW_DIAG && IPLAYVIEW_UNCACHED_BGRA
    protection_ok |= m.protect == 0x204;
#endif
    direct_bgra[index] = IPLAYVIEW_DIRECT_BGRA && writable && alignment_ok && query_ok && mapping_ok && protection_ok;
#if IPLAYVIEW_DIAG
    diag_bgra_probe probe = {
      IPLAYVIEW_DIRECT_BGRA, writable, direct_bgra[index], alignment_ok, query_ok, mapping_ok, protection_ok,
      addr & 15u, queried, available, m.state, m.type, m.protect
    };
    diag_on_bgra_probe(index, &probe);
#endif
  }
  return writable;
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
          is_writable((u8 *)(size_t)info.shown, -1) && is_writable((u8 *)(size_t)info.back, -1)) {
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
  __atomic_store_n(&surfaces_in_use, 0, __ATOMIC_RELEASE);
}

int cluster_released(void)
{
  return !__atomic_load_n(&surfaces_in_use, __ATOMIC_ACQUIRE);
}

static int supported_cluster(void)
{
  static u32 setting[64];
  HANDLE dll = sys_load_dll("AppSettingLib.dll");
  void *(*ctor)(void *) = sys_sym(dll, "??0APS_SystemSetting@@QAA@XZ");
  unsigned char (*kind)(void *) = sys_sym(dll, "?GetCombinedInstrument@APS_SharedMemoryCarConfigGetter@@QAAEXZ");
  void (*dtor)(void *) = sys_sym(dll, "??1APS_SystemSetting@@UAA@XZ");
  if (!ctor || !kind || !dtor) {
    diag_set_mirror_mode(DIAG_MIRROR_OFF_CLUSTER);
    return OPEN_UNSUPPORTED;
  }
  ctor(setting);
  int k = kind(setting) & 0xFF;
  if (!k) set_try_marker(0);
  for (int i = 0; !k && i < 300 && !stopping && carplay_is_showing(); i++) {
    Sleep(10);
    k = kind(setting) & 0xFF;
  }
  dtor(setting);
  if (stopping || !k) return OPEN_TRANSIENT;
  if (k != 2) {
    diag_set_mirror_mode(DIAG_MIRROR_OFF_CLUSTER);
    return OPEN_UNSUPPORTED;
  }
  set_try_marker(1);
  return OPEN_OK;
}

static int open_cluster(void)
{
  u32 a = 0, b = 0;
  wchar_t w[320];
  if (!load_graphics()) {
    diag_set_mirror_mode(DIAG_MIRROR_OFF_CLUSTER);
    return OPEN_UNSUPPORTED;
  }
  set_try_marker(1);
  int support = supported_cluster();
  if (support != OPEN_OK) {
    release_surface();
    return support;
  }
  if (stopping || !open_dtd()) {
    if (!stopping) diag_fail_mirror_open();
    release_surface();
    return OPEN_TRANSIENT;
  }
  if (!read_car_surface(&car_phys[0], &car_phys[1], 0)) {
    diag_fail_mirror_open();
    release_surface();
    return OPEN_TRANSIENT;
  }
  if (!reg_read(REG_FIRST, &a) || !reg_read(REG_SECOND, &b) || a != car_phys[0] || b != car_phys[1]) {
    diag_fail_mirror_open();
    release_surface();
    return OPEN_TRANSIENT;
  }
  for (int i = 0; i < 2; i++) {
    gfx_surface s;
    u32 va = 0;
    memset(&s, 0, sizeof s);
    pixmap[i] = gfx.pix_create(DISP_W, DISP_H, &s);
    if (!pixmap[i]) {
      diag_fail_mirror_open();
      release_surface();
      return OPEN_TRANSIENT;
    }
    buf_phys[i] = gfx.surf_back(pixmap[i]);
    init_obj(&ugm_obj[i]);
    gfx.ugm_ctor(ugm_obj[i].body);
    ugm_ctor_done[i] = 1;
    ugm_opened[i] = gfx.ugm_open(ugm_obj[i].body, buf_phys[i], DISP_BYTES, &va) == 1;
    if (!obj_intact(&ugm_obj[i]) || !ugm_opened[i] || !is_writable((u8 *)(size_t)va, i)) {
      int permanent = !obj_intact(&ugm_obj[i]) || ugm_opened[i];
      diag_fail_mirror_open();
      if (permanent) diag_set_mirror_mode(DIAG_MIRROR_OFF_FAILED);
      release_surface();
      return permanent ? OPEN_UNSUPPORTED : OPEN_TRANSIENT;
    }
    buf_virt[i] = (u8 *)(size_t)va;
  }
  if (!disjoint_bufs(buf_phys[0], buf_phys[1]) ||
      !disjoint_bufs(buf_phys[0], a) || !disjoint_bufs(buf_phys[0], b) ||
      !disjoint_bufs(buf_phys[1], a) || !disjoint_bufs(buf_phys[1], b)) {
    diag_fail_mirror_open();
    diag_set_mirror_mode(DIAG_MIRROR_OFF_FAILED);
    release_surface();
    return OPEN_UNSUPPORTED;
  }
  path_own(w);
  if (!sys_write_file(w, buf_phys, sizeof buf_phys)) {
    diag_fail_mirror_open();
    DeleteFileW(w);
    release_surface();
    return OPEN_TRANSIENT;
  }
  own_marked = 1;
  frame_count = reclaim_count = 0;
  buf_idx = 0;
  last_flip_at = GetTickCount() - MIN_FLIP_MS;
  return OPEN_OK;
}

static void render_pair(u8 *dst, const u8 *y0, const u8 *y1, const u8 *uv, int direct)
{
  static u32 row_bgra[2 * DISP_W] __attribute__((aligned(64)));
  u32 *out = direct ? (u32 *)(void *)dst : row_bgra;
  nv12_two_rows_to_bgra(out, out + DISP_W, y0, y1, uv, DISP_W);
  if (!direct) sys_copy(dst, row_bgra, sizeof row_bgra);
}

#if IPLAYVIEW_CROP_CHECK
typedef struct {
  u8 rows[DISP_H * 3 / 2][DISP_W + 4];
  int pad;
  mirror_generation generation;
} mirror_crop;

static mirror_crop crops[2] __attribute__((aligned(64)));

__attribute__((target("neon")))
static int same_crop(const mirror_crop *a, const mirror_crop *b)
{
  typedef u32 block __attribute__((vector_size(16), aligned(1), may_alias));
  if (a->generation.decoder != b->generation.decoder || a->generation.cover != b->generation.cover) return 0;
  for (int r = 0; r < DISP_H * 3 / 2; r++) {
    const block *x = (const block *)(a->rows[r] + a->pad);
    const block *y = (const block *)(b->rows[r] + b->pad);
    block diff = {0};
    for (int i = 0; i < DISP_W / 16; i += 4) {
      diff |= (x[i] ^ y[i]) | (x[i + 1] ^ y[i + 1]) | (x[i + 2] ^ y[i + 2]) | (x[i + 3] ^ y[i + 3]);
    }
    if (__builtin_reduce_or(diff)) return 0;
  }
  return 1;
}
#endif

static void prepare_nv12(const u8 *y, const u8 *uv, int w, int h, int pitch)
{
  int left = ((w - DISP_W) / 2) & ~1;
  int top = (h - DISP_H - BOTTOM_TRIM) & ~1;
  if (top < 0) top = 0;
  int pad = left & 3;
  u32 len = DISP_W + (pad ? 4 : 0);
#if IPLAYVIEW_CROP_CHECK
  mirror_crop *crop = &crops[buf_idx];
  crop->pad = pad;
#else
  static u8 y0[DISP_W + 4] __attribute__((aligned(64)));
  static u8 y1[DISP_W + 4] __attribute__((aligned(64)));
  static u8 chroma[DISP_W + 4] __attribute__((aligned(64)));
  u8 *dst = buf_virt[buf_idx];
  int direct = direct_bgra[buf_idx];
#endif
  for (int r = 0; r < DISP_H; r += 2) {
#if IPLAYVIEW_CROP_CHECK
    u8 *y0 = crop->rows[r], *y1 = crop->rows[r + 1], *chroma = crop->rows[DISP_H + r / 2];
#endif
    const u8 *src = y + (top + r) * pitch + left - pad;
    decoder_copy_uncached(y0, src, len);
    decoder_copy_uncached(y1, src + pitch, len);
    decoder_copy_uncached(chroma, uv + ((top + r) / 2) * pitch + left - pad, len);
#if !IPLAYVIEW_CROP_CHECK
    render_pair(dst, y0 + pad, y1 + pad, chroma + pad, direct);
    dst += DISP_W * 8;
#endif
  }
}

static void close_cluster(void)
{
  diag_mirror_reset_interval();
  if (dev_state < 0 && owning) release_surface();
  if (dev_state <= 0) return;
  release_surface();
  set_try_marker(0);
  dev_state = owning ? DEV_PERMANENT_FAIL : DEV_IDLE;
}

static int fail_cluster(void)
{
  diag_fail_mirror();
  diag_set_mirror_mode(DIAG_MIRROR_OFF_FAILED);
  diag_mirror_reset_interval();
  release_surface();
  set_try_marker(0);
  dev_state = DEV_PERMANENT_FAIL;
  return 0;
}

static int mirror_visible(int w, int h)
{
  return !stopping && carplay_is_showing() && w == carplay_w && h == carplay_h;
}

#if IPLAYVIEW_CROP_CHECK
static int needs_render(int w, int h)
{
  u32 a, b, order;
  if (try_marked || !owning || !same_crop(&crops[buf_idx], &crops[buf_idx ^ 1])) return 1;
  if (!reg_read(REG_FIRST, &a) || !reg_read(REG_SECOND, &b) || !reg_read(REG_ORDER, &order)) return fail_cluster();
  if (!mirror_visible(w, h) || !decoder_mirror_current(crops[buf_idx].generation)) {
    diag_mirror_cancelled();
    close_cluster();
    return 0;
  }
  return a != buf_phys[buf_idx ^ 1] || b != a || (order & ORDER_MASK) != ORDER_OURS;
}

static void render_crop(void)
{
  const mirror_crop *crop = &crops[buf_idx];
  int pad = crop->pad;
  u8 *dst = buf_virt[buf_idx];
  for (int r = 0; r < DISP_H; r += 2, dst += DISP_W * 8) {
    render_pair(dst, crop->rows[r] + pad, crop->rows[r + 1] + pad,
                crop->rows[DISP_H + r / 2] + pad, direct_bgra[buf_idx]);
  }
}
#endif

#if IPLAYVIEW_DIAG
static int submit_frame(mirror_generation generation, int w, int h, u64 arrive_t, u64 dec_out_t, u64 conv_start_t, u64 conv_end_t)
#else
static int submit_frame(mirror_generation generation, int w, int h)
#endif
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
    diag_mirror_cancelled();
    close_cluster();
    return 0;
  }
  writing_regs = 1;
  __sync_synchronize();
  if (!mirror_visible(w, h)) {
    writing_regs = 0;
    decoder_end_mirror_flip();
    diag_mirror_cancelled();
    close_cluster();
    return 0;
  }
  owning = 1;
  int ok = reg_write_pair(buf_phys[buf_idx], buf_phys[buf_idx]);
#if IPLAYVIEW_DIAG
  u64 flip_done_t = ok ? diag_now() : 0;
  int direct = direct_bgra[buf_idx];
#endif
  __sync_synchronize();
  writing_regs = 0;
  int current = decoder_end_mirror_flip();
  if (!ok) return fail_cluster();
  if (!current || !mirror_visible(w, h)) {
    diag_mirror_cancelled();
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
#if IPLAYVIEW_DIAG
  diag_on_mirror_flip(arrive_t, dec_out_t, conv_start_t, conv_end_t, flip_done_t, direct);
#endif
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
  u32 seq = 0, deadline = GetTickCount();
#if IPLAYVIEW_DIAG
  u32 prev_seq = 0;
#endif
  int open_retries = 0;
  (void)unused;
  sys_touch_stack(6);
  while (!stopping) {
    if (!carplay_is_showing() || dev_state < 0 || diag_mirror_disabled()) {
      if (dev_state > 0 || (dev_state < 0 && owning)) close_cluster();
      if (dev_state == DEV_PERMANENT_FAIL && !owning) break;
      if (dev_state == DEV_RETRY_WAIT && !carplay_is_showing() && !owning) dev_state = DEV_IDLE;
      seq = 0;
#if IPLAYVIEW_DIAG
      prev_seq = 0;
#endif
      wait_cluster(100);
      deadline = GetTickCount();
      continue;
    }
    u32 start = GetTickCount();
    if ((int)(deadline - start) > 0) {
      wait_cluster(deadline - start);
      continue;
    }
    const u8 *uv = 0;
    int w = 0, h = 0, pitch = 0;
    u32 next_seq = seq;
#if IPLAYVIEW_DIAG
    u64 arrive_t = 0, dec_out_t = 0;
    const u8 *y = decoder_take_mirror_timed(&uv, &w, &h, &pitch, &next_seq, worker_event, &arrive_t, &dec_out_t);
#else
    const u8 *y = decoder_take_mirror(&uv, &w, &h, &pitch, &next_seq, worker_event);
#endif
    if (y && !dev_state && w >= DISP_W && h >= DISP_H) {
      decoder_release_mirror();
      __atomic_store_n(&surfaces_in_use, 1, __ATOMIC_SEQ_CST);
      if (stopping || !carplay_is_showing()) {
        __atomic_store_n(&surfaces_in_use, 0, __ATOMIC_RELEASE);
        continue;
      }
      int opened = open_cluster();
      if (opened == OPEN_OK) {
        open_retries = 0;
        dev_state = DEV_ACTIVE;
        diag_set_mirror_mode(DIAG_MIRROR_ON);
        deadline = GetTickCount();
      } else {
        __atomic_store_n(&surfaces_in_use, 0, __ATOMIC_RELEASE);
        set_try_marker(0);
        if (!stopping) {
          if (opened == OPEN_TRANSIENT && !carplay_is_showing()) {
            dev_state = DEV_IDLE;
          } else if (opened == OPEN_TRANSIENT && open_retries < MAX_OPEN_RETRIES) {
            open_retries++;
            dev_state = DEV_RETRY_WAIT;
          } else {
            if (opened == OPEN_TRANSIENT) diag_set_mirror_mode(DIAG_MIRROR_OFF_FAILED);
            dev_state = DEV_PERMANENT_FAIL;
          }
        }
      }
      continue;
    }
    seq = next_seq;
    if (y) {
      int render = dev_state > 0 && !stopping && w >= DISP_W && h >= DISP_H;
#if IPLAYVIEW_DIAG
      u64 conv_start_t = 0;
      if (render) {
        if (prev_seq && next_seq > prev_seq + 1u) diag_superseded_mirror(next_seq - prev_seq - 1u);
        prev_seq = next_seq;
        conv_start_t = diag_now();
      }
#endif
      if (render) prepare_nv12(y, uv, w, h, pitch);
#if IPLAYVIEW_CROP_CHECK
      mirror_generation generation = decoder_release_mirror();
      if (render && !stopping) {
        crops[buf_idx].generation = generation;
        render = needs_render(w, h);
        if (render) render_crop();
      }
#endif
#if IPLAYVIEW_DIAG
      u64 conv_end_t = render ? diag_now() : 0;
#endif
#if !IPLAYVIEW_CROP_CHECK
      mirror_generation generation = decoder_release_mirror();
#endif
      if (stopping) {
        if (render) diag_mirror_cancelled();
        close_cluster();
      } else if (render) {
#if IPLAYVIEW_DIAG
        submit_frame(generation, w, h, arrive_t, dec_out_t, conv_start_t, conv_end_t);
#else
        submit_frame(generation, w, h);
#endif
      }
      u32 end = GetTickCount();
      deadline += ((end - deadline) / CADENCE_MS + 1u) * CADENCE_MS;
      if (frame_count && deadline - last_flip_at < MIN_FLIP_MS) deadline += CADENCE_MS;
    } else {
      wait_cluster(worker_event && dev_state == DEV_ACTIVE ? CADENCE_MS : 20);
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

void cluster_init(void)
{
  wchar_t w[320];
  repair_leftover();
#if IPLAYVIEW_DIAG && IPLAYVIEW_DIAG_NO_MIRROR
  return;
#endif
  path_try(w);
  if (ihu_file_exists(w)) {
    held = 1;
    diag_set_mirror_mode(DIAG_MIRROR_OFF_HELD);
    return;
  }
  worker_event = CreateEventW(0, 0, 0, 0);
  if (sys_spawn_thread(cluster_thread, 0, 64 * 1024, 253)) worker_started = 1;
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
