#include "app.h"

enum {
  GL_CONTEXT_LOST = 0x0507,
  GL_VERSION = 0x1F02,
  GL_TRIANGLES = 4,
  GL_UNSIGNED_BYTE = 0x1401,
  GL_RGBA = 0x1908,
  GL_TEXTURE_2D = 0x0DE1,
  GL_NEAREST = 0x2600,
  GL_TEXTURE_MIN_FILTER = 0x2801,
  GL_SAMPLER_BINDING = 0x8919,
  GL_BLEND = 0x0BE2,
  GL_DEPTH_TEST = 0x0B71,
  GL_SCISSOR_TEST = 0x0C11,
  GL_CULL_FACE = 0x0B44,
  GL_STENCIL_TEST = 0x0B90,
  GL_VIEWPORT = 0x0BA2,
  GL_CURRENT_PROGRAM = 0x8B8D,
  GL_TEXTURE0 = 0x84C0,
  GL_ACTIVE_TEXTURE = 0x84E0,
  GL_TEXTURE_BINDING_2D = 0x8069,
  GL_PIXEL_PACK_BUFFER = 0x88EB,
  GL_PIXEL_UNPACK_BUFFER = 0x88EC,
  GL_PIXEL_PACK_BUFFER_BINDING = 0x88ED,
  GL_PIXEL_UNPACK_BUFFER_BINDING = 0x88EF,
  GL_PACK_ROW_LENGTH = 0x0D02,
  GL_PACK_SKIP_ROWS = 0x0D03,
  GL_PACK_SKIP_PIXELS = 0x0D04,
  GL_PACK_ALIGNMENT = 0x0D05,
  GL_UNPACK_ROW_LENGTH = 0x0CF2,
  GL_UNPACK_SKIP_ROWS = 0x0CF3,
  GL_UNPACK_SKIP_PIXELS = 0x0CF4,
  GL_UNPACK_ALIGNMENT = 0x0CF5,
  GL_FRAGMENT_SHADER = 0x8B30,
  GL_VERTEX_SHADER = 0x8B31,
  GL_COMPILE_STATUS = 0x8B81,
  GL_LINK_STATUS = 0x8B82,
  GL_FRAMEBUFFER = 0x8D40,
  GL_READ_FRAMEBUFFER = 0x8CA8,
  GL_DRAW_FRAMEBUFFER = 0x8CA9,
  GL_READ_FRAMEBUFFER_BINDING = 0x8CAA,
  GL_DRAW_FRAMEBUFFER_BINDING = 0x8CA6,
  GL_COLOR_ATTACHMENT0 = 0x8CE0,
  GL_FRAMEBUFFER_COMPLETE = 0x8CD5,
  EGL_NATIVE_PIXMAP_KHR = 0x30B0,
  EGL_IMAGE_PRESERVED_KHR = 0x30D2,
  EGL_SYNC_FENCE_KHR = 0x30F9,
  EGL_TIMEOUT_EXPIRED_KHR = 0x30F5,
  EGL_CONDITION_SATISFIED_KHR = 0x30F6,
  EGL_NONE = 0x3038,
  PIXMAP_BGRA8888 = 2,
  TEST_H = 16,
  MAX_TEST_W = 800,
  PROBE_MAX_LOOKS = 180,
  DIRECT_RELEASE_WAIT_MS = 1000
};

#define GL_FUNCS(X) \
  X(const char *, GetString, (unsigned)) \
  X(unsigned, GetError, (void)) \
  X(void, Finish, (void)) \
  X(unsigned, CreateShader, (unsigned)) \
  X(void, ShaderSource, (unsigned, int, const char *const *, const int *)) \
  X(void, CompileShader, (unsigned)) \
  X(void, GetShaderiv, (unsigned, unsigned, int *)) \
  X(unsigned, CreateProgram, (void)) \
  X(void, AttachShader, (unsigned, unsigned)) \
  X(void, DeleteShader, (unsigned)) \
  X(void, DeleteProgram, (unsigned)) \
  X(void, LinkProgram, (unsigned)) \
  X(void, GetProgramiv, (unsigned, unsigned, int *)) \
  X(void, UseProgram, (unsigned)) \
  X(int, GetUniformLocation, (unsigned, const char *)) \
  X(void, Uniform4i, (int, int, int, int, int)) \
  X(void, BindSampler, (unsigned, unsigned)) \
  X(void, DeleteTextures, (int, const unsigned *)) \
  X(void, GenTextures, (int, unsigned *)) \
  X(void, BindTexture, (unsigned, unsigned)) \
  X(void, ActiveTexture, (unsigned)) \
  X(void, TexParameteri, (unsigned, unsigned, int)) \
  X(void, TexImage2D, (unsigned, int, int, int, int, int, unsigned, unsigned, const void *)) \
  X(void, Viewport, (int, int, int, int)) \
  X(void, GetIntegerv, (unsigned, int *)) \
  X(unsigned char, IsEnabled, (unsigned)) \
  X(void, Enable, (unsigned)) \
  X(void, Disable, (unsigned)) \
  X(void, BindBuffer, (unsigned, unsigned)) \
  X(void, PixelStorei, (unsigned, int)) \
  X(void, DrawArrays, (unsigned, int, int)) \
  X(void, GenFramebuffers, (int, unsigned *)) \
  X(void, BindFramebuffer, (unsigned, unsigned)) \
  X(void, DeleteFramebuffers, (int, const unsigned *)) \
  X(void, FramebufferTexture2D, (unsigned, unsigned, unsigned, unsigned, int)) \
  X(unsigned, CheckFramebufferStatus, (unsigned)) \
  X(void, ReadPixels, (int, int, int, int, unsigned, unsigned, void *)) \
  X(void, EGLImageTargetTexture2DOES, (unsigned, void *))

