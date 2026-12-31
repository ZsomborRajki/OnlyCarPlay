#include "qt.h"
#include "app.h"

static_assert(sizeof(QByteArrayData) == 16, "");

static const struct {
  QByteArrayData data[13];
  char chars[107];
} shell_strings = {
  {
    { -1, 5, 0, 13 * 16 - 0 * 16 + 0 },
    { -1, 6, 0, 13 * 16 - 1 * 16 + 6 },
    { -1, 0, 0, 13 * 16 - 2 * 16 + 13 },
    { -1, 5, 0, 13 * 16 - 3 * 16 + 14 },
    { -1, 9, 0, 13 * 16 - 4 * 16 + 20 },
    { -1, 6, 0, 13 * 16 - 5 * 16 + 30 },
    { -1, 9, 0, 13 * 16 - 6 * 16 + 37 },
    { -1, 6, 0, 13 * 16 - 7 * 16 + 47 },
    { -1, 10, 0, 13 * 16 - 8 * 16 + 54 },
    { -1, 7, 0, 13 * 16 - 9 * 16 + 65 },
    { -1, 13, 0, 13 * 16 - 10 * 16 + 73 },
    { -1, 12, 0, 13 * 16 - 11 * 16 + 87 },
    { -1, 6, 0, 13 * 16 - 12 * 16 + 100 },
  },
  "Shell\0onWill\0\0onDid\0onSwapped\0onFull\0onCommand\0onDraw\0frameReady\0onFrame\0onInvalidated\0onSwapSignal\0onSync"
};

static const unsigned shell_meta_data[] = {
  7, 0, 0, 0, 11, 14, 0, 0, 0, 0, 0, 0, 0, 1,
  8, 0, 69, 2, 0x06,
  1, 0, 70, 2, 0x0a,
  3, 0, 71, 2, 0x0a,
  4, 0, 72, 2, 0x0a,
  5, 0, 73, 2, 0x0a,
  6, 0, 74, 2, 0x0a,
  7, 0, 75, 2, 0x0a,
  9, 0, 76, 2, 0x0a,
  10, 0, 77, 2, 0x0a,
  11, 0, 78, 2, 0x0a,
  12, 0, 79, 2, 0x0a,
  43, 43, 43, 43, 43, 43, 43, 43, 43, 43, 43,
  0
};

static void shell_metacall(QObject *o, QMetaObject::Call c, int id, void **a);
static QMetaObject shell_meta = { { 0, &shell_strings, shell_meta_data, shell_metacall, 0, 0 } };

typedef void (*register_app_fn)(void *, void *, void *, void *, int, unsigned, unsigned, unsigned, int);
static register_app_fn register_app_desc;
static wchar_t tile_icon_path[320];

static void construct_qstring(void *dst, const wchar_t *s)
{
  new (dst) QString(QString::fromWCharArray((const qt_wchar *)s, (int)ihu_wcslen(s)));
}

static void publish_tile_desc(QIVIBuiltInSystemUI *ui, bool collapsed)
{
  void *text[3];
  if (!register_app_desc) return;
  construct_qstring(&text[0], collapsed ? L"" APP_NAME : L"");
  construct_qstring(&text[1], L"");
  construct_qstring(&text[2], collapsed ? tile_icon_path : L"");
  register_app_desc(ui, &text[0], &text[1], &text[2], 0, 0, 0, 0, 0);
}

static char read_mark(const wchar_t *path)
{
  DWORD n = 0;
  char *text = (char *)ihu_read_file(path, &n);
  char mark = n && *text > '0' ? *text : '0';
  ihu_free(text);
  return mark;
}

enum { PLAIN_FAILS = '2', PLAIN_WORKS };
static wchar_t plain_marker[300];
static char plain_state;

bool shell_use_plain_surface(void)
{
  wsprintfW(plain_marker, L"%ssurface", g_data_dir);
  plain_state = read_mark(plain_marker);
  return plain_state != PLAIN_FAILS;
}

