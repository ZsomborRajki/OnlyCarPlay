#include "app.h"

enum {
  GL_CONTEXT_LOST = 0x0507,
  GL_TRIANGLE_STRIP = 5,
  GL_UNSIGNED_BYTE = 0x1401,
  GL_FLOAT = 0x1406,
  GL_RGBA = 0x1908,
  GL_TEXTURE_2D = 0x0DE1,
  GL_NEAREST = 0x2600,
  GL_CLAMP_TO_EDGE = 0x812F,
  GL_TEXTURE_MAG_FILTER = 0x2800,
  GL_TEXTURE_MIN_FILTER = 0x2801,
  GL_TEXTURE_WRAP_S = 0x2802,
  GL_TEXTURE_WRAP_T = 0x2803,
  GL_BLEND = 0x0BE2,
  GL_DEPTH_TEST = 0x0B71,
  GL_SCISSOR_TEST = 0x0C11,
  GL_CULL_FACE = 0x0B44,
  GL_STENCIL_TEST = 0x0B90,
  GL_VIEWPORT = 0x0BA2,
  GL_CURRENT_PROGRAM = 0x8B8D,
  GL_ARRAY_BUFFER = 0x8892,
  GL_ARRAY_BUFFER_BINDING = 0x8894,
  GL_BUFFER_SIZE = 0x8764,
  GL_STATIC_DRAW = 0x88E4,
  GL_TEXTURE0 = 0x84C0,
  GL_ACTIVE_TEXTURE = 0x84E0,
  GL_TEXTURE_BINDING_2D = 0x8069,
  GL_VERTEX_ATTRIB_ARRAY_ENABLED = 0x8622,
  GL_VERTEX_ATTRIB_ARRAY_SIZE = 0x8623,
  GL_VERTEX_ATTRIB_ARRAY_STRIDE = 0x8624,
  GL_VERTEX_ATTRIB_ARRAY_TYPE = 0x8625,
  GL_VERTEX_ATTRIB_ARRAY_POINTER = 0x8645,
  GL_VERTEX_ATTRIB_ARRAY_NORMALIZED = 0x886A,
  GL_VERTEX_ATTRIB_ARRAY_BUFFER_BINDING = 0x889F,
  GL_FRAGMENT_SHADER = 0x8B30,
  GL_VERTEX_SHADER = 0x8B31,
  GL_COMPILE_STATUS = 0x8B81,
  GL_LINK_STATUS = 0x8B82,
  GL_FRAMEBUFFER = 0x8D40,
  GL_FRAMEBUFFER_BINDING = 0x8CA6,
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
  X(unsigned, GetError, (void)) \
  X(void, Finish, (void)) \
  X(unsigned, CreateShader, (unsigned)) \
  X(void, ShaderSource, (unsigned, int, const char *const *, const int *)) \
  X(void, CompileShader, (unsigned)) \
  X(void, GetShaderiv, (unsigned, unsigned, int *)) \
  X(unsigned, CreateProgram, (void)) \
  X(void, AttachShader, (unsigned, unsigned)) \
  X(void, BindAttribLocation, (unsigned, unsigned, const char *)) \
  X(void, LinkProgram, (unsigned)) \
  X(void, GetProgramiv, (unsigned, unsigned, int *)) \
  X(void, UseProgram, (unsigned)) \
  X(int, GetUniformLocation, (unsigned, const char *)) \
  X(void, Uniform1i, (int, int)) \
  X(void, Uniform2fv, (int, int, const float *)) \
  X(void, Uniform3fv, (int, int, const float *)) \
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
  X(void, GenBuffers, (int, unsigned *)) \
  X(void, DeleteBuffers, (int, const unsigned *)) \
  X(void, BufferData, (unsigned, int, const void *, unsigned)) \
  X(void, GetBufferParameteriv, (unsigned, unsigned, int *)) \
  X(void, BindBuffer, (unsigned, unsigned)) \
  X(void, GetVertexAttribiv, (unsigned, unsigned, int *)) \
  X(void, GetVertexAttribPointerv, (unsigned, unsigned, void **)) \
  X(void, EnableVertexAttribArray, (unsigned)) \
  X(void, DisableVertexAttribArray, (unsigned)) \
  X(void, VertexAttribPointer, (unsigned, int, unsigned, unsigned char, int, const void *)) \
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
  int part;
  int size;
  int layout;
  int width, height, stride, rows;
} direct_prog_t;