#define DECL_GL(ret, name, args) static ret (*gl##name) args;
GL_FUNCS(DECL_GL)
#undef DECL_GL

typedef struct {
  unsigned id;
  int frame;
  int x, top, width, height;
} direct_prog_t;

static struct {
  void *(*get_display)(void);
  void *(*get_context)(void);
  void *(*create_image)(void *, void *, unsigned, void *, const int *);
  unsigned (*destroy_image)(void *, void *);
  void *(*create_sync)(void *, unsigned, const int *);
  unsigned (*destroy_sync)(void *, void *);
  int (*client_wait_sync)(void *, void *, int, u64);
} egl_api;

static sys_lock view_lock, draw_lock;
static int vx, vy, vw, vh;
static int gl_inited, gl_closed, gl_visible;
static _Atomic int gl_ready;
static direct_prog_t direct_progs[2];
static enum { PROGRAMS_COLD, PROGRAMS_RETRY, PROGRAMS_READY } program_state;
static int direct_order = -1;
static int direct_looks;
static u32 direct_cur_gen;

typedef struct {
  void *display;
  void *handle;
  void *sync_display;
  void *sync;
  unsigned tex;
  const u8 *data;
} direct_slot;

static direct_slot direct_cache[DECODER_MAX_DIRECT];
static int direct_cache_count;
static u32 direct_cache_gen;
static volatile u32 direct_sync_mask;
static volatile int direct_release_req;
static int direct_release_failed;
static HANDLE ev_direct_released;

static u8 want_y[TEST_H][MAX_TEST_W] __attribute__((aligned(16)));
static u8 want_c[TEST_H / 2 + 2][MAX_TEST_W] __attribute__((aligned(16)));

volatile int gl_view_state;

#if IPLAYVIEW_GRAPHICS_DIAG
static HANDLE graphics_gl, graphics_egl;
static void *(*graphics_proc)(const char *);
#endif

static int load_egl(void)
{
  HANDLE dll = sys_load_dll("libEGL.dll");
  if (!dll) return 0;
  egl_api.get_context = sys_sym(dll, "eglGetCurrentContext");
  egl_api.get_display = sys_sym(dll, "eglGetCurrentDisplay");
  void *(*get_proc)(const char *) = sys_sym(dll, "eglGetProcAddress");
#if IPLAYVIEW_GRAPHICS_DIAG
  graphics_egl = dll;
  graphics_proc = get_proc;
#endif
  if (!egl_api.get_context || !egl_api.get_display || !get_proc) return 0;
  if (!glBindSampler) glBindSampler = get_proc("glBindSampler");
  egl_api.create_image = get_proc("eglCreateImageKHR");
  egl_api.destroy_image = get_proc("eglDestroyImageKHR");
  egl_api.create_sync = get_proc("eglCreateSyncKHR");
  egl_api.destroy_sync = get_proc("eglDestroySyncKHR");
  egl_api.client_wait_sync = get_proc("eglClientWaitSyncKHR");
  return egl_api.create_image && egl_api.destroy_image &&
         egl_api.create_sync && egl_api.destroy_sync && egl_api.client_wait_sync;
}

int gl_view_init(void)
{
  sys_lock_init(&view_lock);
  sys_lock_init(&draw_lock);
  HANDLE dll = sys_load_dll("libGLESv2.dll");
  if (!dll) return 0;
#define LOAD_GL(ret, name, args) gl##name = sys_sym(dll, "gl" #name);
  GL_FUNCS(LOAD_GL)
#undef LOAD_GL
  int complete = load_egl();
#define CHECK_GL(ret, name, args) if (!gl##name) complete = 0;
  GL_FUNCS(CHECK_GL)
#undef CHECK_GL
#if IPLAYVIEW_GRAPHICS_DIAG
  graphics_gl = dll;
  if (!complete) return graphics_egl != 0;
#else
  if (!complete) return 0;
#endif
  ev_direct_released = CreateEventW(0, 1, 0, 0);
  gl_inited = 1;
  return 1;
}

int gl_view_context_ready(void)
{
  return gl_ready > 0;
}

void gl_view_set_visible(int visible)
{
  __atomic_store_n(&gl_visible, visible ? 1 : 0, __ATOMIC_RELEASE);
}

static int destroy_direct_syncs_locked(void)
{
  u32 mask = __atomic_load_n(&direct_sync_mask, __ATOMIC_ACQUIRE), live = 0;
  int ok = 1;
  for (int i = 0; mask; i++, mask >>= 1) {
    if (!(mask & 1u) || !direct_cache[i].sync) continue;
    if (direct_cache[i].sync_display &&
        egl_api.destroy_sync(direct_cache[i].sync_display, direct_cache[i].sync)) {
      direct_cache[i].sync = 0;
      direct_cache[i].sync_display = 0;
    } else {
      ok = 0;
      live |= 1u << (unsigned)i;
    }
  }
  __atomic_store_n(&direct_sync_mask, live, __ATOMIC_RELEASE);
  return ok;
}