static void note_plain(char state)
{
  if (plain_state < PLAIN_FAILS) sys_write_file(plain_marker, &state, 1);
}

enum { BAD_STARTS = '3' };
static wchar_t start_marker[300];
static char bad_starts = '0';
static u32 start_marked_at;

void shell_confirm_start(void)
{
  if (start_marked_at) {
    DeleteFileW(start_marker);
    bad_starts = '0';
  }
  start_marked_at = 0;
}

static bool count_start(void)
{
  bad_starts++;
  return sys_write_file(start_marker, &bad_starts, 1);
}

static volatile int reopen_refused;

static DWORD reopen_app(void *)
{
  static u32 ids[2][2];
  HANDLE strings = sys_load_dll("NStandardLib.dll");
  void (*text)(void *, const wchar_t *) = (void (*)(void *, const wchar_t *))sys_sym(strings, "??0NString@@QAA@PB_W@Z");
  int (*close)(void *) = (int (*)(void *))sys_ipi("?RequestDeactivateQtApplication@IPI_QtArbiter@@SA?AW4IPI_RESULT@@VNString@@@Z");
  int (*open)(void *, int) = (int (*)(void *, int))sys_ipi("?RequestActivateQtApplication@IPI_QtArbiter@@SA?AW4IPI_RESULT@@VNString@@H@Z");
  if (text && close && open) {
    text(ids[0], L"" APP_ID);
    text(ids[1], L"" APP_ID);
    if (!close(ids[0]) && !open(ids[1], 0)) return 0;
  }
  reopen_refused = 1;
  return 0;
}

class Shell : public QObject {
public:
  QQuickView *const view;

  Shell(QQuickView *v, QIVIBuiltInSystemUI *ui, bool from_unit, bool quiet)
    : QObject(0), view(v), sysui(ui), watch_timer(0), watch_ticks(0), beat_timer(0),
      idle_beats(0), slow_beat(false),
      changing(false), window_visible(false), loaded(false), awaiting_frame(false),
      wish(!quiet), by_unit(from_unit), unattended(!quiet && (from_unit || bad_starts > '0')), bar_ready_at(GetTickCount() + BAR_START_MS),
      tile_generation(0), synced_generation(0), swapped_generation(0),
      render_pending(false), render_beats(0),
      frames(0), blank_ticks(0), described(0), beats(0), seen_frames(0), shown_key(0),
      frame_pending(0), covered(0), asks(0), page_asks(0), asked_at(0), tile_ready_at(0),
      fault_at(0), reopened_at(0), last()
  {
    for (int i = 0; i < P_COUNT; i++) cached[i] = 0x7FFFFFFF;
  }

  const QMetaObject *metaObject() const override { return &shell_meta; }

  int qt_metacall(QMetaObject::Call c, int id, void **a) override
  {
    id = QObject::qt_metacall(c, id, a);
    if (id < 0) return id;
    if (c == QMetaObject::InvokeMetaMethod) {
      if (id < 11) shell_metacall(this, c, id, a);
      id -= 11;
    }
    return id;
  }

  enum PropId {
    P_SAFE_X, P_SAFE_Y, P_SAFE_W, P_SAFE_H, P_FREE_Y, P_LAYOUT,
    P_CAR, P_SIZE, P_REQUESTED, P_STOPPING, P_COVERED, P_LIVE, P_PIC_H,
    P_LAUNCHING, P_RECONNECTING, P_FAULT,
    P_COUNT
  };

  QObject *root() { return reinterpret_cast<QObject *>(view->rootObject()); }

  void setProp(PropId id, const char *name, int val)
  {
    if (cached[id] == val) return;
    QObject *r = root();
    if (!r) return;
    cached[id] = val;
    r->setProperty(name, QVariant(val));
  }

