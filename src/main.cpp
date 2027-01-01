#include "qt.h"
#include "app.h"

void operator delete(void *) noexcept {}
void operator delete(void *, unsigned int) noexcept {}

enum { ARGS_MAX = 16 };

struct ArgList {
  int argc;
  char *argv[ARGS_MAX + 1];
  char buf[1024];
};

static void build_args(ArgList *a, const wchar_t *exe_path)
{
  int out = 0;
  const wchar_t *cmd = ihu_cmdline;
  a->argv[a->argc++] = a->buf;
  for (; *exe_path; exe_path++) a->buf[out++] = *exe_path < 128 ? (char)*exe_path : '?';
  a->buf[out++] = 0;
  while (cmd && *cmd && a->argc < ARGS_MAX && out < 1000) {
    int quoted = 0;
    while (*cmd == L' ' || *cmd == L'\t') cmd++;
    if (!*cmd) break;
    a->argv[a->argc++] = a->buf + out;
    for (; *cmd && out < 1000 && (quoted || (*cmd != L' ' && *cmd != L'\t')); cmd++) {
      if (*cmd == L'"') quoted = !quoted;
      else a->buf[out++] = *cmd < 128 ? (char)*cmd : '?';
    }
    a->buf[out++] = 0;
  }
}

extern "C" int ihu_main(void)
{
  static ArgList args;
  static wchar_t data_dir[300];
  wchar_t app_dir[260], path[320];
  int n = (int)GetModuleFileNameW(0, app_dir, 260);
  if (n <= 0 || n >= 260) return 0;
  build_args(&args, app_dir);
  while (n > 0 && app_dir[n - 1] != L'\\') n--;
  if (!n) return 0;
  app_dir[n] = 0;
  int base_len = n - 1;
  while (base_len > 0 && app_dir[base_len - 1] != L'\\') base_len--;
  if (!base_len) return 0;
  for (int i = 0; i < base_len; i++) g_base_dir[i] = app_dir[i];
  wsprintfW(path, L"%sdata", g_base_dir);
  CreateDirectoryW(path, 0);
  wsprintfW(data_dir, L"%sdata\\", g_base_dir);
  g_data_dir = data_dir;
  sys_init();
  bool by_unit = args.argc > 5 && args.argv[5][0] == '1';

  int path_len = wsprintfW(path, L"%sqml\\main.qml", app_dir);
  carplay_start();
  new (ihu_alloc(1024)) QGuiApplication(args.argc, args.argv, 0x050100);
  static const struct { QByteArrayData data; char chars[6]; } basic = { { -1, 5, 0, sizeof(QByteArrayData) }, "basic" };
  const void *loop = &basic;
  auto put_env = (bool (*)(const char *, const void *))sys_sym(sys_load_dll("Qt5Core.dll"), "?qputenv@@YA_NPBDABVQByteArray@@@Z");
  if (put_env) put_env("QSG_RENDER_LOOP", &loop);
  QQuickView *view = new (ihu_alloc(1024)) QQuickView(0);
  view->setResizeMode(QQuickView::SizeRootObjectToView);
  {
    QSurfaceFormat fmt = view->window()->requestedFormat();
    if (!shell_use_plain_surface()) fmt.setSamples(8);
    view->window()->setFormat(fmt);
    view->window()->resize(768, 1024);
    view->quickWindow()->setColor(QColor(Qt::transparent));
    view->quickWindow()->setClearBeforeRendering(true);
  }

  Shell *shell = shell_create(view, by_unit);
  if (!shell) {
    carplay_shutdown();
    return 0;
  }
  cluster_init();
  view->setSource(QUrl::fromLocalFile(QString::fromWCharArray((const qt_wchar *)path, path_len)));
  if (!shell_attach_qml(shell)) {
    carplay_shutdown();
    cluster_shutdown(GetTickCount());
    return 0;
  }
  menu_init();
  slow_init();
  carplay_enable();
  int failed = QGuiApplication::exec();
  u32 start = GetTickCount();
  view->window()->hide();
  gl_view_shutdown();
  menu_close();
  int cluster_restored = cluster_shutdown(start);
  int carplay_restored = carplay_shutdown();
  if (!failed && cluster_restored && carplay_restored) shell_confirm_start();
  return 0;
}
