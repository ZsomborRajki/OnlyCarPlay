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

static void build_args(ArgList *a)
{
  static wchar_t exe_path[260];
  int n = (int)GetModuleFileNameW(0, exe_path, 260), out = 0;
  const wchar_t *cmd = ihu_cmdline;
  a->argc = 0;
  a->argv[a->argc++] = a->buf;
  for (int i = 0; i < n; i++) a->buf[out++] = exe_path[i] < 128 ? (char)exe_path[i] : '?';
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
  for (int i = a->argc; i <= ARGS_MAX; i++) a->argv[i] = 0;
}

static QString to_qstring(const wchar_t *s)
{
  return QString::fromWCharArray((const qt_wchar *)s, (int)ihu_wcslen(s));
}

extern "C" int ihu_main(void)
{
  static ArgList args;
  static wchar_t data_dir[300];
  wchar_t app_dir[260], path[320];
  int n = (int)GetModuleFileNameW(0, app_dir, 260);
  if (n <= 0 || n >= 260) return 1;
  while (n > 0 && app_dir[n - 1] != L'\\') n--;
  if (!n) return 1;
  app_dir[n] = 0;
  int base_len = n - 1;
  while (base_len > 0 && app_dir[base_len - 1] != L'\\') base_len--;
  if (!base_len) return 1;
  for (int i = 0; i < base_len; i++) g_base_dir[i] = app_dir[i];
  wsprintfW(path, L"%sdata", g_base_dir);
  CreateDirectoryW(path, 0);
  wsprintfW(data_dir, L"%sdata\\", g_base_dir);
  g_data_dir = data_dir;
  sys_init();
  diag_init();
  build_args(&args);

  wsprintfW(path, L"%sqml\\main.qml", app_dir);
  diag_checkpoint(DIAG_DISCOVERY);
  carplay_start();
  diag_checkpoint(DIAG_QT);
  new (ihu_alloc(1024)) QGuiApplication(args.argc, args.argv, 0x050100);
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

  diag_checkpoint(DIAG_SHELL);
  Shell *shell = shell_create(view);
  if (!shell) {
    carplay_shutdown();
    return 1;
  }
  diag_checkpoint(DIAG_CLUSTER);
  cluster_init();
  diag_checkpoint(DIAG_QML);
  view->setSource(QUrl::fromLocalFile(to_qstring(path)));
  if (!shell_attach_qml(shell)) {
    carplay_shutdown();
    cluster_shutdown(GetTickCount());
    return 1;
  }
  diag_checkpoint(DIAG_WORKER);
  carplay_enable();
  diag_checkpoint(DIAG_EVENT_LOOP);
  int rc = QGuiApplication::exec();
#if IPLAYVIEW_DIAG
  diag_handoff(DIAG_LOOP_EXIT, carplay_requested(), carplay_busy, rc);
#endif
  diag_checkpoint(DIAG_SHUTDOWN);
  u32 start = GetTickCount();
  view->window()->hide();
  gl_view_shutdown();
  int cluster_restored = cluster_shutdown(start);
  int carplay_restored = carplay_shutdown();
  diag_flush();
  if (!rc && (!cluster_restored || !carplay_restored)) rc = 1;
  diag_checkpoint(DIAG_EXIT);
  return rc;
}