  void onWill()
  {
    changing = true;
    carplay_set_layout_pending(covered, changing);
    described = 0;
    armWatch();
    sysui->reportWillSetWidgetStateCompleted(QIVIBuiltInSystemUI::PausingResultNoCapture);
  }

  void onDid()
  {
    changing = false;
    syncLayout(true);
    carplay_set_layout_pending(covered, changing);
    if (last.layoutState != 7 && window_visible && !carplay_busy) {
      if (!awaiting_frame) {
        blank_ticks = 0;
        awaiting_frame = true;
      }
      view->quickWindow()->update();
    }
    sysui->reportDidSetWidgetStateCompleted(QIVIBuiltInSystemUI::DrawingResultFirstDrawCompleted);
    if (last.layoutState == 7) syncWindow();
    if (last.layoutState == 3) resetTileSettle();
    armWatch();
    follow();
  }

  void onSync()
  {
    synced_generation = __atomic_load_n(&tile_generation, __ATOMIC_ACQUIRE);
  }

  void onDraw()
  {
    __atomic_store_n(&render_pending, 0, __ATOMIC_RELEASE);
    gl_view_draw();
  }

  void onFrame()
  {
    __atomic_store_n(&frame_pending, 0, __ATOMIC_SEQ_CST);
    if (gl_view_needs_release() && window_visible) {
      view->quickWindow()->update();
      return;
    }
    if (shown_key && window_visible && carplay_is_showing() && seen_frames != decoder_frames &&
        !__atomic_load_n(&render_pending, __ATOMIC_ACQUIRE)) {
      seen_frames = decoder_frames;
      render_beats = 0;
      __atomic_store_n(&render_pending, 1, __ATOMIC_RELEASE);
      view->quickWindow()->update();
    }
  }

  void notifyFrame()
  {
    if (__atomic_load_n(&render_pending, __ATOMIC_ACQUIRE) && !gl_view_needs_release()) return;
    if (!__atomic_exchange_n(&frame_pending, 1, __ATOMIC_SEQ_CST)) QMetaObject::activate(this, &shell_meta, 0, 0);
  }

  void onSwapSignal()
  {
    __atomic_store_n(&swapped_generation, synced_generation, __ATOMIC_RELEASE);
  }

  void onSwapped()
  {
    gl_view_poll_direct();
    awaiting_frame = false;
    if (!frames++) note_plain(PLAIN_WORKS);
  }

  void onFull()
  {
    if (!sysui || changing || carplay_busy) return;
    syncLayout();
    if (changing || carplay_busy) return;
    if (last.layoutState != 3 || !window_visible || carplay_link <= 0 || carplay_stopping()) return;
    wish = true;
    asks = 0;
    ask();
  }

  void onCommand(void **a)
  {
    if (!a || !a[1] || !a[2]) return;
    int what = *(int *)a[1], val = *(int *)a[2];
    if (what == 2 && !val) {
      wish = false;
      carplay_set_wanted(CARPLAY_STOP);
      setProp(P_REQUESTED, "requested", carplay_requested());
      return;
    }
    if (changing || carplay_link <= 0 || !fullView()) return;
    if (what == 2 && val == 1) {
      wish = true;
      requestPlayback(CARPLAY_TAPPED);
    } else if (what == 3 && (val == 1 || val >= 65536) && carplay_is_showing()) {
      touch_on_press((u32)val);
    }
  }