void gl_view_invalidate(void)
{
  if (!gl_inited) return;
  sys_lock_enter(&draw_lock);
  gl_view_state = 0;
  gl_ready = 0;
  program_state = PROGRAMS_COLD;
  memset(direct_progs, 0, sizeof direct_progs);
  int ok = destroy_direct_syncs_locked(), remaining = 0;
  for (int i = 0; i < DECODER_MAX_DIRECT; i++) {
    direct_cache[i].tex = 0;
    if (!direct_cache[i].handle) continue;
    if (direct_cache[i].display && egl_api.destroy_image(direct_cache[i].display, direct_cache[i].handle)) {
      direct_cache[i].handle = 0;
      direct_cache[i].display = 0;
      direct_cache[i].data = 0;
    } else {
      ok = 0;
      remaining++;
    }
  }
  direct_cache_count = remaining;
  if (!remaining && ok) direct_cache_gen = 0;
  if (!ok) direct_release_failed = 1;
  direct_looks = 0;
  __atomic_store_n(&direct_release_req, 0, __ATOMIC_RELEASE);
  if (ev_direct_released) SetEvent(ev_direct_released);
  decoder_release_gl(ok && !direct_release_failed, ok && !direct_release_failed ? -2 : -1);
  sys_lock_leave(&draw_lock);
}

void gl_view_place(int x, int y, int w, int h)
{
  sys_lock_enter(&view_lock);
  if (w <= 0 || h <= 0 || x != vx || y != vy || w != vw || h != vh) {
    if (gl_view_state > 0) gl_view_state = 0;
  }
  vx = x;
  vy = y;
  vw = w;
  vh = h;
  sys_lock_leave(&view_lock);
}

static const char direct_vert_src[] =
  "#version 300 es\n"
  "void main() {"
  "  vec2 p = vec2(gl_VertexID == 1 ? 3.0 : -1.0, gl_VertexID == 2 ? 3.0 : -1.0);"
  "  gl_Position = vec4(p, 0.0, 1.0);"
  "}";

#define DIRECT_FRAG_BODY \
  "precision highp float; precision highp int;" \
  "uniform highp sampler2D y; uniform ivec4 frame; out vec4 color;" \
  "vec2 chroma(ivec2 p) {" \
  "  p = clamp(p, ivec2(0), frame.zw / 2 - 1);" \
  "  vec4 uv = texelFetch(y, ivec2(p.x >> 1, textureSize(y, 0).y * 2 / 3 + p.y), 0).BYTES;" \
  "  return (p.x & 1) == 0 ? uv.xy : uv.zw;" \
  "}" \
  "void main() {" \
  "  ivec2 p = (ivec2(gl_FragCoord.xy) - frame.xy) * ivec2(1, -1);" \
  "  vec4 bytes = texelFetch(y, ivec2(p.x >> 2, p.y), 0).BYTES;" \
  "  float l = (bytes[p.x & 3] - 16.0 / 255.0) * 1.1644;" \
  "  ivec2 a = p >> 1, b = a + (p & 1) * 2 - 1;" \
  "  vec2 d = mix(mix(chroma(a), chroma(ivec2(b.x, a.y)), 0.25)," \
  "               mix(chroma(ivec2(a.x, b.y)), chroma(b), 0.25), 0.25) - 128.0 / 255.0;" \
  "  color = vec4(l + 1.596 * d.y, l - 0.3918 * d.x - 0.813 * d.y, l + 2.0172 * d.x, 1.0);" \
  "}"

static const char *const direct_frag_src[2] = {
  "#version 300 es\n#define BYTES bgra\n" DIRECT_FRAG_BODY,
  "#version 300 es\n#define BYTES rgba\n" DIRECT_FRAG_BODY
};

static int attach_shader(unsigned program, unsigned kind, const char *src)
{
  unsigned shader = glCreateShader(kind);
  if (!shader) return 0;
  int ok = 0;
  glShaderSource(shader, 1, &src, 0);
  glCompileShader(shader);
  glGetShaderiv(shader, GL_COMPILE_STATUS, &ok);
  if (ok) glAttachShader(program, shader);
  glDeleteShader(shader);
  return ok;
}

static int build_program(direct_prog_t *dp, int order)
{
  unsigned id = glCreateProgram();
  if (!id) return 0;
  int ok = 0;
  if (attach_shader(id, GL_VERTEX_SHADER, direct_vert_src) &&
      attach_shader(id, GL_FRAGMENT_SHADER, direct_frag_src[order])) {
    glLinkProgram(id);
    glGetProgramiv(id, GL_LINK_STATUS, &ok);
  }
  if (!ok || (dp->frame = glGetUniformLocation(id, "frame")) < 0) {
    glDeleteProgram(id);
    return 0;
  }
  dp->id = id;
  return 1;
}

static void draw_nv12(direct_prog_t *dp, unsigned tex, int x, int top, int w, int h)
{
  glUseProgram(dp->id);
  if (dp->x != x || dp->top != top || dp->width != w || dp->height != h) {
    glUniform4i(dp->frame, x, top - 1, w, h);
    dp->x = x;
    dp->top = top;
    dp->width = w;
    dp->height = h;
  }
  glBindTexture(GL_TEXTURE_2D, tex);
  glDrawArrays(GL_TRIANGLES, 0, 3);
}

