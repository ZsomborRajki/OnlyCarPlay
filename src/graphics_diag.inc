enum {
  GL_VENDOR = 0x1F00, GL_RENDERER = 0x1F01,
  GL_EXTENSIONS = 0x1F03, GL_SHADING_LANGUAGE_VERSION = 0x8B8C,
  GL_MAJOR_VERSION = 0x821B, GL_MINOR_VERSION = 0x821C, GL_NUM_EXTENSIONS = 0x821D,
  GL_MAX_TEXTURE_SIZE = 0x0D33, GL_MAX_VERTEX_ATTRIBS = 0x8869,
  GL_MAX_TEXTURE_IMAGE_UNITS = 0x8872, GL_MAX_SAMPLES = 0x8D57,
  GL_VERTEX_ARRAY_BINDING = 0x85B5,
  GL_RED = 0x1903, GL_RG = 0x8227, GL_R8 = 0x8229, GL_RG8 = 0x822B,
  GL_SYNC_GPU_COMMANDS_COMPLETE = 0x9117, GL_ALREADY_SIGNALED = 0x911A,
  GL_TIMEOUT_EXPIRED = 0x911B, GL_CONDITION_SATISFIED = 0x911C,
  EGL_VENDOR = 0x3053, EGL_VERSION = 0x3054, EGL_EXTENSIONS = 0x3055, EGL_CLIENT_APIS = 0x308D,
  EXT_LIMIT = 12 * 1024, PROBE_WIDTH = 8
};

static char graphics_report[32 * 1024];
static unsigned graphics_length;

static void append(const char *s)
{
  while (*s && graphics_length < sizeof graphics_report) graphics_report[graphics_length++] = *s++;
}

static void field(const char *key, const char *s, unsigned limit)
{
  append(key);
  append("=");
  if (!s) s = "(unavailable)";
  unsigned i = 0;
  while (i < limit && s[i] && graphics_length < sizeof graphics_report) {
    unsigned char c = s[i++];
    graphics_report[graphics_length++] = c >= 32 && c <= 126 ? c : ' ';
  }
  if (s[i]) append(" [truncated]");
  append("\n");
}

static void line(const char *key, const char *value)
{
  field(key, value, 256);
}

static int limit(const char *key, unsigned name)
{
  int n = -1;
  glGetIntegerv(name, &n);
  if (drain_errors() || n < 0) {
    line(key, "unavailable");
    return -1;
  }
  char digits[12];
  char *p = digits + sizeof digits;
  *--p = 0;
  unsigned v = n;
  do {
    *--p = '0' + v % 10;
    v /= 10;
  } while (v);
  line(key, p);
  return n;
}

static void *resolve_gl(const char *name)
{
  void *proc = sys_sym(graphics_gl, name);
  if (!proc && graphics_proc) proc = graphics_proc(name);
  line(name, proc ? "resolved" : "missing");
  return proc;
}

static void extensions(int run)
{
  const char *(*get)(unsigned, unsigned) = resolve_gl("glGetStringi");
  int count = run ? limit("GL_NUM_EXTENSIONS", GL_NUM_EXTENSIONS) : -1;
  if (get && count >= 0) {
    unsigned before = graphics_length;
    append("GL_EXTENSIONS=");
    unsigned end = graphics_length + EXT_LIMIT;
    if (end > sizeof graphics_report) end = sizeof graphics_report;
    for (int i = 0; i < count; i++) {
      const char *token = get(GL_EXTENSIONS, i);
      if (!token || !*token) {
        graphics_length = before;
        break;
      }
      if (i) append(" ");
      while (*token && graphics_length < end) {
        unsigned char c = *token++;
        graphics_report[graphics_length++] = c >= 32 && c <= 126 ? c : ' ';
      }
      if (*token || (graphics_length == end && i + 1 < count)) {
        append(" [truncated]");
        break;
      }
    }
    if (!drain_errors() && graphics_length > before) {
      append("\n");
      line("extensions.indexed", "passed");
      return;
    }
    graphics_length = before;
    line("extensions.indexed", "failed");
  } else {
    line("extensions.indexed", "skipped");
  }
  field("GL_EXTENSIONS", glGetString && (gl_ready >= 0 || gl_view_state < 0) ? glGetString(GL_EXTENSIONS) : 0, EXT_LIMIT);
}

static const char *probe_vao(void)
{
  void (*gen)(int, unsigned *) = resolve_gl("glGenVertexArrays");
  void (*bind)(unsigned) = resolve_gl("glBindVertexArray");
  void (*del)(int, const unsigned *) = resolve_gl("glDeleteVertexArrays");
  unsigned char (*is_vao)(unsigned) = resolve_gl("glIsVertexArray");
  if (!gen || !bind || !del || !is_vao) return "skipped";
  int prev = 0, current = 0;
  unsigned vao = 0;
  glGetIntegerv(GL_VERTEX_ARRAY_BINDING, &prev);
  if (drain_errors()) return "failed";
  gen(1, &vao);
  if (!vao) {
    drain_errors();
    return "failed";
  }
  bind(vao);
  glGetIntegerv(GL_VERTEX_ARRAY_BINDING, &current);
  int ok = (unsigned)current == vao && is_vao(vao);
  bind(prev);
  del(1, &vao);
  glGetIntegerv(GL_VERTEX_ARRAY_BINDING, &current);
  return !drain_errors() && ok && current == prev ? "passed" : "failed";
}

