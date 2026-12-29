#include "app.h"

enum {
  GL_CONTEXT_LOST = 0x0507,
  GL_TRIANGLE_STRIP = 5,
  GL_UNSIGNED_BYTE = 0x1401,
  GL_FLOAT = 0x1406,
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
  GL_ONE = 1,
  GL_SRC_ALPHA = 0x0302,
  GL_ONE_MINUS_SRC_ALPHA = 0x0303,
  GL_BLEND_DST_RGB = 0x80C8,
  GL_BLEND_SRC_RGB = 0x80C9,
  GL_BLEND_DST_ALPHA = 0x80CA,
  GL_BLEND_SRC_ALPHA = 0x80CB,
  PILL_W = 84,
  PILL_H = 32,
  PILL_Y_OFFSET = 6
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

#define DECL_GL(ret, name, args) static ret (*gl##name) args;
GL_FUNCS(DECL_GL)
#undef DECL_GL

static sys_lock view_lock;
static int vx, vy, vw, vh;
static int gl_ready;
static unsigned gl_prog;
#if IPLAYVIEW_PITCHED_NV12
static void (*glUniform3fv)(int, int, const float *);
static int sample_bounds;
#endif
static unsigned gl_pill_prog;
static unsigned gl_vbo;
static unsigned gl_tex[4];
static int tex_w[2], tex_h[2], tex_slot;
static const float quad_verts[] = { -1, -1, 1, -1, -1, 1, 1, 1 };

volatile int gl_view_state;

int gl_view_init(void)
{
  sys_lock_init(&view_lock);
  HANDLE dll = sys_load_dll("libGLESv2.dll");
  if (!dll) return 0;
#if IPLAYVIEW_PITCHED_NV12
  if (!(glUniform3fv = sys_sym(dll, "glUniform3fv"))) return 0;
#endif
#define LOAD_GL(ret, name, args) if (!(gl##name = sys_sym(dll, "gl" #name))) return 0;
  GL_FUNCS(LOAD_GL)
#undef LOAD_GL
  return 1;
}

void gl_view_invalidate(void)
{
  gl_view_state = 0;
  gl_ready = 0;
  gl_prog = gl_pill_prog = gl_vbo = 0;
  memset(gl_tex, 0, sizeof gl_tex);
  memset(tex_w, 0, sizeof tex_w);
  memset(tex_h, 0, sizeof tex_h);
  tex_slot = 0;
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

static unsigned link_program(const char *fsrc)
{
  int ok = 0;
  unsigned vs = compile_shader(GL_VERTEX_SHADER, vert_src);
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

void gl_view_draw(void)
{
  static const unsigned caps[] = { GL_BLEND, GL_DEPTH_TEST, GL_SCISSOR_TEST, GL_CULL_FACE, GL_STENCIL_TEST };
  int x, y, w, h, fw = 0, fh = 0, pitch = 0, fresh = 0;
  const u8 *uv = 0;
  sys_lock_enter(&view_lock);
  x = vx; y = vy; w = vw; h = vh;
  sys_lock_leave(&view_lock);
  if (gl_ready < 0 || w <= 0 || h <= 0 || !carplay_is_showing() || carplay_overlay) return;
  const u8 *luma = decoder_take_gl(&uv, &fw, &fh, &pitch, &fresh);
  if (!luma || fw != w || fh != h) return;

  int s = fresh ? tex_slot ^ 1 : tex_slot;
  int resized = pitch != tex_w[s] || fh != tex_h[s];
  if (resized && drain_errors() < 0) return;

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
    if (resized && drain_errors() < 0) return;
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
      if (errors < 0) return;
      gl_view_state = 0;
      if (attempt) {
        gl_ready = gl_view_state = -1;
        glDeleteTextures(4, gl_tex);
        goto restore;
      }
    }
    tex_slot = s;
    if (resized) {
      tex_w[s] = pitch;
      tex_h[s] = fh;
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
    if (!enabled) glDisableVertexAttribArray(0);
    if ((unsigned)buf != gl_vbo) glBindBuffer(GL_ARRAY_BUFFER, (unsigned)buf);
    glVertexAttribPointer(0, size, (unsigned)type, (unsigned char)normalized, stride, ptr);
    gl_view_state = 1;
  }

restore:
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