static int drain_errors(void)
{
  for (int i = 0; i < 8; i++) {
    unsigned error = glGetError();
    if (!error) return i;
    if (error == GL_CONTEXT_LOST) {
      gl_view_state = 0;
      gl_ready = -1;
      return -1;
    }
  }
  return 8;
}

static int prepare_programs(void)
{
  if (program_state == PROGRAMS_READY) return 1;
  program_state = PROGRAMS_RETRY;
  for (int i = 0; i < 2; i++) {
    if (direct_order >= 0 && direct_order != i) continue;
    int ok = build_program(&direct_progs[i], i);
    if (drain_errors() || !ok) {
      if (gl_ready > 0) {
        for (int j = 0; j <= i; j++) {
          if (direct_progs[j].id) glDeleteProgram(direct_progs[j].id);
        }
        memset(direct_progs, 0, sizeof direct_progs);
        drain_errors();
      }
      return 0;
    }
  }
  program_state = PROGRAMS_READY;
  return 1;
}

static void warmup_programs(void)
{
  if (program_state != PROGRAMS_COLD || !__atomic_load_n(&gl_visible, __ATOMIC_ACQUIRE) ||
      !carplay_is_connecting() || !egl_api.get_context() || drain_errors()) return;
#if IPLAYVIEW_DIAG
  u32 start = GetTickCount();
#endif
  prepare_programs();
#if IPLAYVIEW_DIAG
  diag_handoff(DIAG_GL_WARMUP, 0, GetTickCount() - start, program_state == PROGRAMS_READY);
#endif
}

static void *make_egl_image(void *dpy, u32 addr, int stride, int total_rows)
{
  static const int keep[] = { EGL_IMAGE_PRESERVED_KHR, 1, EGL_NONE };
  u32 pixmap[4] = { (u32)(stride / 4), (u32)total_rows, PIXMAP_BGRA8888, addr };
  if (!dpy || !addr || (addr & 15u)) return 0;
  return egl_api.create_image(dpy, 0, EGL_NATIVE_PIXMAP_KHR, pixmap, keep);
}

static void make_nearest_tex(unsigned *tex)
{
  glGenTextures(1, tex);
  if (!*tex) return;
  glBindTexture(GL_TEXTURE_2D, *tex);
  glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST);
}

static void poll_direct_fences_locked(void)
{
  u32 mask = __atomic_load_n(&direct_sync_mask, __ATOMIC_ACQUIRE);
  if (!mask) return;
  u32 done = 0, live = 0;
  int failed = 0;
  for (int i = 0; mask; i++, mask >>= 1) {
    if (!(mask & 1u)) continue;
    direct_slot *slot = &direct_cache[i];
    if (!slot->sync) continue;
    int st = slot->sync_display ? egl_api.client_wait_sync(slot->sync_display, slot->sync, 0, 0) : 0;
    if (st == EGL_CONDITION_SATISFIED_KHR) {
      if (egl_api.destroy_sync(slot->sync_display, slot->sync)) {
        slot->sync = 0;
        slot->sync_display = 0;
        done |= 1u << (unsigned)i;
      } else {
        failed = 1;
        live |= 1u << (unsigned)i;
      }
    } else if (st == EGL_TIMEOUT_EXPIRED_KHR) {
      live |= 1u << (unsigned)i;
    } else {
      failed = 1;
      live |= 1u << (unsigned)i;
    }
  }
  __atomic_store_n(&direct_sync_mask, live, __ATOMIC_RELEASE);
  if (done) decoder_direct_gpu_done(direct_cache_gen, done);
  if (failed) {
    direct_release_failed = 1;
    diag_fail_gl_draw();
    decoder_release_gl(0, -1);
  }
}

static int release_direct_cache_gl(void)
{
  if (!direct_cache_count && !__atomic_load_n(&direct_sync_mask, __ATOMIC_ACQUIRE)) {
    return !direct_release_failed;
  }
  if (direct_release_failed || gl_ready <= 0) {
    direct_release_failed = 1;
    return 0;
  }
  if (drain_errors() < 0) {
    direct_release_failed = 1;
    return 0;
  }
  glFinish();
  for (int i = 0; i < DECODER_MAX_DIRECT; i++) {
    if (direct_cache[i].tex) {
      glDeleteTextures(1, &direct_cache[i].tex);
      direct_cache[i].tex = 0;
    }
  }
  if (drain_errors()) {
    direct_release_failed = 1;
    return 0;
  }
  int ok = destroy_direct_syncs_locked();
  int remaining = 0;
  for (int i = 0; i < DECODER_MAX_DIRECT; i++) {
    if (!direct_cache[i].handle) continue;
    if (direct_cache[i].display && egl_api.destroy_image(direct_cache[i].display, direct_cache[i].handle)) {
      direct_cache[i].handle = 0;
      direct_cache[i].display = 0;
      direct_cache[i].data = 0;
    } else {
      ok = 0;
      remaining++;
    }
  }
  direct_cache_count = remaining;
  if (!remaining && ok) direct_cache_gen = 0;
  if (!ok) direct_release_failed = 1;
  return ok;
}