static struct {
  void *(*get_display)(void);
  void *(*create_image)(void *, void *, unsigned, void *, const int *);
  unsigned (*destroy_image)(void *, void *);
  void *(*create_sync)(void *, unsigned, const int *);
  unsigned (*destroy_sync)(void *, void *);
  int (*client_wait_sync)(void *, void *, int, u64);
} egl_api;

static sys_lock view_lock, draw_lock;
static int vx, vy, vw, vh;
static int gl_inited, gl_ready, gl_closed, gl_visible;
static unsigned gl_vbo;
static const float quad_verts[] = { -1, -1, 1, -1, -1, 1, 1, 1 };

static direct_prog_t direct_progs[2];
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
  egl_api.get_display = sys_sym(dll, "eglGetCurrentDisplay");
  void *(*get_proc)(const char *) = sys_sym(dll, "eglGetProcAddress");
#if IPLAYVIEW_GRAPHICS_DIAG
  graphics_egl = dll;
  graphics_proc = get_proc;
#endif
  if (!egl_api.get_display || !get_proc) return 0;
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
#if IPLAYVIEW_GRAPHICS_DIAG
  graphics_gl = dll;
  int complete = 1;
#define LOAD_GL(ret, name, args) if (!(gl##name = sys_sym(dll, "gl" #name))) complete = 0;
#else
#define LOAD_GL(ret, name, args) if (!(gl##name = sys_sym(dll, "gl" #name))) return 0;
#endif
  GL_FUNCS(LOAD_GL)
#undef LOAD_GL
#if IPLAYVIEW_GRAPHICS_DIAG
  if (!load_egl() || !complete) return graphics_egl != 0;
#else
  if (!load_egl()) return 0;
#endif
  ev_direct_released = CreateEventW(0, 1, 0, 0);
  gl_inited = 1;
  return 1;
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
  gl_vbo = 0;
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
  "attribute highp vec2 p; uniform highp vec2 part; varying highp vec2 v;"
  "void main() { v = vec2(p.x * 0.5 + 0.5, part.x + (0.5 - p.y * 0.5) * part.y); gl_Position = vec4(p, 0.0, 1.0); }";

#define DIRECT_FRAG_BODY \
  "uniform sampler2D y; uniform highp vec2 size; uniform highp vec3 layout; varying highp vec2 v;" \
  "mediump vec4 four(highp float at, highp float row) { return texture2D(y, vec2((at + 0.5) / layout.x, (row + 0.5) / layout.z)).BYTES; }" \
  "mediump vec2 pair(highp vec2 p) {" \
  "  p = clamp(p, vec2(0.0), size * 0.5 - 1.0);" \
  "  highp float at = floor(p.x * 0.5); mediump vec4 t = four(at, layout.y + p.y);" \
  "  return p.x - at * 2.0 < 0.5 ? t.xy : t.zw;" \
  "}" \
  "void main() {" \
  "  highp vec2 spot = floor(v * size); highp float at = floor(spot.x * 0.25), k = spot.x - at * 4.0;" \
  "  mediump vec4 t = four(at, spot.y);" \
  "  mediump float l = k < 1.5 ? (k < 0.5 ? t.x : t.y) : (k < 2.5 ? t.z : t.w);" \
  "  highp vec2 p = spot * 0.5 - 0.25, p0 = floor(p); mediump vec2 f = p - p0;" \
  "  mediump vec2 d = mix(mix(pair(p0), pair(p0 + vec2(1.0, 0.0)), f.x), mix(pair(p0 + vec2(0.0, 1.0)), pair(p0 + vec2(1.0, 1.0)), f.x), f.y);" \
  "  l = (l - 0.0627) * 1.1644; d -= 0.502;" \
  "  gl_FragColor = vec4(l + 1.596 * d.y, l - 0.3918 * d.x - 0.813 * d.y, l + 2.0172 * d.x, 1.0);" \
  "}"

