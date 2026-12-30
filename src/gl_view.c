#include "app.h"

enum {
  GL_CONTEXT_LOST = 0x0507,
  GL_VERSION = 0x1F02,
  GL_TRIANGLES = 4,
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
  GL_FRAGMENT_SHADER = 0x8B30,
  GL_VERTEX_SHADER = 0x8B31,
  GL_COMPILE_STATUS = 0x8B81,
  GL_LINK_STATUS = 0x8B82,
  EGL_NATIVE_PIXMAP_KHR = 0x30B0,
  EGL_IMAGE_PRESERVED_KHR = 0x30D2,
  EGL_SYNC_FENCE_KHR = 0x30F9,
  EGL_TIMEOUT_EXPIRED_KHR = 0x30F5,
  EGL_CONDITION_SATISFIED_KHR = 0x30F6,
  EGL_NONE = 0x3038,
  PIXMAP_BGRA8888 = 2,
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
  X(void, Viewport, (int, int, int, int)) \
  X(void, GetIntegerv, (unsigned, int *)) \
  X(unsigned char, IsEnabled, (unsigned)) \
  X(void, Enable, (unsigned)) \
  X(void, Disable, (unsigned)) \
  X(void, DrawArrays, (unsigned, int, int)) \
  X(void, EGLImageTargetTexture2DOES, (unsigned, void *))

#define DECL_GL(ret, name, args) static ret (*gl##name) args;
GL_FUNCS(DECL_GL)
#undef DECL_GL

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
static struct {
  unsigned id;
  int frame;
  int x, top, width, height;
} direct_prog;
static enum { PROGRAM_COLD, PROGRAM_RETRY, PROGRAM_READY } program_state;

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

volatile int gl_view_state;

static int load_egl(void)
{
  HANDLE dll = sys_load_dll("libEGL.dll");
  if (!dll) return 0;
  egl_api.get_context = sys_sym(dll, "eglGetCurrentContext");
  egl_api.get_display = sys_sym(dll, "eglGetCurrentDisplay");
  void *(*get_proc)(const char *) = sys_sym(dll, "eglGetProcAddress");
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
  if (!complete) return 0;
  ev_direct_released = CreateEventW(0, 1, 0, 0);
  gl_inited = 1;
  return 1;
}

int gl_view_context_ready(void)
{
  return gl_ready > 0;
}

int gl_view_failed(void)
{
  return gl_ready < 0;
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
  program_state = PROGRAM_COLD;
  memset(&direct_prog, 0, sizeof direct_prog);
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

static const char direct_frag_src[] =
  "#version 300 es\n"
  "precision highp float; precision highp int;"
  "uniform highp sampler2D y; uniform ivec4 frame; out vec4 color;"
  "vec2 chroma(ivec2 p) {"
  "  p = clamp(p, ivec2(0), frame.zw / 2 - 1);"
  "  vec4 uv = texelFetch(y, ivec2(p.x >> 1, textureSize(y, 0).y * 2 / 3 + p.y), 0).bgra;"
  "  return (p.x & 1) == 0 ? uv.xy : uv.zw;"
  "}"
  "void main() {"
  "  ivec2 p = (ivec2(gl_FragCoord.xy) - frame.xy) * ivec2(1, -1);"
  "  vec4 bytes = texelFetch(y, ivec2(p.x >> 2, p.y), 0).bgra;"
  "  float l = (bytes[p.x & 3] - 16.0 / 255.0) * 1.1644;"
  "  ivec2 a = p >> 1, b = a + (p & 1) * 2 - 1;"
  "  vec2 d = mix(mix(chroma(a), chroma(ivec2(b.x, a.y)), 0.25),"
  "               mix(chroma(ivec2(a.x, b.y)), chroma(b), 0.25), 0.25) - 128.0 / 255.0;"
  "  color = vec4(l + 1.596 * d.y, l - 0.3918 * d.x - 0.813 * d.y, l + 2.0172 * d.x, 1.0);"
  "}";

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

static int build_program(void)
{
  unsigned id = glCreateProgram();
  if (!id) return 0;
  int ok = 0;
  if (attach_shader(id, GL_VERTEX_SHADER, direct_vert_src) &&
      attach_shader(id, GL_FRAGMENT_SHADER, direct_frag_src)) {
    glLinkProgram(id);
    glGetProgramiv(id, GL_LINK_STATUS, &ok);
  }
  if (!ok || (direct_prog.frame = glGetUniformLocation(id, "frame")) < 0) {
    glDeleteProgram(id);
    return 0;
  }
  direct_prog.id = id;
  return 1;
}

static void draw_nv12(unsigned tex, int x, int top, int w, int h)
{
  glUseProgram(direct_prog.id);
  if (direct_prog.x != x || direct_prog.top != top || direct_prog.width != w || direct_prog.height != h) {
    glUniform4i(direct_prog.frame, x, top - 1, w, h);
    direct_prog.x = x;
    direct_prog.top = top;
    direct_prog.width = w;
    direct_prog.height = h;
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

static int prepare_program(void)
{
  if (program_state == PROGRAM_READY) return 1;
  program_state = PROGRAM_RETRY;
  int ok = build_program();
  if (drain_errors() || !ok) {
    if (gl_ready > 0) {
      if (direct_prog.id) glDeleteProgram(direct_prog.id);
      memset(&direct_prog, 0, sizeof direct_prog);
      drain_errors();
    }
    return 0;
  }
  program_state = PROGRAM_READY;
  return 1;
}

static void warmup_program(void)
{
  if (program_state != PROGRAM_COLD || !__atomic_load_n(&gl_visible, __ATOMIC_ACQUIRE) ||
      !carplay_is_connecting() || !egl_api.get_context() || drain_errors()) return;
  prepare_program();
}

static void *make_egl_image(void *dpy, const decoder_image *image)
{
  static const int keep[] = { EGL_IMAGE_PRESERVED_KHR, 1, EGL_NONE };
  u32 pixmap[4] = { (u32)(image->stride / 4), (u32)(image->rows * 3 / 2), PIXMAP_BGRA8888, (u32)(size_t)image->data };
  return dpy ? egl_api.create_image(dpy, 0, EGL_NATIVE_PIXMAP_KHR, pixmap, keep) : 0;
}

static void poll_direct_fences_locked(void)
{
  u32 mask = __atomic_load_n(&direct_sync_mask, __ATOMIC_ACQUIRE);
  if (!mask) return;
  u32 done = 0, live = 0;
  for (int i = 0; mask; i++, mask >>= 1) {
    if (!(mask & 1u)) continue;
    direct_slot *slot = &direct_cache[i];
    if (!slot->sync) continue;
    int st = slot->sync_display ? egl_api.client_wait_sync(slot->sync_display, slot->sync, 0, 0) : 0;
    if (st == EGL_CONDITION_SATISFIED_KHR && egl_api.destroy_sync(slot->sync_display, slot->sync)) {
      slot->sync = 0;
      slot->sync_display = 0;
      done |= 1u << (unsigned)i;
    } else {
      live |= 1u << (unsigned)i;
      if (st != EGL_TIMEOUT_EXPIRED_KHR) gl_view_state = -1;
    }
  }
  __atomic_store_n(&direct_sync_mask, live, __ATOMIC_RELEASE);
  if (done) decoder_direct_gpu_done(direct_cache_gen, done);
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
  if (direct_cache_count && direct_cache_gen != image->gen && !release_direct_cache_gl()) return 0;
  direct_slot *slot = &direct_cache[image->idx];
  if (slot->handle) {
    if (slot->tex && slot->data == image->data) return slot;
    if (!release_direct_cache_gl()) return 0;
  }
  if (drain_errors() < 0) return 0;
  void *dpy = egl_api.get_display();
  void *handle = make_egl_image(dpy, image);
  unsigned tex = 0;
  if (handle) {
    glGenTextures(1, &tex);
    if (tex) {
      glBindTexture(GL_TEXTURE_2D, tex);
      glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST);
      glEGLImageTargetTexture2DOES(GL_TEXTURE_2D, handle);
    }
  }
  int ok = !drain_errors() && handle && tex;
  if (!ok && gl_ready > 0) {
    if (tex) glDeleteTextures(1, &tex);
    tex = 0;
    if (drain_errors()) direct_release_failed = 1;
    if (handle && egl_api.destroy_image(dpy, handle)) handle = 0;
  }
  if (!handle) return 0;
  slot->display = dpy;
  slot->handle = handle;
  slot->tex = tex;
  slot->data = image->data;
  direct_cache_gen = image->gen;
  direct_cache_count++;
  if (ok) return slot;
  direct_release_failed = 1;
  return 0;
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

static int service_direct_release_locked(void)
{
  if (!__atomic_load_n(&direct_release_req, __ATOMIC_ACQUIRE)) return 0;
  release_direct_cache_gl();
  if (gl_view_state < 0) gl_ready = -1;
  __atomic_store_n(&direct_release_req, 0, __ATOMIC_RELEASE);
  if (ev_direct_released) SetEvent(ev_direct_released);
  return 1;
}

static void draw_locked(void)
{
  int x, y, w, h, fw = 0, fh = 0;
  decoder_image image;
  if (!gl_ready && egl_api.get_context()) {
    static const char es3[] = "OpenGL ES 3.";
    const char *version = glGetString(GL_VERSION);
    if (drain_errors() >= 0) {
      if (version && strlen(version) >= sizeof es3 && !memcmp(version, es3, sizeof es3 - 1)) gl_ready = 1;
      else gl_ready = gl_view_state = -1;
    }
  }
  if (service_direct_release_locked()) return;
  poll_direct_fences_locked();
  sys_lock_enter(&view_lock);
  x = vx; y = vy; w = vw; h = vh;
  sys_lock_leave(&view_lock);
  if (gl_ready <= 0 || gl_view_state < 0) return;
  if (w <= 0 || h <= 0) {
    warmup_program();
    return;
  }
  if (!carplay_is_showing()) return;
  if (!decoder_take_gl(&fw, &fh, &image)) return;
  if (fw != w || fh != h) {
    decoder_release_gl(1, -1);
    return;
  }

  int gpu_slot = -1, fatal = 0;
  qt_state qt = {0};
  if (drain_errors() < 0) goto release;
  if (!prepare_program() || !save_qt(&qt)) {
    fatal = 1;
    goto release;
  }
  direct_slot *slot = ensure_cached_slot(&image);
  if (!slot) {
    if (gl_ready > 0) fatal = 1;
    goto restore;
  }

  int top = qt.viewport[3] - y;
  glViewport(x, top - h, w, h);
  draw_nv12(slot->tex, x, top, w, h);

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
    if (direct_cache_count || __atomic_load_n(&direct_sync_mask, __ATOMIC_ACQUIRE)) direct_release_failed = 1;
    decoder_release_gl(!direct_release_failed, -1);
    return;
  }
  if (fatal && !direct_release_failed) {
    if (release_direct_cache_gl()) gpu_slot = -2;
  }
  if (fatal || direct_release_failed) {
    gl_ready = gl_view_state = -1;
  }
  decoder_release_gl(!direct_release_failed, direct_release_failed ? -1 : gpu_slot);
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
        now - last_poke >= 50u) {
      last_poke = now;
      shell_on_frame();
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