  void begin()
  {
    loaded = true;
    startBeat(false);
    syncLayout();
    armWatch();
    follow();
  }

protected:
  void timerEvent(QTimerEvent *e) override
  {
    if (e->timerId() == beat_timer) {
      onBeat();
      return;
    }
    syncLayout();
    follow();
    if (window_visible && !changing && !carplay_busy && awaiting_frame && blank_ticks < 24 && ++blank_ticks % 8 == 0) {
      view->window()->hide();
      view->window()->show();
      view->window()->requestActivate();
    }
    if (--watch_ticks <= 0 && watch_timer) {
      killTimer(watch_timer);
      watch_timer = 0;
    }
  }

private:
  enum {
    TILE_READY_MS = 350,
    TILE_FALLBACK_MS = 700,
    ASK_AGAIN_MS = 1000,
    ASK_LONGER = 6,
    QUICK_ASKS = 3,
    BAR_START_MS = 3000,
    BAR_READY_MS = 500,
    START_WELL_MS = 120000,
    FAULT_MS = 3000,
    REOPEN_MS = 15000,
    IDLE_BEATS = 10
  };
  bool fullView() const
  {
    return sysui && last.layoutState == 4 &&
           last.x == FULL_X && last.y == FULL_Y &&
           last.width == FULL_W && last.height == FULL_H;
  }

  int pictureKey() const
  {
    return fullView() && carplay_is_showing() ? carplay_w * 4096 + carplay_h : 0;
  }

  void syncPicture()
  {
    __atomic_store_n(&render_pending, 0, __ATOMIC_RELEASE);
    setProp(P_RECONNECTING, "reconnecting", carplay_usb_reconnecting());
    shown_key = pictureKey();
    if (shown_key) {
      page_asks = 0;
      gl_view_place(carplay_x, carplay_y, carplay_w, carplay_h);
    } else {
      gl_view_place(0, 0, 0, 0);
    }
    setProp(P_LIVE, "live", carplay_live);
    setProp(P_PIC_H, "pictureHeight", shown_key ? carplay_h : 0);
    view->quickWindow()->update();
  }

  void resetTileSettle()
  {
    __atomic_add_fetch(&tile_generation, 1u, __ATOMIC_RELEASE);
    tile_ready_at = GetTickCount();
  }

  bool tileReady() const
  {
    u32 elapsed = GetTickCount() - tile_ready_at;
    return elapsed >= TILE_FALLBACK_MS ||
           (elapsed >= TILE_READY_MS && __atomic_load_n(&swapped_generation, __ATOMIC_ACQUIRE) ==
            __atomic_load_n(&tile_generation, __ATOMIC_RELAXED) && gl_view_context_ready());
  }

  void syncLaunching()
  {
    setProp(P_LAUNCHING, "launching", wish && asks <= QUICK_ASKS && last.layoutState == 3 && !covered && !carplay_busy &&
                                      carplay_link > 0 && !carplay_stopping());
  }

  bool askDue() const
  {
    return !asks || GetTickCount() - asked_at >= (u32)ASK_AGAIN_MS << (asks > ASK_LONGER ? ASK_LONGER : asks - 1);
  }

  void ask()
  {
    asks++;
    asked_at = GetTickCount();
    syncLaunching();
    armWatch();
    sysui->requestFullScreenView();
  }

  void requestPlayback(int how)
  {
    if (carplay_requested()) return;
    carplay_set_wanted(how);
    if (carplay_requested()) view->quickWindow()->update();
  }

  bool markStart()
  {
    if (!unattended) return true;
    unattended = false;
    start_marked_at = GetTickCount() | 1u;
    return !by_unit || count_start();
  }

  void watchFault()
  {
    int fault = carplay_fault();
    if (!fault) fault_at = 0;
    else if (!fault_at) fault_at = GetTickCount() | 1u;
    else if (!reopened_at && GetTickCount() - fault_at >= FAULT_MS && wish && window_visible && !changing && !carplay_covered()) {
      reopened_at = GetTickCount() | 1u;
      start_marked_at = 0;
      reopen_refused = 1;
      if (bad_starts >= BAD_STARTS) DeleteFileW(start_marker);
      else if (count_start() && sys_spawn_thread(reopen_app, 0, 251)) reopen_refused = 0;
    }
    bool opening = fault && reopened_at && !reopen_refused && (int)(GetTickCount() - reopened_at) < REOPEN_MS;
    if (fault && reopened_at && !opening) carplay_set_wanted(CARPLAY_STOP);
    setProp(P_FAULT, "fault", opening ? -1 : fault);
  }