static direct_slot *ensure_cached_slot(const decoder_image *image)
{
  if (image->idx < 0 || image->idx >= DECODER_MAX_DIRECT ||
      image->count <= 0 || image->count > DECODER_MAX_DIRECT) return 0;
  if (direct_cache_count && direct_cache_gen != image->gen) {
    if (!release_direct_cache_gl()) return 0;
  }
  direct_slot *slot = &direct_cache[image->idx];
  if (slot->handle) {
    if (slot->tex && slot->data == image->data) return slot;
    if (!release_direct_cache_gl()) return 0;
  }
  if (drain_errors() < 0) return 0;
  void *dpy = egl_api.get_display();
  void *handle = make_egl_image(dpy, (u32)(size_t)image->data, image->stride, image->rows * 3 / 2);
  unsigned tex = 0;
  if (handle) {
    make_nearest_tex(&tex);
    if (tex) glEGLImageTargetTexture2DOES(GL_TEXTURE_2D, handle);
  }
  if (!drain_errors() && handle && tex) {
    slot->display = dpy;
    slot->handle = handle;
    slot->sync_display = 0;
    slot->sync = 0;
    slot->tex = tex;
    slot->data = image->data;
    direct_cache_gen = image->gen;
    direct_cache_count++;
    return slot;
  }
  if (gl_ready > 0) {
    if (tex) glDeleteTextures(1, &tex);
    int err = drain_errors();
    if (handle && !egl_api.destroy_image(dpy, handle)) {
      slot->display = dpy;
      slot->handle = handle;
      slot->sync_display = 0;
      slot->sync = 0;
      slot->tex = 0;
      slot->data = image->data;
      direct_cache_gen = image->gen;
      direct_cache_count++;
      direct_release_failed = 1;
      return 0;
    }
    if (gl_ready < 0 || err) {
      direct_release_failed = 1;
      return 0;
    }
  } else if (handle) {
    slot->display = dpy;
    slot->handle = handle;
    slot->sync_display = 0;
    slot->sync = 0;
    slot->tex = tex;
    slot->data = image->data;
    direct_cache_gen = image->gen;
    direct_cache_count++;
    direct_release_failed = 1;
  }
  return 0;
}

static int clamp_byte(int v) { return v < 0 ? 0 : v > 255 ? 255 : v; }
static int abs_i(int a, int b) { return a > b ? a - b : b - a; }

static int ref_chroma(int x, int y, int start_row, int cw, int ch, int comp)
{
  int c_base = start_row / 2 - 1;
  if (c_base < 0) c_base = 0;
  int max_cy = ch / 2 - 1;
  int px = x / 2;
  int py = (start_row + y) / 2;
  int qx = (x & 1) ? px + 1 : px - 1;
  int qy = (y & 1) ? py + 1 : py - 1;
  if (qx < 0) qx = 0;
  if (qx >= cw / 2) qx = cw / 2 - 1;
  if (qy < 0) qy = 0;
  if (qy > max_cy) qy = max_cy;
  int r0 = py - c_base, r1 = qy - c_base;
  return 9 * want_c[r0][px * 2 + comp] + 3 * want_c[r0][qx * 2 + comp] +
         3 * want_c[r1][px * 2 + comp] + want_c[r1][qx * 2 + comp] - 128 * 16;
}

static const unsigned caps[] = { GL_BLEND, GL_DEPTH_TEST, GL_SCISSOR_TEST, GL_CULL_FACE, GL_STENCIL_TEST };

typedef struct {
  int viewport[4], program, unit, texture, sampler;
  unsigned char enabled[sizeof caps / sizeof *caps];
} qt_state;

static int save_qt(qt_state *q)
{
  glGetIntegerv(GL_VIEWPORT, q->viewport);
  glGetIntegerv(GL_CURRENT_PROGRAM, &q->program);
  glGetIntegerv(GL_ACTIVE_TEXTURE, &q->unit);
  if (drain_errors()) return 0;
  if (q->unit != GL_TEXTURE0) glActiveTexture(GL_TEXTURE0);
  glGetIntegerv(GL_TEXTURE_BINDING_2D, &q->texture);
  glGetIntegerv(GL_SAMPLER_BINDING, &q->sampler);
  for (unsigned i = 0; i < sizeof q->enabled; i++) q->enabled[i] = glIsEnabled(caps[i]);
  if (drain_errors()) {
    if (gl_ready > 0 && q->unit != GL_TEXTURE0) glActiveTexture(q->unit);
    return 0;
  }
  if (q->sampler) glBindSampler(0, 0);
  for (unsigned i = 0; i < sizeof q->enabled; i++) {
    if (q->enabled[i]) glDisable(caps[i]);
  }
  return 1;
}

static void restore_qt(const qt_state *q)
{
  for (unsigned i = 0; i < sizeof q->enabled; i++) {
    if (q->enabled[i]) glEnable(caps[i]);
  }
  glBindTexture(GL_TEXTURE_2D, q->texture);
  if (q->sampler) glBindSampler(0, q->sampler);
  if (q->unit != GL_TEXTURE0) glActiveTexture(q->unit);
  glUseProgram(q->program);
  glViewport(q->viewport[0], q->viewport[1], q->viewport[2], q->viewport[3]);
}

