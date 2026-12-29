enum {
  GL_VENDOR = 0x1F00, GL_RENDERER = 0x1F01, GL_VERSION = 0x1F02,
  GL_EXTENSIONS = 0x1F03, GL_SHADING_LANGUAGE_VERSION = 0x8B8C,
  GL_VERTEX_ARRAY_BINDING_OES = 0x85B5,
  GL_TIME_ELAPSED_EXT = 0x88BF, GL_CURRENT_QUERY_EXT = 0x8865,
  GL_QUERY_RESULT_AVAILABLE_EXT = 0x8867, GL_RG_EXT = 0x8227,
  EGL_VENDOR = 0x3053, EGL_VERSION = 0x3054, EGL_EXTENSIONS = 0x3055, EGL_CLIENT_APIS = 0x308D,
  EXT_LIMIT = 12 * 1024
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

static int advertised(const char *list, const char *token)
{
  size_t len = strlen(token);
  unsigned i = 0;
  if (list) {
    while (i < EXT_LIMIT && list[i]) {
      if (list[i] == ' ') {
        i++;
        continue;
      }
      unsigned start = i;
      while (i < EXT_LIMIT && list[i] && list[i] != ' ') i++;
      if (i - start == len && (!list[i] || list[i] == ' ') && !memcmp(list + start, token, len)) {
        line(token, "advertised");
        return 1;
      }
    }
  }
  line(token, !list || list[i] ? "unknown" : "absent");
  return 0;
}

static void *resolve_graphics(HANDLE dll, const char *name)
{
  void *proc = sys_sym(dll, name);
  if (!proc && graphics_proc) proc = graphics_proc(name);
  line(name, proc ? "resolved" : "missing");
  return proc;
}

static const char *probe_vao(int run, const char *ext)
{
  int present = advertised(ext, "GL_OES_vertex_array_object");
  void (*gen)(int, unsigned *) = resolve_graphics(graphics_gl, "glGenVertexArraysOES");
  void (*bind)(unsigned) = resolve_graphics(graphics_gl, "glBindVertexArrayOES");
  void (*del)(int, const unsigned *) = resolve_graphics(graphics_gl, "glDeleteVertexArraysOES");
  unsigned char (*is_vao)(unsigned) = resolve_graphics(graphics_gl, "glIsVertexArrayOES");
  if (!run || !present || !gen || !bind || !del || !is_vao || gl_ready < 0) return "skipped";
  int prev = 0, current = 0;
  unsigned vao = 0;
  glGetIntegerv(GL_VERTEX_ARRAY_BINDING_OES, &prev);
  if (drain_errors()) return "failed to read binding";
  gen(1, &vao);
  if (vao) {
    bind(vao);
    glGetIntegerv(GL_VERTEX_ARRAY_BINDING_OES, &current);
  }
  int ok = vao && (unsigned)current == vao && is_vao(vao);
  bind((unsigned)prev);
  if (vao) del(1, &vao);
  glGetIntegerv(GL_VERTEX_ARRAY_BINDING_OES, &current);
  return !drain_errors() && ok && current == prev ? "passed" : "failed";
}

static const char *probe_timer(int run, const char *ext)
{
  int present = advertised(ext, "GL_EXT_disjoint_timer_query");
  void (*gen)(int, unsigned *) = resolve_graphics(graphics_gl, "glGenQueriesEXT");
  void (*begin)(unsigned, unsigned) = resolve_graphics(graphics_gl, "glBeginQueryEXT");
  void (*end)(unsigned) = resolve_graphics(graphics_gl, "glEndQueryEXT");
  void (*get)(unsigned, unsigned, int *) = resolve_graphics(graphics_gl, "glGetQueryivEXT");
  void (*status)(unsigned, unsigned, unsigned *) = resolve_graphics(graphics_gl, "glGetQueryObjectuivEXT");
  void (*del)(int, const unsigned *) = resolve_graphics(graphics_gl, "glDeleteQueriesEXT");
  resolve_graphics(graphics_gl, "glGetQueryObjectui64vEXT");
  resolve_graphics(graphics_gl, "glQueryCounterEXT");
  if (!run || !present || !gen || !begin || !end || !get || !status || !del || gl_ready < 0) return "skipped";
  int active = 0;
  get(GL_TIME_ELAPSED_EXT, GL_CURRENT_QUERY_EXT, &active);
  if (drain_errors()) return "failed to read current query";
  if (active) return "skipped (query active)";
  unsigned id = 0, ready = 0;
  gen(1, &id);
  if (id) begin(GL_TIME_ELAPSED_EXT, id);
  int ok = !drain_errors() && id;
  if (ok) {
    end(GL_TIME_ELAPSED_EXT);
    status(id, GL_QUERY_RESULT_AVAILABLE_EXT, &ready);
  }
  if (id) del(1, &id);
  if (drain_errors() || !ok) return "failed";
  return ready ? "passed (available)" : "passed (pending)";
}

static int compile_probe(unsigned shader, const char *src)
{
  int ok = 0;
  if (shader) {
    glShaderSource(shader, 1, &src, 0);
    glCompileShader(shader);
    glGetShaderiv(shader, GL_COMPILE_STATUS, &ok);
  }
  return ok;
}

static const char *probe_external_shader(int run, const char *ext)
{
  int present = advertised(ext, "GL_OES_EGL_image_external");
  void (*del_shader)(unsigned) = resolve_graphics(graphics_gl, "glDeleteShader");
  void (*del_program)(unsigned) = resolve_graphics(graphics_gl, "glDeleteProgram");
  if (!run || !present || !del_shader || !del_program || gl_ready < 0) return "skipped";
  unsigned vs = glCreateShader(GL_VERTEX_SHADER), fs = glCreateShader(GL_FRAGMENT_SHADER);
  unsigned program = 0;
  int linked = 0;
  if (compile_probe(vs, "void main(){gl_Position=vec4(0.0,0.0,0.0,1.0);}") &&
      compile_probe(fs, "#extension GL_OES_EGL_image_external : require\n"
                        "uniform lowp samplerExternalOES image;"
                        "void main(){gl_FragColor=texture2D(image,vec2(0.5));}")) {
    program = glCreateProgram();
    if (program) {
      glAttachShader(program, vs);
      glAttachShader(program, fs);
      glLinkProgram(program);
      glGetProgramiv(program, GL_LINK_STATUS, &linked);
      del_program(program);
    }
  }
  if (vs) del_shader(vs);
  if (fs) del_shader(fs);
  return !drain_errors() && linked ? "passed" : "failed";
}

static const char *probe_rg(int run, const char *ext, const char *version)
{
  if (!advertised(ext, "GL_EXT_texture_rg") || !run || gl_ready < 0 || !version) return "skipped";
  static const char es2[] = "OpenGL ES 2.";
  for (unsigned i = 0; es2[i]; i++) if (version[i] != es2[i]) return "skipped";
  int prev = 0;
  unsigned tex = 0;
  glGetIntegerv(GL_TEXTURE_BINDING_2D, &prev);
  if (drain_errors()) return "failed to read binding";
  glGenTextures(1, &tex);
  if (tex) glBindTexture(GL_TEXTURE_2D, tex);
  int current = 0;
  glGetIntegerv(GL_TEXTURE_BINDING_2D, &current);
  int bound = !drain_errors() && tex && (unsigned)current == tex;
  if (bound) glTexImage2D(GL_TEXTURE_2D, 0, GL_RG_EXT, 1, 1, 0, GL_RG_EXT, GL_UNSIGNED_BYTE, 0);
  glBindTexture(GL_TEXTURE_2D, (unsigned)prev);
  if (tex) glDeleteTextures(1, &tex);
  return !drain_errors() && bound ? "passed" : "failed";
}

static void probe_sync(int run, void *display, const char *ext)
{
  int fence = advertised(ext, "EGL_KHR_fence_sync");
  int wait = advertised(ext, "EGL_KHR_wait_sync");
  int (*server_wait)(void *, void *, int) = resolve_graphics(graphics_egl, "eglWaitSyncKHR");
  line("eglCreateSyncKHR", egl_api.create_sync ? "resolved" : "missing");
  line("eglClientWaitSyncKHR", egl_api.client_wait_sync ? "resolved" : "missing");
  line("eglDestroySyncKHR", egl_api.destroy_sync ? "resolved" : "missing");
  const char *poll = "skipped", *queued = "skipped";
  if (run && fence && gl_ready >= 0 && egl_api.create_sync && egl_api.client_wait_sync && egl_api.destroy_sync) {
    void *sync = egl_api.create_sync(display, EGL_SYNC_FENCE_KHR, 0);
    poll = "create failed";
    if (sync) {
      int st = egl_api.client_wait_sync(display, sync, 0, 0);
      poll = st == EGL_CONDITION_SATISFIED_KHR ? "signaled" : st == EGL_TIMEOUT_EXPIRED_KHR ? "pending" : "failed";
      if (wait && server_wait && (st == EGL_CONDITION_SATISFIED_KHR || st == EGL_TIMEOUT_EXPIRED_KHR))
        queued = server_wait(display, sync, 0) == 1 ? "accepted" : "failed";
      line("fence.destroy", egl_api.destroy_sync(display, sync) ? "passed" : "failed");
    }
  }
  line("fence.poll_zero_timeout", poll);
  line("wait_sync.server", queued);
}

static void collect_graphics(void)
{
  void *(*context)(void) = sys_sym(graphics_egl, "eglGetCurrentContext");
  const char *(*query)(void *, int) = sys_sym(graphics_egl, "eglQueryString");
  const char *(*get)(unsigned) = sys_sym(graphics_gl, "glGetString");
  void *display = egl_api.get_display ? egl_api.get_display() : 0;
  line("iPlayView", APP_VERSION);
  if (!gl_inited) {
    line("playback", "disabled (missing renderer functions)");
#define MISSING_GL(ret, name, args) if (!gl##name) line("gl" #name, "missing");
    GL_FUNCS(MISSING_GL)
#undef MISSING_GL
    if (!graphics_proc) line("eglGetProcAddress", "missing");
    if (!egl_api.get_display) line("eglGetCurrentDisplay", "missing");
  }
  if (!display || !context || !context()) {
    line("context", "no current EGL display/context or missing eglGetCurrentContext");
    return;
  }
  line("context", "current (Qt afterRendering)");
  const char *egl = query ? query(display, EGL_EXTENSIONS) : 0;
  line("EGL_VENDOR", query ? query(display, EGL_VENDOR) : 0);
  line("EGL_VERSION", query ? query(display, EGL_VERSION) : 0);
  line("EGL_CLIENT_APIS", query ? query(display, EGL_CLIENT_APIS) : 0);
  const char *gl = get ? get(GL_EXTENSIONS) : 0;
  const char *version = get ? get(GL_VERSION) : 0;
  line("GL_VENDOR", get ? get(GL_VENDOR) : 0);
  line("GL_RENDERER", get ? get(GL_RENDERER) : 0);
  line("GL_VERSION", version);
  line("GL_SHADING_LANGUAGE_VERSION", get ? get(GL_SHADING_LANGUAGE_VERSION) : 0);
  advertised(egl, "EGL_KHR_image");
  advertised(egl, "EGL_KHR_image_base");
  advertised(egl, "EGL_KHR_image_pixmap");
  advertised(gl, "GL_OES_EGL_image");
  line("eglCreateImageKHR", egl_api.create_image ? "resolved" : "missing");
  line("eglDestroyImageKHR", egl_api.destroy_image ? "resolved" : "missing");
  if (glEGLImageTargetTexture2DOES) line("glEGLImageTargetTexture2DOES", "resolved");
  line("external_image.NV12_import_and_sampling", "untested");
  advertised(gl, "GL_EXT_discard_framebuffer");
  resolve_graphics(graphics_gl, "glDiscardFramebufferEXT");
  line("discard_framebuffer", "untested");
  int run = gl_inited && !drain_errors();
  if (!gl_inited) line("probes", "skipped (missing renderer functions)");
  else if (!run) line("probes", "skipped (prior GL error)");
  line("vao.bind_restore", probe_vao(run, gl));
  line("timer.elapsed_begin_end_poll", probe_timer(run, gl));
  line("external_image.shader_compile_link", probe_external_shader(run, gl));
  line("texture_rg.allocate_1x1", probe_rg(run, gl, version));
  probe_sync(run, display, egl);
  if (gl_ready < 0) line("context", "lost");
  field("GL_EXTENSIONS", gl, EXT_LIMIT);
  field("EGL_EXTENSIONS", egl, EXT_LIMIT);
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

static void graphics_capture(void)
{
  static int attempts_left = 3;
  if (!attempts_left) return;
  if (!graphics_length) {
    collect_graphics();
    line("report_complete", "1");
  }
  attempts_left--;
  if (sys_spawn_thread(write_graphics, 0, 64 * 1024, 253)) attempts_left = 0;
}
