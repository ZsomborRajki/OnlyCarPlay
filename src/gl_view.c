#include "app.h"

enum {
  GL_CONTEXT_LOST = 0x0507,
  GL_TRIANGLE_STRIP = 5,
  GL_UNSIGNED_BYTE = 0x1401,
  GL_FLOAT = 0x1406,
  GL_RGBA = 0x1908,
  GL_LUMINANCE = 0x1909,
  GL_LUMINANCE_ALPHA = 0x190A,
  GL_TEXTURE_2D = 0x0DE1,
  GL_NEAREST = 0x2600,
  GL_LINEAR = 0x2601,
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
  GL_UNPACK_ALIGNMENT = 0x0CF5,
  GL_FRAMEBUFFER = 0x8D40,
  GL_FRAMEBUFFER_BINDING = 0x8CA6,
  GL_COLOR_ATTACHMENT0 = 0x8CE0,
  GL_FRAMEBUFFER_COMPLETE = 0x8CD5,
  GL_ONE = 1,
  GL_SRC_ALPHA = 0x0302,
  GL_ONE_MINUS_SRC_ALPHA = 0x0303,
  GL_BLEND_DST_RGB = 0x80C8,
  GL_BLEND_SRC_RGB = 0x80C9,
  GL_BLEND_DST_ALPHA = 0x80CA,
  GL_BLEND_SRC_ALPHA = 0x80CB,
  EGL_NATIVE_PIXMAP_KHR = 0x30B0,
  EGL_IMAGE_PRESERVED_KHR = 0x30D2,
  EGL_SYNC_FENCE_KHR = 0x30F9,
  EGL_TIMEOUT_EXPIRED_KHR = 0x30F5,
  EGL_CONDITION_SATISFIED_KHR = 0x30F6,
  EGL_NONE = 0x3038,
  PIXMAP_BGRA8888 = 2,
  PILL_W = 84,
  PILL_H = 32,
  PILL_Y_OFFSET = 6,
  TEST_H = 16,
  MAX_TEST_W = 800,
  DIRECT_POLICY_NO = 0,
  DIRECT_POLICY_NEW = 1,
  DIRECT_POLICY_GOOD = 2,
  DIRECT_RELEASE_WAIT_MS = 1000
};

#define GL_FUNCS(X) \
  X(unsigned, GetError, (void)) \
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
  X(void, DeleteTextures, (int, const unsigned *)) \
  X(void, GenTextures, (int, unsigned *)) \
  X(void, BindTexture, (unsigned, unsigned)) \
  X(void, ActiveTexture, (unsigned)) \
  X(void, TexParameteri, (unsigned, unsigned, int)) \
  X(void, PixelStorei, (unsigned, int)) \
  X(void, TexImage2D, (unsigned, int, int, int, int, int, unsigned, unsigned, const void *)) \
  X(void, TexSubImage2D, (unsigned, int, int, int, int, int, unsigned, unsigned, const void *)) \
  X(void, Viewport, (int, int, int, int)) \
  X(void, GetIntegerv, (unsigned, int *)) \
  X(unsigned char, IsEnabled, (unsigned)) \
  X(void, Enable, (unsigned)) \
  X(void, Disable, (unsigned)) \
  X(void, BlendFuncSeparate, (unsigned, unsigned, unsigned, unsigned)) \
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
  X(void, DrawArrays, (unsigned, int, int))

#define GL_OPT_FUNCS(X) \
  X(void, Uniform2fv, (int, int, const float *)) \
  X(void, Uniform3fv, (int, int, const float *)) \
  X(void, GenFramebuffers, (int, unsigned *)) \
  X(void, BindFramebuffer, (unsigned, unsigned)) \
  X(void, DeleteFramebuffers, (int, const unsigned *)) \
  X(void, FramebufferTexture2D, (unsigned, unsigned, unsigned, unsigned, int)) \
  X(unsigned, CheckFramebufferStatus, (unsigned)) \
  X(void, ReadPixels, (int, int, int, int, unsigned, unsigned, void *)) \
  X(void, EGLImageTargetTexture2DOES, (unsigned, void *))

#define DECL_GL(ret, name, args) static ret (*gl##name) args;
GL_FUNCS(DECL_GL)
GL_OPT_FUNCS(DECL_GL)
#undef DECL_GL

static void (*gl_finish)(void);

