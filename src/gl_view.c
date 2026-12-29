#include "app.h"

enum {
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
  GL_TEXTURE0 = 0x84C0,
  GL_ACTIVE_TEXTURE = 0x84E0,
  GL_TEXTURE_BINDING_2D = 0x8069,
  GL_VERTEX_ATTRIB_ARRAY_ENABLED = 0x8622,
  GL_FRAGMENT_SHADER = 0x8B30,
  GL_VERTEX_SHADER = 0x8B31,
  GL_COMPILE_STATUS = 0x8B81,
  GL_LINK_STATUS = 0x8B82,
  GL_UNPACK_ALIGNMENT = 0x0CF5
};

#define GL_FUNCS(X) \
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
  X(void, BindBuffer, (unsigned, unsigned)) \
  X(void, GetVertexAttribiv, (unsigned, unsigned, int *)) \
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
static unsigned gl_tex[4];
static int tex_w[2], tex_h[2], tex_slot;

volatile int gl_view_state;

int gl_view_init(void)
{
  sys_lock_init(&view_lock);
  HANDLE dll = sys_load_dll("libGLESv2.dll");
  if (!dll) return 0;
#define LOAD_GL(ret, name, args) if (!(gl##name = sys_sym(dll, "gl" #name))) return 0;
  GL_FUNCS(LOAD_GL)
#undef LOAD_GL
  return 1;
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
  "void main() {"
  "  mediump float l = (texture2D(y, v).r - 0.0627) * 1.1644;"
  "  mediump vec2 d = texture2D(c, v).ra - 0.502;"
  "  gl_FragColor = vec4(l + 1.596 * d.y, l - 0.3918 * d.x - 0.813 * d.y, l + 2.0172 * d.x, 1.0);"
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

static int setup_pipeline(void)
{
  int ok = 0;
  unsigned vs = compile_shader(GL_VERTEX_SHADER, vert_src);
  unsigned fs = compile_shader(GL_FRAGMENT_SHADER, frag_src);
  if (!vs || !fs) return -1;
  unsigned prog = glCreateProgram();
  glAttachShader(prog, vs);
  glAttachShader(prog, fs);
  glBindAttribLocation(prog, 0, "p");
  glLinkProgram(prog);
  glGetProgramiv(prog, GL_LINK_STATUS, &ok);
  if (!ok) return -1;
  glUseProgram(prog);
  glUniform1i(glGetUniformLocation(prog, "y"), 0);
  glUniform1i(glGetUniformLocation(prog, "c"), 1);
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
  gl_prog = prog;
  return 1;
}

void gl_view_draw(void)
{
  static const float quad[] = { -1, -1, 1, -1, -1, 1, 1, 1 };
  static const unsigned caps[] = { GL_BLEND, GL_DEPTH_TEST, GL_SCISSOR_TEST, GL_CULL_FACE, GL_STENCIL_TEST };
  int x, y, w, h, fw = 0, fh = 0, fresh = 0;
  const u8 *uv = 0;
  sys_lock_enter(&view_lock);
  x = vx; y = vy; w = vw; h = vh;
  sys_lock_leave(&view_lock);
  if (gl_ready < 0 || w <= 0 || h <= 0 || !carplay_is_showing()) return;
  const u8 *luma = decoder_take_gl(&uv, &fw, &fh, &fresh);
  if (!luma || fw != w || fh != h) return;

  int vp[4], prev_prog, prev_buf, prev_unit, prev_tex0, prev_tex1, prev_attrib, prev_align;
  unsigned char prev_caps[5];
  glGetIntegerv(GL_VIEWPORT, vp);
  glGetIntegerv(GL_CURRENT_PROGRAM, &prev_prog);
  glGetIntegerv(GL_ARRAY_BUFFER_BINDING, &prev_buf);
  glGetIntegerv(GL_ACTIVE_TEXTURE, &prev_unit);
  glGetIntegerv(GL_UNPACK_ALIGNMENT, &prev_align);
  glActiveTexture(GL_TEXTURE0 + 1);
  glGetIntegerv(GL_TEXTURE_BINDING_2D, &prev_tex1);
  glActiveTexture(GL_TEXTURE0);
  glGetIntegerv(GL_TEXTURE_BINDING_2D, &prev_tex0);
  glGetVertexAttribiv(0, GL_VERTEX_ATTRIB_ARRAY_ENABLED, &prev_attrib);
  for (int i = 0; i < 5; i++) {
    prev_caps[i] = glIsEnabled(caps[i]);
    if (prev_caps[i]) glDisable(caps[i]);
  }

  if (!gl_ready) {
    gl_ready = setup_pipeline();
    if (gl_ready < 0) gl_view_state = -1;
  }
  if (gl_ready > 0) {
    glUseProgram(gl_prog);
    glPixelStorei(GL_UNPACK_ALIGNMENT, 4);
    if (fresh) tex_slot ^= 1;
    int s = tex_slot;
    int resized = fw != tex_w[s] || fh != tex_h[s];
    glActiveTexture(GL_TEXTURE0 + 1);
    glBindTexture(GL_TEXTURE_2D, gl_tex[s * 2 + 1]);
    if (resized) glTexImage2D(GL_TEXTURE_2D, 0, GL_LUMINANCE_ALPHA, fw / 2, fh / 2, 0, GL_LUMINANCE_ALPHA, GL_UNSIGNED_BYTE, uv);
    else if (fresh) glTexSubImage2D(GL_TEXTURE_2D, 0, 0, 0, fw / 2, fh / 2, GL_LUMINANCE_ALPHA, GL_UNSIGNED_BYTE, uv);
    glActiveTexture(GL_TEXTURE0);
    glBindTexture(GL_TEXTURE_2D, gl_tex[s * 2]);
    if (resized) glTexImage2D(GL_TEXTURE_2D, 0, GL_LUMINANCE, fw, fh, 0, GL_LUMINANCE, GL_UNSIGNED_BYTE, luma);
    else if (fresh) glTexSubImage2D(GL_TEXTURE_2D, 0, 0, 0, fw, fh, GL_LUMINANCE, GL_UNSIGNED_BYTE, luma);
    if (resized) {
      tex_w[s] = fw;
      tex_h[s] = fh;
    }
    glViewport(x, vp[3] - y - h, w, h);
    glBindBuffer(GL_ARRAY_BUFFER, 0);
    glEnableVertexAttribArray(0);
    glVertexAttribPointer(0, 2, GL_FLOAT, 0, 0, quad);
    glDrawArrays(GL_TRIANGLE_STRIP, 0, 4);
    gl_view_state = 1;
  }

  if (!prev_attrib) glDisableVertexAttribArray(0);
  for (int i = 0; i < 5; i++) {
    if (prev_caps[i]) glEnable(caps[i]);
  }
  glPixelStorei(GL_UNPACK_ALIGNMENT, prev_align);
  glActiveTexture(GL_TEXTURE0 + 1);
  glBindTexture(GL_TEXTURE_2D, (unsigned)prev_tex1);
  glActiveTexture(GL_TEXTURE0);
  glBindTexture(GL_TEXTURE_2D, (unsigned)prev_tex0);
  glActiveTexture((unsigned)prev_unit);
  glBindBuffer(GL_ARRAY_BUFFER, (unsigned)prev_buf);
  glUseProgram((unsigned)prev_prog);
  glViewport(vp[0], vp[1], vp[2], vp[3]);
}