static const char *const direct_frag_src[2] = {
  "#define BYTES bgra\n" DIRECT_FRAG_BODY,
  "#define BYTES rgba\n" DIRECT_FRAG_BODY
};

static unsigned compile_shader(unsigned kind, const char *src)
{
  int ok = 0;
  unsigned s = glCreateShader(kind);
  glShaderSource(s, 1, &src, 0);
  glCompileShader(s);
  glGetShaderiv(s, GL_COMPILE_STATUS, &ok);
  return ok ? s : 0;
}

static unsigned link_program_vs(const char *vsrc, const char *fsrc)
{
  int ok = 0;
  unsigned vs = compile_shader(GL_VERTEX_SHADER, vsrc);
  unsigned fs = compile_shader(GL_FRAGMENT_SHADER, fsrc);
  if (!vs || !fs) return 0;
  unsigned prog = glCreateProgram();
  glAttachShader(prog, vs);
  glAttachShader(prog, fs);
  glBindAttribLocation(prog, 0, "p");
  glLinkProgram(prog);
  glGetProgramiv(prog, GL_LINK_STATUS, &ok);
  return ok ? prog : 0;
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

static int ensure_direct_prog(int order)
{
  if (direct_progs[order].id) return 1;
  unsigned id = link_program_vs(direct_vert_src, direct_frag_src[order]);
  if (!id) return 0;
  glUseProgram(id);
  glUniform1i(glGetUniformLocation(id, "y"), 0);
  direct_progs[order].id = id;
  direct_progs[order].part = glGetUniformLocation(id, "part");
  direct_progs[order].size = glGetUniformLocation(id, "size");
  direct_progs[order].layout = glGetUniformLocation(id, "layout");
  return 1;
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
  glBindTexture(GL_TEXTURE_2D, *tex);
  glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST);
  glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
  glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
  glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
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

static int verify_order(int order, unsigned tex, int start_row, int cw, int ch, int stride, int rows, u8 *got)
{
  if (!ensure_direct_prog(order)) return -1;
  const direct_prog_t *dp = &direct_progs[order];
  const float part[2] = { (float)start_row / (float)ch, (float)TEST_H / (float)ch };
  const float size[2] = { (float)cw, (float)ch };
  const float layout[3] = { (float)(stride / 4), (float)rows, (float)(rows * 3 / 2) };
  glUseProgram(dp->id);
  glUniform2fv(dp->part, 1, part);
  glUniform2fv(dp->size, 1, size);
  glUniform3fv(dp->layout, 1, layout);
  glBindTexture(GL_TEXTURE_2D, tex);
  glViewport(0, 0, cw, TEST_H);
  glDrawArrays(GL_TRIANGLE_STRIP, 0, 4);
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
  int prev_fbo = 0, result = -2;
  unsigned fbo = 0, fbo_tex = 0;
  glGetIntegerv(GL_FRAMEBUFFER_BINDING, &prev_fbo);
  make_nearest_tex(&fbo_tex);
  glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, cw, TEST_H, 0, GL_RGBA, GL_UNSIGNED_BYTE, 0);
  glGenFramebuffers(1, &fbo);
  glBindFramebuffer(GL_FRAMEBUFFER, fbo);
  glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, fbo_tex, 0);
  unsigned status = glCheckFramebufferStatus(GL_FRAMEBUFFER);
  if (!drain_errors() && status == GL_FRAMEBUFFER_COMPLETE) {
    int bgra = verify_order(0, slot->tex, best_start, cw, ch, stride, rows, got);
    int rgba = gl_ready > 0 ? verify_order(1, slot->tex, best_start, cw, ch, stride, rows, got) : -1;
    if (bgra >= 0 && rgba >= 0 && (bgra || rgba)) result = bgra && rgba ? -1 : rgba;
    if (result >= 0) {
      void *sync = slot->display ? egl_api.create_sync(slot->display, EGL_SYNC_FENCE_KHR, 0) : 0;
      if (!sync) {
        result = -3;
      } else {
        int st = egl_api.client_wait_sync(slot->display, sync, 0, 0);
        if (st != EGL_CONDITION_SATISFIED_KHR && st != EGL_TIMEOUT_EXPIRED_KHR) result = -3;
        if (!egl_api.destroy_sync(slot->display, sync)) {
          slot->sync = sync;
          slot->sync_display = slot->display;
          __atomic_or_fetch(&direct_sync_mask, 1u << (unsigned)image->idx, __ATOMIC_RELEASE);
          result = -3;
        }
      }
    }
  }
  if (gl_ready > 0) {
    glBindFramebuffer(GL_FRAMEBUFFER, (unsigned)prev_fbo);
    glDeleteFramebuffers(1, &fbo);
    glDeleteTextures(1, &fbo_tex);
  }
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