  void openFromBar()
  {
    u32 now = GetTickCount();
    if (changing || carplay_busy || last.layoutState != 2 || carplay_link != CARPLAY_LINK_PHONE || carplay_live < 0) {
      if ((int)(now + BAR_READY_MS - bar_ready_at) > 0) bar_ready_at = now + BAR_READY_MS;
      return;
    }
    if ((int)(now - bar_ready_at) < 0) return;
    if (carplay_covered()) {
      bar_ready_at = now + BAR_READY_MS;
      return;
    }
    syncLayout();
    if (unattended && markStart()) ask();
  }

  void follow()
  {
    if (carplay_requested()) return;
    syncLaunching();
    if (changing || covered || carplay_busy || carplay_link <= 0) return;
    if (last.layoutState == 7 && page_asks < QUICK_ASKS && askDue() && carplay_page_black()) {
      page_asks++;
      ask();
    }
    if (!wish || carplay_stopping()) return;
    if (last.layoutState == 3 && window_visible && tileReady() && askDue()) {
      syncLayout();
      if (last.layoutState == 3 && wish && window_visible && tileReady()) {
        if (markStart()) ask();
        else wish = false;
        return;
      }
    }
    if (fullView()) {
      if (markStart()) requestPlayback(CARPLAY_AGAIN);
      else wish = false;
    }
  }

  void applyGeometry(const SystemUI_LayoutInfo &l)
  {
    unsigned prev = last.layoutState;
    last = l;
    carplay_set_layout(fullView(), l.layoutState);
    if (l.layoutState != prev) {
      asks = 0;
      if (l.layoutState < 4) page_asks = 0;
      if (l.layoutState == 3) resetTileSettle();
      if (prev) wish = l.layoutState == 4 || (l.layoutState == 3 && prev == 2);
      if (prev >= 2 && prev <= 4 && !carplay_busy) unattended = false;
    }
    int free_y = (l.layoutState == 3 && l.secondaryY > l.y && l.secondaryY < l.y + l.height - 100) ? l.secondaryY : l.y;
    setProp(P_SAFE_X, "safeX", l.x);
    setProp(P_SAFE_Y, "safeY", l.y);
    setProp(P_SAFE_W, "safeWidth", l.width);
    setProp(P_SAFE_H, "safeHeight", l.height);
    setProp(P_FREE_Y, "freeY", free_y);
    setProp(P_LAYOUT, "layoutState", (int)l.layoutState);
    setProp(P_REQUESTED, "requested", carplay_requested());
    setProp(P_STOPPING, "stopping", carplay_stopping() && !carplay_usb_reconnecting());
    syncLaunching();
    syncPicture();
  }

  void syncLayout(bool did = false)
  {
    if (!sysui || changing) return;
    SystemUI_LayoutInfo l = sysui->getWidgetAttribute();
    int desc = l.layoutState == 2 ? 1 : 2;
    if (described != desc) {
      described = desc;
      publish_tile_desc(sysui, desc == 1);
    }
    if (l.x != last.x || l.y != last.y || l.width != last.width || l.height != last.height ||
        l.secondaryX != last.secondaryX || l.secondaryY != last.secondaryY || l.layoutState != last.layoutState) {
      applyGeometry(l);
    }
    if (!did || last.layoutState != 7) syncWindow();
  }

  void syncWindow()
  {
    bool show = last.layoutState == 3 || last.layoutState == 4;
    if (show == window_visible || (show && (!loaded || carplay_busy))) return;
    window_visible = show;
    gl_view_set_visible(show ? 1 : 0);
    if (slow_beat) startBeat(false);
    if (!show) {
      view->window()->hide();
      return;
    }
    if (last.layoutState == 3) resetTileSettle();
    blank_ticks = 0;
    awaiting_frame = true;
    armWatch();
    if (!frames) note_plain(plain_state + 1);
    view->window()->show();
    view->window()->requestActivate();
  }