typedef struct {
  unsigned id;
  int part;
  int size;
  int layout;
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
static unsigned gl_prog;
#if IPLAYVIEW_PITCHED_NV12
static int sample_bounds;
#endif
static unsigned gl_pill_prog;
static unsigned gl_vbo;
static unsigned gl_tex[4];
static int tex_w[2], tex_h[2], tex_slot;
static const float quad_verts[] = { -1, -1, 1, -1, -1, 1, 1, 1 };

static int direct_policy, direct_try_marked;
static direct_prog_t direct_progs[2];
static int direct_order = -1;
static int direct_looks;
static u32 direct_cur_gen, direct_frames;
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
static int direct_use_fence;
static volatile u32 direct_sync_mask;
static volatile int direct_release_req;
static int direct_release_failed;
static HANDLE ev_direct_released;

static u8 want_y[TEST_H][MAX_TEST_W] __attribute__((aligned(16)));
static u8 want_c[TEST_H / 2 + 2][MAX_TEST_W] __attribute__((aligned(16)));

volatile int gl_view_state;

static void mark_path(wchar_t *out, const wchar_t *name)
{
  wsprintfW(out, L"%s%s", g_data_dir, name);
}

static int has_mark(const wchar_t *name)
{
  wchar_t w[320];
  mark_path(w, name);
  return GetFileAttributesW(w) != INVALID_FILE_ATTRIBUTES;
}

static void set_mark(const wchar_t *name, int on)
{
  wchar_t w[320];
  mark_path(w, name);
  if (on) sys_write_file(w, "1", 1);
  else DeleteFileW(w);
}

static void set_try_mark(int on)
{
  if (direct_try_marked == on) return;
  direct_try_marked = on;
  set_mark(L"direct.try", on);
}

static int init_direct_policy(int have_opt_gl)
{
  if (!have_opt_gl) return DIRECT_POLICY_NO;
  if (has_mark(L"direct.try")) {
    int twice = has_mark(L"direct.try2");
    set_mark(L"direct.try", 0);
    set_mark(L"direct.try2", !twice);
    if (twice) set_mark(L"direct.bad", 1);
    return DIRECT_POLICY_NO;
  }
  if (has_mark(L"direct.bad")) return DIRECT_POLICY_NO;
  if (has_mark(L"direct.good")) return DIRECT_POLICY_GOOD;
  return DIRECT_POLICY_NEW;
}

static int load_egl(void)
{
  HANDLE dll = sys_load_dll("libEGL.dll");
  if (!dll) return 0;
  egl_api.get_display = sys_sym(dll, "eglGetCurrentDisplay");
  void *(*get_proc)(const char *) = sys_sym(dll, "eglGetProcAddress");
  if (!egl_api.get_display || !get_proc) return 0;
  egl_api.create_image = get_proc("eglCreateImageKHR");
  egl_api.destroy_image = get_proc("eglDestroyImageKHR");
  egl_api.create_sync = get_proc("eglCreateSyncKHR");
  egl_api.destroy_sync = get_proc("eglDestroySyncKHR");
  egl_api.client_wait_sync = get_proc("eglClientWaitSyncKHR");
  direct_use_fence = egl_api.create_sync && egl_api.destroy_sync && egl_api.client_wait_sync;
  return egl_api.create_image && egl_api.destroy_image;
}

int gl_view_init(void)
{
  sys_lock_init(&view_lock);
  sys_lock_init(&draw_lock);
  gl_inited = 1;
  HANDLE dll = sys_load_dll("libGLESv2.dll");
  if (!dll) return 0;
#if IPLAYVIEW_PITCHED_NV12
  if (!(glUniform3fv = sys_sym(dll, "glUniform3fv"))) return 0;
#endif
#define LOAD_GL(ret, name, args) if (!(gl##name = sys_sym(dll, "gl" #name))) return 0;
  GL_FUNCS(LOAD_GL)
#undef LOAD_GL
  int have_opt = 1;
#define LOAD_OPT(ret, name, args) if (!(gl##name = sys_sym(dll, "gl" #name))) have_opt = 0;
  GL_OPT_FUNCS(LOAD_OPT)
#undef LOAD_OPT
  gl_finish = sys_sym(dll, "glFinish");
  direct_policy = init_direct_policy(have_opt && gl_finish && load_egl());
  if (direct_policy != DIRECT_POLICY_NO) ev_direct_released = CreateEventW(0, 1, 0, 0);
  decoder_set_direct_enabled(direct_policy != DIRECT_POLICY_NO);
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
    if (direct_cache[i].sync_display && egl_api.destroy_sync &&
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
  gl_prog = gl_pill_prog = gl_vbo = 0;
  memset(gl_tex, 0, sizeof gl_tex);
  memset(tex_w, 0, sizeof tex_w);
  memset(tex_h, 0, sizeof tex_h);
  tex_slot = 0;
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
  if (!remaining && ok) {
    direct_cache_gen = 0;
    set_try_mark(0);
  }
  if (!ok) direct_release_failed = 1;
  __atomic_store_n(&direct_release_req, 0, __ATOMIC_RELEASE);
  if (ev_direct_released) SetEvent(ev_direct_released);
  direct_order = -1;
  direct_looks = 0;
  if (direct_policy != DIRECT_POLICY_NO) {
    decoder_release_gl(ok && !direct_release_failed ? DECODER_DIRECT_PROBE : -1,
                       ok && !direct_release_failed ? -2 : -1);
  }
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

static const char vert_src[] =
  "attribute highp vec2 p; varying highp vec2 v;"
  "void main() { v = vec2(p.x * 0.5 + 0.5, 0.5 - p.y * 0.5); gl_Position = vec4(p, 0.0, 1.0); }";

static const char direct_vert_src[] =
  "attribute highp vec2 p; uniform highp vec2 part; varying highp vec2 v;"
  "void main() { v = vec2(p.x * 0.5 + 0.5, part.x + (0.5 - p.y * 0.5) * part.y); gl_Position = vec4(p, 0.0, 1.0); }";

static const char frag_src[] =
  "uniform sampler2D y; uniform sampler2D c; varying highp vec2 v;"
#if IPLAYVIEW_PITCHED_NV12
  "uniform highp vec3 bounds;"
  "void main() {"
  "  highp float x = v.x * bounds.x;"
  "  mediump float l = texture2D(y, vec2(min(x, bounds.y), v.y)).r;"
  "  mediump vec2 u = texture2D(c, vec2(min(x, bounds.z), v.y)).ra;"
#else
  "void main() {"
  "  mediump float l = texture2D(y, v).r;"
  "  mediump vec2 u = texture2D(c, v).ra;"
#endif
  "  mediump vec3 rgb = vec3(l) * 1.1644 + vec3(-0.8742, 0.5318, -1.0856);"
  "  gl_FragColor = vec4(rgb.r + 1.596 * u.y, rgb.g - 0.3918 * u.x - 0.813 * u.y, rgb.b + 2.0172 * u.x, 1.0);"
  "}";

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

static const char pill_frag_src[] =
  "varying highp vec2 v;"
  "void main() {"
  "  mediump vec2 q = abs(v - vec2(0.5)) * vec2(84.0, 32.0) - vec2(26.0, 0.0);"
  "  mediump float d = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - 15.0;"
  "  if (d > 0.5) discard;"
  "  mediump float rim = smoothstep(-2.0, -0.5, d);"
  "  mediump vec2 p = (v - vec2(0.5)) * vec2(84.0, 32.0);"
  "  mediump float bar = 0.0;"
  "  if (abs(p.x) < 15.0 && (abs(p.y + 5.0) < 1.1 || abs(p.y) < 1.1 || abs(p.y - 5.0) < 1.1)) bar = 1.0;"
  "  mediump float knob = step(length(p - vec2(-6.0, -5.0)), 2.4) +"
  "                       step(length(p - vec2(6.0, 0.0)), 2.4) +"
  "                       step(length(p - vec2(-2.0, 5.0)), 2.4);"
  "  mediump float icon = clamp(bar + knob, 0.0, 1.0);"
  "  mediump float edge = 1.0 - smoothstep(-0.5, 0.5, d);"
  "  mediump vec3 col = mix(vec3(0.08, 0.12, 0.16), vec3(0.95, 0.98, 1.0), max(icon, rim * 0.35));"
  "  gl_FragColor = vec4(col, mix(0.68, 0.96, icon) * edge);"
  "}";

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

static unsigned link_program(const char *fsrc)
{
  return link_program_vs(vert_src, fsrc);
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
    int st = (slot->sync_display && egl_api.client_wait_sync)
      ? egl_api.client_wait_sync(slot->sync_display, slot->sync, 0, 0) : 0;
    if (st == EGL_CONDITION_SATISFIED_KHR) {
      if (egl_api.destroy_sync && egl_api.destroy_sync(slot->sync_display, slot->sync)) {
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
    decoder_release_gl(-1, -1);
  }
}

static int release_direct_cache_gl(void)
{
  if (!direct_cache_count) {
    set_try_mark(0);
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
  gl_finish();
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
  if (!remaining && ok) {
    direct_cache_gen = 0;
    set_try_mark(0);
  }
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
  if (direct_policy != DIRECT_POLICY_GOOD) set_try_mark(1);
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
    if (!release_direct_cache_gl()) return 0;
    direct_policy = DIRECT_POLICY_NO;
    decoder_set_direct_enabled(0);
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
  glActiveTexture(GL_TEXTURE0);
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

static int direct_verify(const decoder_image *image, int cw, int ch)
{
  const u8 *src = image->data;
  int stride = image->stride, rows = image->rows;
  if (cw <= 0 || cw > MAX_TEST_W || ch < TEST_H) return -2;
  int best_start = -1, best_span = 40;
  for (int s = 0; s <= ch - TEST_H; s += TEST_H) {
    const u8 *row = src + (u32)(s + 3) * (u32)stride;
    int low = 255, high = 0;
    for (int x = 0; x < cw; x += 5) {
      int v = row[x];
      if (v < low) low = v;
      if (v > high) high = v;
    }
    if (high - low > best_span) {
      best_span = high - low;
      best_start = s;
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
  glActiveTexture(GL_TEXTURE0);
  make_nearest_tex(&fbo_tex);
  glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, cw, TEST_H, 0, GL_RGBA, GL_UNSIGNED_BYTE, 0);
  glGenFramebuffers(1, &fbo);
  glBindFramebuffer(GL_FRAMEBUFFER, fbo);
  glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, fbo_tex, 0);
  unsigned status = glCheckFramebufferStatus(GL_FRAMEBUFFER);
  direct_slot *slot = (!drain_errors() && status == GL_FRAMEBUFFER_COMPLETE) ? ensure_cached_slot(image) : 0;
  if (slot) {
    int bgra = verify_order(0, slot->tex, best_start, cw, ch, stride, rows, got);
    int rgba = gl_ready > 0 ? verify_order(1, slot->tex, best_start, cw, ch, stride, rows, got) : -1;
    if (bgra >= 0 && rgba >= 0 && (bgra || rgba)) result = bgra && rgba ? -1 : rgba;
  }
  if (gl_ready > 0) {
    glBindFramebuffer(GL_FRAMEBUFFER, (unsigned)prev_fbo);
    glDeleteFramebuffers(1, &fbo);
    glDeleteTextures(1, &fbo_tex);
  }
  ihu_free(got);
  return result;
}

static int probe_image(const decoder_image *image, int cw, int ch)
{
  if (direct_cur_gen != image->gen) {
    direct_cur_gen = image->gen;
    direct_looks = 0;
  }
  int res = direct_verify(image, cw, ch);
  if (gl_ready < 0 || direct_release_failed) return -1;
  if (direct_policy == DIRECT_POLICY_NO) return DECODER_DIRECT_OFF;
  if (res == -1) {
    if (direct_cache_count && !release_direct_cache_gl()) return -1;
    return ++direct_looks < 600 ? DECODER_DIRECT_PROBE : DECODER_DIRECT_OFF;
  }
  if (res >= 0) {
    direct_order = res;
    direct_frames = 0;
    return DECODER_DIRECT_ALL;
  }
  if (direct_cache_count && !release_direct_cache_gl()) return -1;
  if (res == -2) {
    set_mark(L"direct.bad", 1);
    set_mark(L"direct.try2", 0);
    direct_policy = DIRECT_POLICY_NO;
    decoder_set_direct_enabled(0);
  }
  return DECODER_DIRECT_OFF;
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
  unsigned prog = link_program(frag_src);
  if (!prog) return -1;
  glUseProgram(prog);
  glUniform1i(glGetUniformLocation(prog, "y"), 0);
  glUniform1i(glGetUniformLocation(prog, "c"), 1);
#if IPLAYVIEW_PITCHED_NV12
  sample_bounds = glGetUniformLocation(prog, "bounds");
  if (sample_bounds < 0) return -1;
#endif
  gl_pill_prog = link_program(pill_frag_src);
  glGenTextures(4, gl_tex);
  for (int i = 0; i < 4; i++) {
    if (!gl_tex[i]) return -1;
    int filter = (i & 1) ? GL_LINEAR : GL_NEAREST;
    glBindTexture(GL_TEXTURE_2D, gl_tex[i]);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, filter);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, filter);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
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
  gl_prog = prog;
  return 1;
}

static void draw_locked(void)
{
  static const unsigned caps[] = { GL_BLEND, GL_DEPTH_TEST, GL_SCISSOR_TEST, GL_CULL_FACE, GL_STENCIL_TEST };
  int x, y, w, h, fw = 0, fh = 0, pitch = 0, fresh = 0;
  const u8 *uv = 0;
  decoder_image image;
  if (service_direct_release_locked()) return;
  poll_direct_fences_locked();
  sys_lock_enter(&view_lock);
  x = vx; y = vy; w = vw; h = vh;
  sys_lock_leave(&view_lock);
  if (gl_ready < 0 || w <= 0 || h <= 0 || !carplay_is_showing() || carplay_overlay) return;
  const u8 *luma = decoder_take_gl(&uv, &fw, &fh, &pitch, &fresh, &image);
  if (!luma || fw != w || fh != h) {
    if (image.mode) decoder_release_gl(image.mode, -1);
    return;
  }

  int s = fresh ? tex_slot ^ 1 : tex_slot;
  int resized = pitch != tex_w[s] || fh != tex_h[s];
  if (resized && image.mode != DECODER_DIRECT_ALL && drain_errors() < 0) {
    if (image.mode) decoder_release_gl(DECODER_DIRECT_OFF, -1);
    return;
  }

  int vp[4], prev_prog, prev_buf, prev_unit, prev_tex0, prev_tex1, prev_align = 4;
  int src_rgb = 0, dst_rgb = 0, src_a = 0, dst_a = 0;
  int save_blend = !gl_ready || gl_pill_prog;
  unsigned char prev_caps[5];
  glGetIntegerv(GL_VIEWPORT, vp);
  glGetIntegerv(GL_CURRENT_PROGRAM, &prev_prog);
  glGetIntegerv(GL_ARRAY_BUFFER_BINDING, &prev_buf);
  glGetIntegerv(GL_ACTIVE_TEXTURE, &prev_unit);
  if (save_blend) {
    glGetIntegerv(GL_BLEND_SRC_RGB, &src_rgb);
    glGetIntegerv(GL_BLEND_DST_RGB, &dst_rgb);
    glGetIntegerv(GL_BLEND_SRC_ALPHA, &src_a);
    glGetIntegerv(GL_BLEND_DST_ALPHA, &dst_a);
  }
  glActiveTexture(GL_TEXTURE0 + 1);
  glGetIntegerv(GL_TEXTURE_BINDING_2D, &prev_tex1);
  glActiveTexture(GL_TEXTURE0);
  glGetIntegerv(GL_TEXTURE_BINDING_2D, &prev_tex0);
  for (int i = 0; i < 5; i++) {
    prev_caps[i] = glIsEnabled(caps[i]);
    if (prev_caps[i]) glDisable(caps[i]);
  }

  if (!gl_ready) {
    gl_ready = setup_pipeline();
    if (gl_ready < 0) gl_view_state = -1;
  }
  int align_changed = 0;
  if (gl_ready > 0) {
    int mode = image.mode, draw_error = 0, gpu_slot = -1;
    int use_direct = mode == DECODER_DIRECT_ALL;
    direct_slot *slot = 0;
    if (use_direct) {
      if (drain_errors() < 0) {
        if (direct_cache_count) direct_release_failed = 1;
        mode = direct_cache_count || direct_release_failed ? -1 : DECODER_DIRECT_OFF;
        goto release;
      }
      slot = direct_order >= 0 && direct_progs[direct_order].id ? ensure_cached_slot(&image) : 0;
      if (!slot) {
        if (!direct_release_failed && gl_ready > 0 && direct_cache_count) release_direct_cache_gl();
        mode = direct_release_failed ? -1 : DECODER_DIRECT_OFF;
        gpu_slot = direct_release_failed ? -1 : -2;
        goto release;
      }
      const direct_prog_t *dp = &direct_progs[direct_order];
      const float part[2] = { 0.0f, 1.0f };
      const float size[2] = { (float)fw, (float)fh };
      const float layout[3] = { (float)(image.stride / 4), (float)image.rows, (float)(image.rows * 3 / 2) };
      glUseProgram(dp->id);
      glUniform2fv(dp->part, 1, part);
      glUniform2fv(dp->size, 1, size);
      glUniform3fv(dp->layout, 1, layout);
      glActiveTexture(GL_TEXTURE0);
      glBindTexture(GL_TEXTURE_2D, slot->tex);
    } else {
      glUseProgram(gl_prog);
#if IPLAYVIEW_PITCHED_NV12
      float bounds[] = { (float)fw / pitch, (fw - 0.5f) / pitch, (fw - 1.0f) / pitch };
      glUniform3fv(sample_bounds, 1, bounds);
#endif
      if (resized || fresh) {
        glGetIntegerv(GL_UNPACK_ALIGNMENT, &prev_align);
        if (prev_align != 4) {
          glPixelStorei(GL_UNPACK_ALIGNMENT, 4);
          align_changed = 1;
        }
      }
      if (resized && drain_errors() < 0) goto release;
      for (int attempt = 0; ; attempt++) {
        glActiveTexture(GL_TEXTURE0 + 1);
        glBindTexture(GL_TEXTURE_2D, gl_tex[s * 2 + 1]);
        if (resized) glTexImage2D(GL_TEXTURE_2D, 0, GL_LUMINANCE_ALPHA, pitch / 2, fh / 2, 0, GL_LUMINANCE_ALPHA, GL_UNSIGNED_BYTE, uv);
        else if (fresh) glTexSubImage2D(GL_TEXTURE_2D, 0, 0, 0, pitch / 2, fh / 2, GL_LUMINANCE_ALPHA, GL_UNSIGNED_BYTE, uv);
        glActiveTexture(GL_TEXTURE0);
        glBindTexture(GL_TEXTURE_2D, gl_tex[s * 2]);
        if (resized) glTexImage2D(GL_TEXTURE_2D, 0, GL_LUMINANCE, pitch, fh, 0, GL_LUMINANCE, GL_UNSIGNED_BYTE, luma);
        else if (fresh) glTexSubImage2D(GL_TEXTURE_2D, 0, 0, 0, pitch, fh, GL_LUMINANCE, GL_UNSIGNED_BYTE, luma);
        int errors = resized ? drain_errors() : 0;
        if (!errors) break;
        if (errors < 0) goto release;
        gl_view_state = 0;
        if (attempt) {
          gl_ready = gl_view_state = -1;
          glDeleteTextures(4, gl_tex);
          goto release;
        }
      }
      tex_slot = s;
      if (resized) {
        tex_w[s] = pitch;
        tex_h[s] = fh;
      }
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
    glViewport(x, vp[3] - y - h, w, h);
    glBindBuffer(GL_ARRAY_BUFFER, gl_vbo);
    if (!enabled) glEnableVertexAttribArray(0);
    glVertexAttribPointer(0, 2, GL_FLOAT, 0, 0, gl_vbo ? 0 : quad_verts);
    glDrawArrays(GL_TRIANGLE_STRIP, 0, 4);
    if (use_direct) {
      if (direct_use_fence) {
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
            direct_use_fence = 0;
            gl_finish();
            if (!destroy_direct_syncs_locked()) direct_release_failed = 1;
            else gpu_slot = -2;
          }
        }
      } else {
        gl_finish();
        gpu_slot = -2;
      }
    }
    if (gl_pill_prog) {
      int px = FULL_X + (FULL_W - PILL_W) / 2;
      int py = FULL_Y + PILL_Y_OFFSET;
      glEnable(GL_BLEND);
      glBlendFuncSeparate(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA, GL_ONE, GL_ONE_MINUS_SRC_ALPHA);
      glUseProgram(gl_pill_prog);
      glViewport(px, vp[3] - py - PILL_H, PILL_W, PILL_H);
      glDrawArrays(GL_TRIANGLE_STRIP, 0, 4);
      glDisable(GL_BLEND);
    }
    if (mode == DECODER_DIRECT_PROBE) {
      if (!drain_errors()) mode = probe_image(&image, fw, fh);
      if (gl_ready < 0) goto release;
    }
    if (!enabled) glDisableVertexAttribArray(0);
    if ((unsigned)buf != gl_vbo) glBindBuffer(GL_ARRAY_BUFFER, (unsigned)buf);
    glVertexAttribPointer(0, size, (unsigned)type, (unsigned char)normalized, stride, ptr);
    gl_view_state = 1;
release:
    if (use_direct && gl_ready > 0) draw_error = drain_errors();
    if (gl_ready < 0 && !gl_view_state) {
      if (image.mode) {
        if (direct_cache_count) direct_release_failed = 1;
        decoder_release_gl(direct_cache_count || direct_release_failed ? -1 : DECODER_DIRECT_OFF, -1);
      }
      return;
    }
    if (image.mode) {
      if (direct_release_failed) {
        mode = -1;
        gpu_slot = -1;
      } else if (use_direct && draw_error) {
        if (!release_direct_cache_gl()) {
          mode = -1;
          gpu_slot = -1;
        } else {
          mode = DECODER_DIRECT_OFF;
          gpu_slot = -2;
          direct_policy = DIRECT_POLICY_NO;
          decoder_set_direct_enabled(0);
        }
      } else if (mode == DECODER_DIRECT_OFF && direct_cache_count) {
        if (!release_direct_cache_gl()) {
          mode = -1;
          gpu_slot = -1;
        } else {
          gpu_slot = -2;
        }
      }
      if (mode == DECODER_DIRECT_OFF) set_try_mark(0);
      if (use_direct && mode == DECODER_DIRECT_ALL && fresh && direct_policy != DIRECT_POLICY_GOOD && ++direct_frames >= 100) {
        direct_policy = DIRECT_POLICY_GOOD;
        set_mark(L"direct.good", 1);
        set_mark(L"direct.try2", 0);
        set_try_mark(0);
      }
      decoder_release_gl(mode, gpu_slot);
      if (gl_ready < 0 && !gl_view_state) return;
    }
  } else if (image.mode) {
    decoder_release_gl(DECODER_DIRECT_OFF, -1);
  }

  if (save_blend && gl_pill_prog) glBlendFuncSeparate((unsigned)src_rgb, (unsigned)dst_rgb, (unsigned)src_a, (unsigned)dst_a);
  for (int i = 0; i < 5; i++) {
    if (prev_caps[i]) glEnable(caps[i]);
  }
  if (align_changed) glPixelStorei(GL_UNPACK_ALIGNMENT, prev_align);
  glActiveTexture(GL_TEXTURE0 + 1);
  glBindTexture(GL_TEXTURE_2D, (unsigned)prev_tex1);
  glActiveTexture(GL_TEXTURE0);
  glBindTexture(GL_TEXTURE_2D, (unsigned)prev_tex0);
  if ((unsigned)prev_unit != GL_TEXTURE0) glActiveTexture((unsigned)prev_unit);
  glBindBuffer(GL_ARRAY_BUFFER, (unsigned)prev_buf);
  glUseProgram((unsigned)prev_prog);
  glViewport(vp[0], vp[1], vp[2], vp[3]);
}

void gl_view_draw(void)
{
  if (!gl_inited) return;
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

void gl_view_release_gl(void)
{
  if (!gl_inited) return;
  sys_lock_enter(&draw_lock);
  if (!__atomic_load_n(&gl_closed, __ATOMIC_ACQUIRE)) service_direct_release_locked();
  sys_lock_leave(&draw_lock);
}

int gl_view_needs_release(void)
{
  return __atomic_load_n(&direct_release_req, __ATOMIC_ACQUIRE);
}

int gl_view_release_direct(void)
{
  if (!gl_inited) {
    set_try_mark(0);
    return 1;
  }
  sys_lock_enter(&draw_lock);
  int failed = direct_release_failed;
  int any = direct_cache_count > 0;
  if (any && !failed) {
    if (ev_direct_released) ResetEvent(ev_direct_released);
    __atomic_store_n(&direct_release_req, 1, __ATOMIC_RELEASE);
  }
  sys_lock_leave(&draw_lock);
  if (failed) return 0;
  if (!any) {
    set_try_mark(0);
    return 1;
  }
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
  int still_any = direct_cache_count > 0;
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