static int setup_pipeline(void)
{
  if (direct_order >= 0 && !ensure_direct_prog(direct_order)) {
    return drain_errors() < 0 ? -1 : -2;
  }
  glGenBuffers(1, &gl_vbo);
  if (gl_vbo) {
    int buf_size = 0;
    glBindBuffer(GL_ARRAY_BUFFER, gl_vbo);
    glBufferData(GL_ARRAY_BUFFER, (int)sizeof quad_verts, quad_verts, GL_STATIC_DRAW);
    glGetBufferParameteriv(GL_ARRAY_BUFFER, GL_BUFFER_SIZE, &buf_size);
    if (buf_size != (int)sizeof quad_verts) {
      glBindBuffer(GL_ARRAY_BUFFER, 0);
      glDeleteBuffers(1, &gl_vbo);
      gl_vbo = 0;
    }
  }
  return drain_errors() < 0 ? -1 : 1;
}

#if IPLAYVIEW_GRAPHICS_DIAG
#include "graphics_diag.inc"
#endif

static void draw_locked(void)
{
  static const unsigned caps[] = { GL_BLEND, GL_DEPTH_TEST, GL_SCISSOR_TEST, GL_CULL_FACE, GL_STENCIL_TEST };
  int x, y, w, h, fw = 0, fh = 0;
  decoder_image image;
#if IPLAYVIEW_GRAPHICS_DIAG
  graphics_capture();
  if (!gl_inited) return;
#endif
  if (service_direct_release_locked()) return;
  poll_direct_fences_locked();
  sys_lock_enter(&view_lock);
  x = vx; y = vy; w = vw; h = vh;
  sys_lock_leave(&view_lock);
  if (gl_ready < 0 || w <= 0 || h <= 0 || !carplay_is_showing()) return;
  if (!decoder_take_gl(&fw, &fh, &image)) return;
  if (fw != w || fh != h) {
    diag_skip_gl_size();
    decoder_release_gl(1, -1);
    return;
  }
#if IPLAYVIEW_DIAG
  u64 draw_enter_t = diag_now(), draw_submit_t = 0;
#endif

  int vp[4], prev_prog, prev_buf, prev_unit, prev_tex0;
  unsigned char prev_caps[5];
  glGetIntegerv(GL_VIEWPORT, vp);
  glGetIntegerv(GL_CURRENT_PROGRAM, &prev_prog);
  glGetIntegerv(GL_ARRAY_BUFFER_BINDING, &prev_buf);
  glGetIntegerv(GL_ACTIVE_TEXTURE, &prev_unit);
  if ((unsigned)prev_unit != GL_TEXTURE0) glActiveTexture(GL_TEXTURE0);
  glGetIntegerv(GL_TEXTURE_BINDING_2D, &prev_tex0);
  for (int i = 0; i < 5; i++) {
    prev_caps[i] = glIsEnabled(caps[i]);
    if (prev_caps[i]) glDisable(caps[i]);
  }

  int gpu_slot = -1, fatal = 0, drew = 0;
  if (!gl_ready) {
    if (drain_errors() < 0) goto release;
    int st = setup_pipeline();
    if (st < 0) {
      gl_ready = -1;
      if (st == -2) gl_view_state = -1;
      goto release;
    }
    gl_ready = 1;
  }
  if (drain_errors() < 0) goto release;

  direct_slot *slot = ensure_cached_slot(&image);
  if (!slot) {
    if (gl_ready > 0) fatal = 1;
    goto release;
  }

  int enabled, buf, size, type, normalized, stride;
  void *ptr;
  glGetVertexAttribiv(0, GL_VERTEX_ATTRIB_ARRAY_ENABLED, &enabled);
  glGetVertexAttribiv(0, GL_VERTEX_ATTRIB_ARRAY_BUFFER_BINDING, &buf);
  glGetVertexAttribiv(0, GL_VERTEX_ATTRIB_ARRAY_SIZE, &size);
  glGetVertexAttribiv(0, GL_VERTEX_ATTRIB_ARRAY_TYPE, &type);
  glGetVertexAttribiv(0, GL_VERTEX_ATTRIB_ARRAY_NORMALIZED, &normalized);
  glGetVertexAttribiv(0, GL_VERTEX_ATTRIB_ARRAY_STRIDE, &stride);
  glGetVertexAttribPointerv(0, GL_VERTEX_ATTRIB_ARRAY_POINTER, &ptr);
  glBindBuffer(GL_ARRAY_BUFFER, gl_vbo);
  if (!enabled) glEnableVertexAttribArray(0);
  glVertexAttribPointer(0, 2, GL_FLOAT, 0, 0, gl_vbo ? 0 : quad_verts);

  if (direct_order < 0) {
    if (direct_cur_gen != image.gen) {
      direct_cur_gen = image.gen;
      direct_looks = 0;
    }
    int res = direct_verify(&image, slot, fw, fh);
    if (gl_ready < 0) goto restore_attrib;
    if (res == -1) {
      if (++direct_looks >= PROBE_MAX_LOOKS) fatal = 1;
      else diag_skip_gl_probe();
      goto restore_attrib;
    }
    if (res < 0) {
      fatal = 1;
      goto restore_attrib;
    }
    direct_order = res;
    direct_looks = 0;
  }

  direct_prog_t *dp = &direct_progs[direct_order];
  glUseProgram(dp->id);
  if (dp->width != fw || dp->height != fh || dp->stride != image.stride || dp->rows != image.rows) {
    const float part[2] = { 0.0f, 1.0f };
    const float size_u[2] = { (float)fw, (float)fh };
    const float layout[3] = { (float)(image.stride / 4), (float)image.rows, (float)(image.rows * 3 / 2) };
    glUniform2fv(dp->part, 1, part);
    glUniform2fv(dp->size, 1, size_u);
    glUniform3fv(dp->layout, 1, layout);
    dp->width = fw;
    dp->height = fh;
    dp->stride = image.stride;
    dp->rows = image.rows;
  }
  glBindTexture(GL_TEXTURE_2D, slot->tex);
  glViewport(x, vp[3] - y - h, w, h);
  glDrawArrays(GL_TRIANGLE_STRIP, 0, 4);
#if IPLAYVIEW_DIAG
  draw_submit_t = diag_now();
#endif
  drew = 1;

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

restore_attrib:
  if (gl_ready > 0) {
    if (!enabled) glDisableVertexAttribArray(0);
    if ((unsigned)buf != gl_vbo) glBindBuffer(GL_ARRAY_BUFFER, (unsigned)buf);
    glVertexAttribPointer(0, size, (unsigned)type, (unsigned char)normalized, stride, ptr);
    int err = drew ? drain_errors() : 0;
    if (err > 0) fatal = 1;
    if (drew && !fatal && !direct_release_failed && gl_ready > 0) gl_view_state = 1;
  }

release:
  if (gl_ready < 0 && !gl_view_state) {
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
  } else if (gl_ready < 0) {
    diag_fail_gl_draw();
  }
  decoder_release_gl(!direct_release_failed, direct_release_failed ? -1 : gpu_slot);

  for (int i = 0; i < 5; i++) {
    if (prev_caps[i]) glEnable(caps[i]);
  }
  glBindTexture(GL_TEXTURE_2D, (unsigned)prev_tex0);
  if ((unsigned)prev_unit != GL_TEXTURE0) glActiveTexture((unsigned)prev_unit);
  glBindBuffer(GL_ARRAY_BUFFER, (unsigned)prev_buf);
  glUseProgram((unsigned)prev_prog);
  glViewport(vp[0], vp[1], vp[2], vp[3]);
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