static const unsigned pixel_store[] = {
  GL_PACK_ROW_LENGTH, GL_PACK_SKIP_ROWS, GL_PACK_SKIP_PIXELS, GL_PACK_ALIGNMENT,
  GL_UNPACK_ROW_LENGTH, GL_UNPACK_SKIP_ROWS, GL_UNPACK_SKIP_PIXELS, GL_UNPACK_ALIGNMENT
};

typedef struct {
  int draw, read, pack, unpack, pixel[sizeof pixel_store / sizeof *pixel_store];
  unsigned fbo, texture;
} probe_target;

static int begin_probe(probe_target *t, int width)
{
  glGetIntegerv(GL_DRAW_FRAMEBUFFER_BINDING, &t->draw);
  glGetIntegerv(GL_READ_FRAMEBUFFER_BINDING, &t->read);
  glGetIntegerv(GL_PIXEL_PACK_BUFFER_BINDING, &t->pack);
  glGetIntegerv(GL_PIXEL_UNPACK_BUFFER_BINDING, &t->unpack);
  for (unsigned i = 0; i < sizeof pixel_store / sizeof *pixel_store; i++) glGetIntegerv(pixel_store[i], &t->pixel[i]);
  if (drain_errors()) return 0;
  glGenFramebuffers(1, &t->fbo);
  if (drain_errors() || !t->fbo) return 0;
  if (t->pack) glBindBuffer(GL_PIXEL_PACK_BUFFER, 0);
  if (t->unpack) glBindBuffer(GL_PIXEL_UNPACK_BUFFER, 0);
  for (unsigned i = 0; i < sizeof pixel_store / sizeof *pixel_store; i++) {
    int alignment = pixel_store[i] == GL_PACK_ALIGNMENT || pixel_store[i] == GL_UNPACK_ALIGNMENT;
    glPixelStorei(pixel_store[i], alignment ? 4 : 0);
  }
  glBindFramebuffer(GL_FRAMEBUFFER, t->fbo);
  make_nearest_tex(&t->texture);
  if (drain_errors() || !t->texture) return 0;
  glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, width, TEST_H, 0, GL_RGBA, GL_UNSIGNED_BYTE, 0);
  glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, t->texture, 0);
  unsigned status = glCheckFramebufferStatus(GL_FRAMEBUFFER);
  return !drain_errors() && status == GL_FRAMEBUFFER_COMPLETE;
}

static void end_probe(const probe_target *t)
{
  if (gl_ready < 0 || !t->fbo) return;
  glBindFramebuffer(GL_DRAW_FRAMEBUFFER, t->draw);
  glBindFramebuffer(GL_READ_FRAMEBUFFER, t->read);
  glDeleteFramebuffers(1, &t->fbo);
  if (t->texture) glDeleteTextures(1, &t->texture);
  if (t->pack) glBindBuffer(GL_PIXEL_PACK_BUFFER, t->pack);
  if (t->unpack) glBindBuffer(GL_PIXEL_UNPACK_BUFFER, t->unpack);
  for (unsigned i = 0; i < sizeof pixel_store / sizeof *pixel_store; i++) {
    glPixelStorei(pixel_store[i], t->pixel[i]);
  }
}

static int verify_pixels(direct_prog_t *dp, unsigned tex, int start_row, int cw, int ch, u8 *got)
{
  glViewport(0, 0, cw, TEST_H);
  draw_nv12(dp, tex, 0, start_row + TEST_H, cw, ch);
  memset(got, 0, (size_t)cw * TEST_H * 4u);
  glReadPixels(0, 0, cw, TEST_H, GL_RGBA, GL_UNSIGNED_BYTE, got);
  if (drain_errors()) return -1;
  for (int y = 0; y < TEST_H; y++) {
    for (int x = 0; x < cw; x++) {
      const u8 *g = got + ((TEST_H - 1 - y) * cw + x) * 4;
      int l = (want_y[y][x] - 16) * 298;
      int u = ref_chroma(x, y, start_row, cw, ch, 0);
      int v = ref_chroma(x, y, start_row, cw, ch, 1);
      int dr = abs_i(g[0], clamp_byte((l + 409 * v / 16) / 256));
      int dg = abs_i(g[1], clamp_byte((l - (100 * u + 208 * v) / 16) / 256));
      int db = abs_i(g[2], clamp_byte((l + 516 * u / 16) / 256));
      if (dr > 8 || dg > 8 || db > 8) return 0;
    }
  }
  return 1;
}

static int test_egl_fence(void *display, void **live)
{
  *live = egl_api.create_sync(display, EGL_SYNC_FENCE_KHR, 0);
  if (!*live) return -1;
  int status = egl_api.client_wait_sync(display, *live, 0, 0);
  if (egl_api.destroy_sync(display, *live)) *live = 0;
  return status;
}