  void onBeat()
  {
    if (__atomic_load_n(&render_pending, __ATOMIC_ACQUIRE) &&
        ++render_beats >= 12 &&
        __atomic_exchange_n(&render_pending, 0, __ATOMIC_ACQ_REL) &&
        shown_key && window_visible && !changing && carplay_is_showing()) {
      seen_frames = decoder_frames;
      view->quickWindow()->update();
    }
    if (covered != carplay_busy) {
      covered = carplay_busy;
      if (covered) carplay_set_layout_pending(covered, changing);
      setProp(P_COVERED, "covered", covered);
      if (!covered && !changing) {
        syncLayout();
        carplay_set_layout_pending(covered, changing);
        if (carplay_requested() || (window_visible && awaiting_frame && blank_ticks < 24 && !watch_timer)) armWatch();
      }
    }
    if (!changing && !covered && carplay_camera_over()) {
      syncLayout();
      if (carplay_take_camera_return()) {
        wish = true;
        if (last.layoutState == 2) ask();
      }
    }
    if (unattended) openFromBar();
    follow();
    if (shown_key != pictureKey()) syncPicture();
    if (!slow_beat && beats++ % 8u) return;
    paceBeat();
    carplay_enable();
    watchFault();
    if (start_marked_at && !fault_at && (int)(GetTickCount() - start_marked_at) >= START_WELL_MS) shell_confirm_start();
    if (!watch_timer && carplay_usb_preventing()) syncLayout();
    if (cached[P_CAR] == CARPLAY_LINK_READY && carplay_link == CARPLAY_LINK_PHONE && carplay_requested()) {
      armWatch();
      syncLayout();
    }
    setProp(P_RECONNECTING, "reconnecting", carplay_usb_reconnecting());
    setProp(P_STOPPING, "stopping", carplay_stopping() && !carplay_usb_reconnecting());
    setProp(P_REQUESTED, "requested", carplay_requested());
    setProp(P_CAR, "car", carplay_link);
    setProp(P_SIZE, "size", carplay_size);
    setProp(P_LIVE, "live", carplay_live);
  }

  void startBeat(bool slow)
  {
    if (beat_timer) killTimer(beat_timer);
    idle_beats = 0;
    slow_beat = slow;
    beat_timer = startTimer(slow ? 200 : 25, Qt::CoarseTimer);
  }

  void paceBeat()
  {
    bool idle = !window_visible && !changing && !carplay_busy &&
                !carplay_requested() && !carplay_stopping();
    if (!idle) {
      if (slow_beat) startBeat(false);
      idle_beats = 0;
    } else if (!slow_beat && ++idle_beats >= IDLE_BEATS) startBeat(true);
  }

  void armWatch()
  {
    watch_ticks = 24;
    if (!watch_timer) watch_timer = startTimer(250, Qt::CoarseTimer);
  }

  QIVIBuiltInSystemUI *sysui;
  int watch_timer, watch_ticks, beat_timer, idle_beats;
  bool slow_beat;
  bool changing, window_visible, loaded, awaiting_frame;
  bool wish, by_unit, unattended;
  u32 bar_ready_at;
  unsigned tile_generation, synced_generation, swapped_generation;
  int render_pending;
  u8 render_beats;
  unsigned frames, blank_ticks;
  int described;
  unsigned beats, seen_frames;
  int shown_key, frame_pending;
  int covered;
  int asks, page_asks;
  u32 asked_at, tile_ready_at, fault_at, reopened_at;
  SystemUI_LayoutInfo last;
  int cached[P_COUNT];
};