static const char *probe_gl_sync(void)
{
  void *(*create)(unsigned, unsigned) = resolve_gl("glFenceSync");
  unsigned (*poll)(void *, unsigned, u64) = resolve_gl("glClientWaitSync");
  void (*destroy)(void *) = resolve_gl("glDeleteSync");
  if (!create || !poll || !destroy) return "skipped";
  void *sync = create(GL_SYNC_GPU_COMMANDS_COMPLETE, 0);
  unsigned status = 0;
  if (sync) {
    status = poll(sync, 0, 0);
    destroy(sync);
  }
  if (drain_errors()) return "failed";
  if (status == GL_ALREADY_SIGNALED || status == GL_CONDITION_SATISFIED) return "signaled";
  return status == GL_TIMEOUT_EXPIRED ? "pending" : "failed";
}

static const char *probe_egl_sync(void *display)
{
  void *live;
  int status = test_egl_fence(display, &live);
  if (status < 0) return "create failed";
  line("fence.destroy", live ? "failed" : "passed");
  if (live) line("fence.destroy_retry", egl_api.destroy_sync(display, live) ? "passed" : "failed");
  if (status == EGL_CONDITION_SATISFIED_KHR) return "signaled";
  return status == EGL_TIMEOUT_EXPIRED_KHR ? "pending" : "failed";
}

static const char *probe_texture(int internal, unsigned format)
{
  unsigned tex = 0;
  make_nearest_tex(&tex);
  int ok = !drain_errors() && tex;
  if (ok) glTexImage2D(GL_TEXTURE_2D, 0, internal, 1, 1, 0, format, GL_UNSIGNED_BYTE, 0);
  if (gl_ready < 0) return "failed";
  if (tex) glDeleteTextures(1, &tex);
  return !drain_errors() && ok ? "passed" : "failed";
}

static const char *probe_nv12(int order)
{
  enum { W = PROBE_WIDTH, STRIDE = W + 4, ROWS = TEST_H + 2 };
  u8 source[ROWS * 3 / 2][STRIDE] = {0}, got[TEST_H * W * 4];
  direct_prog_t dp = {0};
  int linked = build_program(&dp, order);
  line(order ? "shader.rgba" : "shader.bgra", linked ? "passed" : "failed");
  if (!linked) {
    drain_errors();
    return "skipped";
  }
  for (int y = 0; y < TEST_H; y++) {
    for (int x = 0; x < W; x++) {
      int i = order || (x & 1) ? x : (x ^ 2);
      source[y][i] = want_y[y][x] = 16 + (y * 13 + x * 37) % 220;
      if (y < TEST_H / 2) source[ROWS + y][i] = want_c[y][x] = 64 + (y * 19 + x * 29) % 128;
    }
  }
  unsigned tex = 0;
  make_nearest_tex(&tex);
  int ok = 0;
  if (!drain_errors() && tex) {
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, STRIDE / 4, ROWS * 3 / 2, 0, GL_RGBA, GL_UNSIGNED_BYTE, source);
    if (!drain_errors()) ok = verify_pixels(&dp, tex, 0, W, TEST_H, got);
  }
  if (gl_ready > 0) {
    if (tex) glDeleteTextures(1, &tex);
    glDeleteProgram(dp.id);
    if (drain_errors()) return "failed";
  }
  return ok == 1 ? "passed" : "failed";
}

static void probe_offscreen(void)
{
  qt_state qt = {0};
  probe_target target = {0};
  if (!save_qt(&qt)) {
    line("offscreen.snapshot", "failed");
    return;
  }
  int complete = begin_probe(&target, PROBE_WIDTH);
  line("framebuffer.rgba", complete ? "passed" : "failed");
  if (complete) {
    line("texture.R8", probe_texture(GL_R8, GL_RED));
    if (gl_ready > 0) line("texture.RG8", probe_texture(GL_RG8, GL_RG));
    if (gl_ready > 0) line("pixels.nv12_bgra", probe_nv12(0));
    if (gl_ready > 0) line("pixels.nv12_rgba", probe_nv12(1));
  }
  end_probe(&target);
  if (gl_ready > 0) {
    restore_qt(&qt);
    line("offscreen.restore", drain_errors() ? "failed" : "passed");
  }
}