static int direct_verify(const decoder_image *image, direct_slot *slot, int cw, int ch)
{
  const u8 *src = image->data;
  int stride = image->stride, rows = image->rows;
  if (cw <= 0 || cw > MAX_TEST_W || ch < TEST_H) return -2;
  int row_off = (direct_looks * 5 + 3) % TEST_H;
  int x_off = direct_looks % 5;
  int n_bands = ch / TEST_H;
  int start_band = direct_looks >= TEST_H ? (direct_looks - TEST_H) % n_bands : 0;
  int best_start = -1, best_span = 40;
  for (int b = 0; b < n_bands; b++) {
    int s = ((start_band + b) % n_bands) * TEST_H;
    const u8 *row = src + (u32)(s + row_off) * (u32)stride;
    int low = 255, high = 0;
    for (int x = x_off; x < cw; x += 5) {
      int v = row[x];
      if (v < low) low = v;
      if (v > high) high = v;
    }
    if (high - low > best_span) {
      best_span = high - low;
      best_start = s;
      if (direct_looks >= TEST_H) break;
    }
  }
  if (best_start < 0) return -1;
  for (int y = 0; y < TEST_H; y++) {
    decoder_copy_uncached(want_y[y], src + (u32)(best_start + y) * (u32)stride, (u32)cw);
  }
  int c_base = best_start / 2 - 1;
  if (c_base < 0) c_base = 0;
  int c_end = (best_start + TEST_H - 1) / 2 + 1;
  if (c_end >= ch / 2) c_end = ch / 2 - 1;
  for (int cy = c_base; cy <= c_end; cy++) {
    decoder_copy_uncached(want_c[cy - c_base], src + (u32)(rows + cy) * (u32)stride, (u32)cw);
  }
  u8 *got = LocalAlloc(LMEM_FIXED, (DWORD)(cw * TEST_H * 4));
  if (!got) return -2;
  int result = -2;
  probe_target target = {0};
  if (begin_probe(&target, cw)) {
    int bgra = verify_pixels(&direct_progs[0], slot->tex, best_start, cw, ch, got);
    int rgba = gl_ready > 0 ? verify_pixels(&direct_progs[1], slot->tex, best_start, cw, ch, got) : -1;
    if (bgra >= 0 && rgba >= 0 && (bgra || rgba)) result = bgra && rgba ? -1 : rgba;
    if (result >= 0) {
      int status = test_egl_fence(slot->display, &slot->sync);
      if (slot->sync) {
        slot->sync_display = slot->display;
        __atomic_or_fetch(&direct_sync_mask, 1u << (unsigned)image->idx, __ATOMIC_RELEASE);
      }
      if (slot->sync || (status != EGL_CONDITION_SATISFIED_KHR && status != EGL_TIMEOUT_EXPIRED_KHR)) result = -3;
    }
  }
  end_probe(&target);
  ihu_free(got);
  return result;
}

static int service_direct_release_locked(void)
{
  if (!__atomic_load_n(&direct_release_req, __ATOMIC_ACQUIRE)) return 0;
  release_direct_cache_gl();
  __atomic_store_n(&direct_release_req, 0, __ATOMIC_RELEASE);
  if (ev_direct_released) SetEvent(ev_direct_released);
  return 1;
}

#if IPLAYVIEW_GRAPHICS_DIAG
#include "graphics_diag.inc"
#endif

static void draw_locked(void)
{
  int x, y, w, h, fw = 0, fh = 0;
  decoder_image image;
  int current = !gl_ready && egl_api.get_context && egl_api.get_context();
  const char *version = current && glGetString ? glGetString(GL_VERSION) : 0;
  int prior_errors = current && gl_inited ? drain_errors() : 0;
  if (current && gl_inited && prior_errors >= 0) {
    static const char es3[] = "OpenGL ES 3.";
    if (version && strlen(version) >= sizeof es3 && !memcmp(version, es3, sizeof es3 - 1)) gl_ready = 1;
    else gl_ready = gl_view_state = -1;
  }
#if IPLAYVIEW_GRAPHICS_DIAG
  graphics_capture(current, version, prior_errors);
  if (!gl_inited) {
    gl_ready = -1;
    return;
  }
#endif
  if (service_direct_release_locked()) return;
  poll_direct_fences_locked();
  sys_lock_enter(&view_lock);
  x = vx; y = vy; w = vw; h = vh;
  sys_lock_leave(&view_lock);
  if (gl_ready <= 0) return;
  if (w <= 0 || h <= 0) {
    warmup_programs();
    return;
  }
  if (!carplay_is_showing()) return;
  if (!decoder_take_gl(&fw, &fh, &image)) return;
  if (fw != w || fh != h) {
    diag_skip_gl_size();
    decoder_release_gl(1, -1);
    return;
  }
#if IPLAYVIEW_DIAG
  u64 draw_enter_t = diag_now(), draw_submit_t = 0;
  int drew = 0;
#endif

  int gpu_slot = -1, fatal = 0;
  qt_state qt = {0};
  if (drain_errors() < 0) goto release;
  if (!prepare_programs() || !save_qt(&qt)) {
    fatal = 1;
    goto release;
  }
  direct_slot *slot = ensure_cached_slot(&image);
  if (!slot) {
    if (gl_ready > 0) fatal = 1;
    goto restore;
  }

  if (direct_order < 0) {
    if (direct_cur_gen != image.gen) {
      direct_cur_gen = image.gen;
      direct_looks = 0;
    }
    int res = direct_verify(&image, slot, fw, fh);
    if (gl_ready < 0) goto release;
    if (res == -1) {
      if (++direct_looks >= PROBE_MAX_LOOKS) fatal = 1;
      else diag_skip_gl_probe();
      goto restore;
    }
    if (res < 0) {
      fatal = 1;
      goto restore;
    }
    direct_order = res;
    direct_looks = 0;
    glDeleteProgram(direct_progs[1 - res].id);
    direct_progs[1 - res].id = 0;
  }

  int top = qt.viewport[3] - y;
  glViewport(x, top - h, w, h);
  draw_nv12(&direct_progs[direct_order], slot->tex, x, top, w, h);
#if IPLAYVIEW_DIAG
  draw_submit_t = diag_now();
  drew = 1;
#endif

  if (slot->sync) {
    if (slot->sync_display && egl_api.destroy_sync(slot->sync_display, slot->sync)) {
      slot->sync = 0;
      slot->sync_display = 0;
      __atomic_and_fetch(&direct_sync_mask, ~(1u << (unsigned)image.idx), __ATOMIC_RELEASE);
    } else {
      direct_release_failed = 1;
    }
  }
  if (!direct_release_failed) {
    void *sync = slot->display ? egl_api.create_sync(slot->display, EGL_SYNC_FENCE_KHR, 0) : 0;
    if (sync) {
      slot->sync = sync;
      slot->sync_display = slot->display;
      __atomic_or_fetch(&direct_sync_mask, 1u << (unsigned)image.idx, __ATOMIC_RELEASE);
      gpu_slot = image.idx;
    } else {
      fatal = 1;
    }
  }

  if (drain_errors() > 0) fatal = 1;
  if (!fatal && !direct_release_failed && gl_ready > 0) gl_view_state = 1;

restore:
  if (gl_ready > 0) restore_qt(&qt);
release:
  if (gl_ready < 0) {
    diag_fail_gl_draw();
    if (direct_cache_count || __atomic_load_n(&direct_sync_mask, __ATOMIC_ACQUIRE)) direct_release_failed = 1;
    decoder_release_gl(!direct_release_failed, -1);
    return;
  }
  if (fatal && !direct_release_failed) {
    if (release_direct_cache_gl()) gpu_slot = -2;
  }
  if (fatal || direct_release_failed) {
    diag_fail_gl_draw();
    gl_ready = gl_view_state = -1;
  }
  decoder_release_gl(!direct_release_failed, direct_release_failed ? -1 : gpu_slot);
#if IPLAYVIEW_DIAG
  if (drew && !fatal && !direct_release_failed && gl_ready > 0) {
    diag_on_gl_draw(image.arrive_t, image.dec_out_t, draw_enter_t, draw_submit_t, diag_now(), image.is_fresh);
  }
#endif
}