static void shell_metacall(QObject *o, QMetaObject::Call c, int id, void **a)
{
  Shell *s = static_cast<Shell *>(o);
  if (c != QMetaObject::InvokeMetaMethod) return;
  if (id == 0) QMetaObject::activate(o, &shell_meta, 0, 0);
  else if (id == 1) s->onWill();
  else if (id == 2) s->onDid();
  else if (id == 3) s->onSwapped();
  else if (id == 4) s->onFull();
  else if (id == 5) s->onCommand(a);
  else if (id == 6) s->onDraw();
  else if (id == 7) s->onFrame();
  else if (id == 8) gl_view_invalidate();
  else if (id == 9) s->onSwapSignal();
  else if (id == 10) s->onSync();
}

static Shell *active_shell;
void shell_on_frame(void) { active_shell->notifyFrame(); }

static bool connect_sig(QObject *src, const char *sig, QObject *dst, const char *slot,
                        Qt::ConnectionType type = Qt::AutoConnection)
{
  QMetaObject::Connection c = QObject::connect(src, sig, dst, slot, type);
  return c.d_ptr != 0;
}

struct LateImport {
  void **slot;
  const char *name;
};

extern "C" LateImport late_IVIExtension[];

static bool load_ivi(void)
{
  HANDLE m = LoadLibraryW(L"IVIExtension.dll");
  if (!m) return false;
  for (LateImport *f = late_IVIExtension; f->slot; f++) {
    *f->slot = sys_sym(m, f->name);
    if (!*f->slot) return false;
  }
  register_app_desc = (register_app_fn)GetProcAddressW(m, L"?registerAppDescriptions@QIVIBuiltInSystemUI@@QAAXVQString@@00W4SliderType@1@III_N@Z");
  wsprintfW(tile_icon_path, L"%sapp\\tile_icon.png", g_base_dir);
  return true;
}

Shell *shell_create(QQuickView *view, bool by_unit)
{
  QIVIBuiltInSystemUI *sysui = load_ivi() ? new (ihu_alloc(1024)) QIVIBuiltInSystemUI() : 0;
  shell_meta.d.superdata = qobject_meta_import;
  wsprintfW(start_marker, L"%sstart-try", g_data_dir);
  bad_starts = read_mark(start_marker);
  bool quiet = by_unit && bad_starts >= BAD_STARTS;
  if (quiet) DeleteFileW(start_marker);
  Shell *s = new (ihu_alloc(sizeof(Shell) + 64)) Shell(view, sysui, by_unit, quiet);
  active_shell = s;
  if (connect_sig(view->object(), "2beforeSynchronizing()", s, "1onSync()", Qt::DirectConnection))
    connect_sig(view->object(), "2frameSwapped()", s, "1onSwapSignal()", Qt::DirectConnection);
  bool ok = connect_sig(s, "2frameReady()", s, "1onFrame()", Qt::QueuedConnection);
  ok &= connect_sig(view->object(), "2frameSwapped()", s, "1onSwapped()");
  ok &= gl_view_init() &&
        connect_sig(view->object(), "2sceneGraphInvalidated()", s, "1onInvalidated()", Qt::DirectConnection) &&
        connect_sig(view->object(), "2afterRendering()", s, "1onDraw()", Qt::DirectConnection);
  if (sysui) {
    ok &= connect_sig(sysui->object(), "2notifyWillSetWidgetState()", s, "1onWill()");
    ok &= connect_sig(sysui->object(), "2notifyDidSetWidgetState()", s, "1onDid()");
    sysui->requestGetStartUpInformation();
    sysui->requestSwitchImageOperationOnTile(true);
  }
  return (sysui && ok) ? s : 0;
}

bool shell_attach_qml(Shell *shell)
{
  QObject *root = reinterpret_cast<QObject *>(shell->view->rootObject());
  if (!root) return false;
  bool ok = connect_sig(root, "2fullScreenAsked()", shell, "1onFull()");
  ok &= connect_sig(root, "2command(int,int)", shell, "1onCommand()");
  if (!ok) return false;
  shell->begin();
  return true;
}