static void collect_graphics(int current, const char *version)
{
  const char *(*query)(void *, int) = sys_sym(graphics_egl, "eglQueryString");
  void *display = egl_api.get_display ? egl_api.get_display() : 0;
  line("iPlayView", APP_VERSION);
  if (!gl_inited) {
    line("playback", "disabled (missing renderer functions)");
#define MISSING_GL(ret, name, args) if (!gl##name) line("gl" #name, "missing");
    GL_FUNCS(MISSING_GL)
#undef MISSING_GL
    if (!graphics_proc) line("eglGetProcAddress", "missing");
    if (!egl_api.get_display) line("eglGetCurrentDisplay", "missing");
    if (!egl_api.get_context) line("eglGetCurrentContext", "missing");
  }
  if (!display || !current) {
    line("context", "no current EGL display/context");
    return;
  }
  if (gl_ready < 0 && !gl_view_state) {
    line("context", "lost");
    return;
  }
  line("context", "current (Qt afterRendering)");
  line("EGL_VENDOR", query ? query(display, EGL_VENDOR) : 0);
  line("EGL_VERSION", query ? query(display, EGL_VERSION) : 0);
  line("EGL_CLIENT_APIS", query ? query(display, EGL_CLIENT_APIS) : 0);
  field("EGL_EXTENSIONS", query ? query(display, EGL_EXTENSIONS) : 0, EXT_LIMIT);
  line("GL_VENDOR", glGetString ? glGetString(GL_VENDOR) : 0);
  line("GL_RENDERER", glGetString ? glGetString(GL_RENDERER) : 0);
  line("GL_VERSION", version);
  line("GL_SHADING_LANGUAGE_VERSION", glGetString ? glGetString(GL_SHADING_LANGUAGE_VERSION) : 0);
  line("eglCreateImageKHR", egl_api.create_image ? "resolved" : "missing");
  line("eglDestroyImageKHR", egl_api.destroy_image ? "resolved" : "missing");
  if (glEGLImageTargetTexture2DOES) line("glEGLImageTargetTexture2DOES", "resolved");
  line("eglCreateSyncKHR", egl_api.create_sync ? "resolved" : "missing");
  line("eglClientWaitSyncKHR", egl_api.client_wait_sync ? "resolved" : "missing");
  line("eglDestroySyncKHR", egl_api.destroy_sync ? "resolved" : "missing");
  line("native_pixmap.NV12_import", "untested");
  if (gl_inited && gl_ready < 0) line("playback", "disabled (requires OpenGL ES 3)");
  int run = gl_ready > 0 && !drain_errors();
  if (!run) line("probes", gl_ready > 0 ? "skipped (prior GL error)" : "skipped (renderer unavailable)");
  extensions(run);
  if (run && gl_ready > 0) {
#define LIMIT(name) if (gl_ready > 0) limit(#name, name)
    LIMIT(GL_MAJOR_VERSION);
    LIMIT(GL_MINOR_VERSION);
    LIMIT(GL_MAX_TEXTURE_SIZE);
    LIMIT(GL_MAX_VERTEX_ATTRIBS);
    LIMIT(GL_MAX_TEXTURE_IMAGE_UNITS);
    LIMIT(GL_MAX_SAMPLES);
#undef LIMIT
    if (gl_ready > 0) line("vao.bind_restore", probe_vao());
    if (gl_ready > 0) probe_offscreen();
    if (gl_ready > 0) line("gl_sync.poll_zero_timeout", probe_gl_sync());
  }
  line("fence.poll_zero_timeout", run && gl_ready > 0 ? probe_egl_sync(display) : "skipped");
  if (gl_ready < 0 && !gl_view_state) line("context", "lost");
}

static int usb_mount(const wchar_t *name)
{
  if (name[0] != L'U' || name[1] != L'H' || !name[2]) return 0;
  for (int i = 2; name[i]; i++) {
    if (name[i] < L'0' || name[i] > L'9') return 0;
  }
  return 1;
}

static DWORD write_graphics(void *unused)
{
  (void)unused;
  wchar_t path[320];
  wsprintfW(path, L"%sgraphics.txt", g_data_dir);
  sys_write_file(path, graphics_report, graphics_length);
  WIN32_FIND_DATAW fd;
  HANDLE search = FindFirstFileW(L"\\UH*", &fd);
  if (search != INVALID_HANDLE_VALUE) {
    do {
      if (!(fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) || !usb_mount(fd.cFileName)) continue;
      wsprintfW(path, L"\\%s\\iPlayView-graphics.txt", fd.cFileName);
      if (sys_write_file(path, graphics_report, graphics_length)) break;
    } while (FindNextFileW(search, &fd));
    FindClose(search);
  }
  return 0;
}

static void graphics_capture(int current, const char *version)
{
  static int attempts_left = 3;
  if (!attempts_left) return;
  if (!graphics_length) {
    collect_graphics(current, version);
    line("report_complete", "1");
  }
  attempts_left--;
  if (sys_spawn_thread(write_graphics, 0, 64 * 1024, 253)) attempts_left = 0;
}