#if IPLAYVIEW_GRAPHICS_DIAG
int gl_view_can_play(void)
{
  return gl_inited;
}
#endif

void gl_view_draw(void)
{
#if !IPLAYVIEW_GRAPHICS_DIAG
  if (!gl_inited) return;
#endif
  sys_lock_enter(&draw_lock);
  if (!__atomic_load_n(&gl_closed, __ATOMIC_ACQUIRE)) draw_locked();
  sys_lock_leave(&draw_lock);
}

void gl_view_poll_direct(void)
{
  if (!gl_inited || !__atomic_load_n(&direct_sync_mask, __ATOMIC_ACQUIRE)) return;
  sys_lock_enter(&draw_lock);
  poll_direct_fences_locked();
  sys_lock_leave(&draw_lock);
}

int gl_view_needs_release(void)
{
  return __atomic_load_n(&direct_release_req, __ATOMIC_ACQUIRE);
}

int gl_view_release_direct(void)
{
  if (!gl_inited) return 1;
  sys_lock_enter(&draw_lock);
  int failed = direct_release_failed;
  int any = direct_cache_count > 0 || __atomic_load_n(&direct_sync_mask, __ATOMIC_ACQUIRE) != 0;
  if (any && !failed) {
    if (ev_direct_released) ResetEvent(ev_direct_released);
    __atomic_store_n(&direct_release_req, 1, __ATOMIC_RELEASE);
  }
  sys_lock_leave(&draw_lock);
  if (failed) return 0;
  if (!any) return 1;
  u32 start = GetTickCount(), last_poke = start - 50u;
  for (;;) {
    if (!__atomic_load_n(&direct_release_req, __ATOMIC_ACQUIRE)) break;
    u32 now = GetTickCount();
    if (now - start >= DIRECT_RELEASE_WAIT_MS) break;
    if (!__atomic_load_n(&gl_closed, __ATOMIC_ACQUIRE) &&
        __atomic_load_n(&gl_visible, __ATOMIC_ACQUIRE) &&
        decoder_on_frame && now - last_poke >= 50u) {
      last_poke = now;
      decoder_on_frame();
    }
    u32 rem = DIRECT_RELEASE_WAIT_MS - (now - start);
    u32 step = rem < 20u ? rem : 20u;
    if (ev_direct_released) WaitForSingleObject(ev_direct_released, step);
    else Sleep(step);
  }
  sys_lock_enter(&draw_lock);
  int still_any = direct_cache_count > 0 || __atomic_load_n(&direct_sync_mask, __ATOMIC_ACQUIRE) != 0;
  int still_failed = direct_release_failed;
  __atomic_store_n(&direct_release_req, 0, __ATOMIC_RELEASE);
  if (still_any) direct_release_failed = 1;
  sys_lock_leave(&draw_lock);
  return !still_any && !still_failed;
}

void gl_view_shutdown(void)
{
  __atomic_store_n(&gl_closed, 1, __ATOMIC_RELEASE);
}
