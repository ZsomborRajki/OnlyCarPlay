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

static bool str_eq(const char *a, const char *b)
{
  while (*a && *a == *b) {
    a++;
    b++;
  }
  return *a == *b;
}

static bool plain_surface;
static wchar_t plain_marker[300];

bool shell_use_plain_surface(void)
{
  wsprintfW(plain_marker, L"%splain-try", g_data_dir);
  plain_surface = GetFileAttributesW(plain_marker) == INVALID_FILE_ATTRIBUTES;
  return plain_surface;
}

class Shell : public QObject {
public:
  QQuickView *const view;

  Shell(QQuickView *v, QIVIBuiltInSystemUI *ui)
    : QObject(0), view(v), sysui(ui), watch_timer(0), watch_ticks(0), beat_timer(0),
      changing(false), window_visible(false), loaded(false), awaiting_frame(false),
      asked_back(false), auto_launch(true), manual_full(false), auto_full_expired(false),
      rearm_on_open(false), tile_generation(0), synced_generation(0), swapped_generation(0),
      render_pending(false), render_beats(0),
      frames(0), blank_ticks(0), described(0), beats(0), seen_frames(0), shown_key(0),
      frame_pending(0), covered(0), auto_full_tries(0),
      auto_full_at(0), auto_full_last_at(0), tile_ready_at(0),
      usb_return(USB_RETURN_NONE), usb_native_page(0), usb_stream_required(false), usb_layout7_request(false),
      usb_left_at(0), usb_native_at(0), usb_sent_at(0), last()
  {
    for (int i = 0; i < P_COUNT; i++) cached[i] = 0x7FFFFFFF;
  }

  const QMetaObject *metaObject() const override { return &shell_meta; }

  void *qt_metacast(const char *name) override
  {
    return name && str_eq(name, "Shell") ? this : QObject::qt_metacast(name);
  }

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
    P_LAUNCHING, P_CAN_RESTART, P_RECONNECTING,
#if IPLAYVIEW_DIAG || IPLAYVIEW_GRAPHICS_DIAG
    P_REPORT_STATUS,
#endif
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
    if (last.layoutState == 4 || last.layoutState == 7)
      diag_handoff(DIAG_LAYOUT_WILL, last.layoutState, window_visible, usb_return);
    if (!changing && usb_return == USB_RETURN_SENT) validateUsbRequest();
    changing = true;
    carplay_set_layout_pending(1);
    described = 0;
    armWatch();
    sysui->reportWillSetWidgetStateCompleted(QIVIBuiltInSystemUI::PausingResultNoCapture);
  }

  void onDid()
  {
#if IPLAYVIEW_DIAG
    unsigned previous_layout = last.layoutState;
#endif
    bool had_will = changing;
    changing = false;
    syncLayout(had_will, true);
    carplay_set_layout_pending(covered);
    if (last.layoutState != 7 && window_visible && !carplay_busy) {
      if (!awaiting_frame) {
        blank_ticks = 0;
        awaiting_frame = true;
      }
      view->quickWindow()->update();
    }
    sysui->reportDidSetWidgetStateCompleted(QIVIBuiltInSystemUI::DrawingResultFirstDrawCompleted);
    if (last.layoutState == 7) {
      if (!changing && usb_return && !usbRequestSent()) tryUsbReturn();
      syncWindow();
    }
#if IPLAYVIEW_DIAG
    if (previous_layout == 4 || previous_layout == 7 || last.layoutState == 7)
      diag_handoff(DIAG_LAYOUT_DID, previous_layout, last.layoutState, window_visible);
#endif
    if (last.layoutState == 3) resetTileSettle();
    armWatch();
    tryAutoLaunch();
  }

  void onSync()
  {
    synced_generation = __atomic_load_n(&tile_generation, __ATOMIC_ACQUIRE);
  }

  void onDraw()
  {
    finish_render_wait(&render_pending, 1);
    gl_view_draw();
  }

  void onFrame()
  {
    diag_gl_callback();
    __atomic_store_n(&frame_pending, 0, __ATOMIC_SEQ_CST);
    if (gl_view_needs_release() && window_visible) {
      view->quickWindow()->update();
      return;
    }
    if (shown_key && window_visible && carplay_is_showing() && seen_frames != decoder_frames &&
        !__atomic_load_n(&render_pending, __ATOMIC_ACQUIRE)) {
      seen_frames = decoder_frames;
      render_beats = 0;
      begin_render_wait(&render_pending);
      view->quickWindow()->update();
    }
  }

  void notifyFrame()
  {
    if (__atomic_load_n(&render_pending, __ATOMIC_ACQUIRE) && !gl_view_needs_release()) return;
    if (!__atomic_exchange_n(&frame_pending, 1, __ATOMIC_SEQ_CST)) {
      diag_gl_post();
      QMetaObject::activate(this, &shell_meta, 0, 0);
    }
  }

  void onSwapSignal()
  {
    __atomic_store_n(&swapped_generation, synced_generation, __ATOMIC_RELEASE);
  }

  void onSwapped()
  {
    gl_view_poll_direct();
    awaiting_frame = false;
    if (!frames++) {
      diag_checkpoint(DIAG_FIRST_SWAP);
      if (plain_surface) DeleteFileW(plain_marker);
    }
  }

  void onFull()
  {
    if (!sysui || changing || carplay_busy) return;
    syncLayout();
    if (changing || carplay_busy) return;
    if (fullView()) {
      tryAutoLaunch();
      return;
    }
    if (last.layoutState != 3 || !window_visible) return;
    if (carplay_link <= 0 || carplay_stopping() || carplay_live == CARPLAY_LIVE_RESTORE_FAILED) return;
    usb_return = USB_RETURN_NONE;
    auto_launch = carplay_live >= 0;
    manual_full = true;
    auto_full_tries = 0;
    sendFullScreenRequest(GetTickCount());
  }

  void onCommand(void **a)
  {
    if (!a || !a[1] || !a[2]) return;
    int what = *(int *)a[1], val = *(int *)a[2];
#if IPLAYVIEW_DIAG || IPLAYVIEW_GRAPHICS_DIAG
    if (what == 9 && val == 1) {
      bool blocked_tile = last.layoutState == 3 && window_visible && carplay_link < 0 && !carplay_can_reset();
      if (changing || covered || carplay_busy || (!fullView() && !blocked_tile) || carplay_stopping() ||
          carplay_usb_reconnecting() || carplay_live > 0) return;
      setProp(P_REPORT_STATUS, "reportStatus", REPORT_BUSY);
      report_export();
      return;
    }
#endif
    if (what == 2 && !val) {
      cancelUsbReturn(USB_CANCELLED);
      clearAutoFull(false);
      carplay_set_wanted(0, USB_RETURN_NONE);
      setProp(P_REQUESTED, "requested", carplay_requested());
      return;
    }
    if (what == 6 && val == 1) {
      if (changing || !carplay_can_reset()) return;
      carplay_reset();
      auto_launch = true;
      manual_full = false;
      auto_full_tries = 0;
      setProp(P_CAN_RESTART, "canRestart", 0);
      syncLayout();
      if (last.layoutState == 3 && !carplay_busy && window_visible && !changing) {
        sendFullScreenRequest(GetTickCount());
      }
      return;
    }
    if (changing || carplay_link <= 0 || !fullView()) return;
    if (what == 2 && val == 1) {
      auto_launch = false;
      manual_full = false;
      auto_full_tries = 0;
      requestPlayback();
    } else if (what == 3 && (val == 1 || val >= 65536) && carplay_is_showing()) {
      carplay_touch_press((u32)val);
    }
  }

  void begin()
  {
    loaded = true;
    beat_timer = startTimer(decoder_on_frame ? 25 : 10, Qt::CoarseTimer);
    syncLayout();
    armWatch();
    tryAutoLaunch();
  }

protected:
  void timerEvent(QTimerEvent *e) override
  {
    if (e->timerId() == beat_timer) {
      onBeat();
      return;
    }
    syncLayout();
    tryAutoLaunch();
    if (usb_return && !changing && (last.layoutState != 7 || usbRequestSent())) tryUsbReturn();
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
    USB_RETURN_SETTLE_MS = 700,
    USB_PAGE_SETTLE_MS = 3000,
    USB_DISCOVERY_MS = 1000,
    USB_LAYOUT7_MS = 400,
    USB_RETURN_TIMEOUT_MS = 12000,
    AUTO_FULL_RETRY_MS = 1000,
    AUTO_FULL_TIMEOUT_MS = 5000,
    AUTO_FULL_MAX_TRIES = 4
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
    finish_render_wait(&render_pending, 0);
    setProp(P_RECONNECTING, "reconnecting", carplay_usb_reconnecting());
    shown_key = pictureKey();
    if (shown_key) {
      asked_back = false;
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

  bool isLaunching() const
  {
    if (last.layoutState != 3 || covered || carplay_busy) return false;
    if (auto_full_tries > 0) return true;
    return auto_launch && !carplay_resetting() && !carplay_stopping() &&
           carplay_link > 0 && carplay_live >= 0;
  }

  void syncLaunching()
  {
    setProp(P_LAUNCHING, "launching", isLaunching() ? 1 : 0);
  }

  void clearAutoFull(bool expired)
  {
    auto_launch = false;
    manual_full = false;
    auto_full_tries = 0;
    if (expired) auto_full_expired = true;
    syncLaunching();
  }

  void sendFullScreenRequest(u32 now)
  {
    if (!auto_full_tries) {
      auto_full_at = now;
      auto_full_expired = false;
    }
    auto_full_tries++;
    auto_full_last_at = now;
    syncLaunching();
    armWatch();
    diag_checkpoint(DIAG_FULL_REQUEST);
    sysui->requestFullScreenView();
  }

  void expireFullScreenRequest()
  {
    if (!auto_full_tries || GetTickCount() - auto_full_at < AUTO_FULL_TIMEOUT_MS) return;
    clearAutoFull(true);
  }

  void requestPlayback(int grant = USB_RETURN_NONE)
  {
    if (carplay_requested()) return;
    carplay_set_wanted(1, grant);
    if (carplay_requested()) view->quickWindow()->update();
  }

  void tryAutoLaunch()
  {
    if (covered || carplay_busy) {
      if (auto_launch || manual_full || auto_full_tries) clearAutoFull(false);
      return;
    }
    if ((!auto_launch && !manual_full && !auto_full_tries) || changing || carplay_resetting()) return;
    if (carplay_link < 0 || carplay_live == CARPLAY_LIVE_RESTORE_FAILED) {
      clearAutoFull(false);
      return;
    }
    if (carplay_live < 0) {
      auto_launch = false;
      if (!manual_full) {
        auto_full_tries = 0;
        syncLaunching();
        return;
      }
    }
    if (!auto_launch && !manual_full) {
      auto_full_tries = 0;
      syncLaunching();
      return;
    }
    if (carplay_link == 0 || carplay_stopping()) {
      expireFullScreenRequest();
      syncLaunching();
      return;
    }
    if (last.layoutState == 3) {
      expireFullScreenRequest();
      syncLaunching();
      if ((!auto_launch && !manual_full) || !window_visible || !tileReady()) return;
      u32 now = GetTickCount();
      bool send_due = auto_full_tries == 0 ||
                      (auto_full_tries < AUTO_FULL_MAX_TRIES &&
                       now - auto_full_at <= AUTO_FULL_TIMEOUT_MS - AUTO_FULL_RETRY_MS &&
                       now - auto_full_last_at >= AUTO_FULL_RETRY_MS);
      if (!send_due) return;
      syncLayout();
      if (last.layoutState == 3) {
        if (changing || covered || carplay_busy || !window_visible || !tileReady() ||
            (!auto_launch && !manual_full) || carplay_link <= 0 || carplay_stopping() ||
            carplay_live == CARPLAY_LIVE_RESTORE_FAILED || (!manual_full && carplay_live < 0)) {
          syncLaunching();
          return;
        }
        sendFullScreenRequest(GetTickCount());
        return;
      }
    }
    if (fullView() && auto_launch) {
      clearAutoFull(false);
      int grant = USB_RETURN_NONE;
      if (usbRequestSent()) {
        validateUsbRequest();
        bool allowed = usb_return == USB_RETURN_SENT;
        usb_return = USB_RETURN_NONE;
        if (!allowed) return;
        grant = usb_stream_required ? USB_RETURN_NATIVE : USB_RETURN_PAGE;
      }
      requestPlayback(grant);
    }
  }

  bool usbRequestSent() const
  {
    return usb_return == USB_RETURN_SENT || usb_return == USB_RETURN_STALE;
  }

  void setUsbReturn(int state, unsigned reason = USB_ALLOWED)
  {
    if (state == usb_return) return;
    diag_handoff(USB_RECOVERY, usb_return, state, reason);
    usb_return = state;
    if (last.layoutState == 7 && state && state != USB_RETURN_STALE) return;
    if (state == USB_RETURN_WAITING) diag_checkpoint(DIAG_USB_WAIT);
    else if (state == USB_RETURN_CONNECTING) diag_checkpoint(DIAG_USB_CONNECTING);
    else if (state == USB_RETURN_EARLY_LIVE) diag_checkpoint(DIAG_USB_EARLY_LIVE);
    else if (state == USB_RETURN_NATIVE) diag_checkpoint(DIAG_USB_NATIVE);
    else if (state == USB_RETURN_SENT) diag_checkpoint(DIAG_USB_REQUEST);
    else if (reason) diag_checkpoint(reason == USB_EXPIRED ? DIAG_USB_EXPIRED : DIAG_USB_CANCEL);
  }

  void cancelUsbReturn(unsigned reason)
  {
    if (!usb_return || usb_return == USB_RETURN_STALE) return;
    carplay_usb_cancel_hidden(reason);
    setUsbReturn(usbRequestSent() ? USB_RETURN_STALE : USB_RETURN_NONE, reason);
  }

  unsigned usbGrantBlock()
  {
    if (usb_return != USB_RETURN_SENT) return USB_STALE;
    if (GetTickCount() - usb_sent_at >= AUTO_FULL_TIMEOUT_MS) return USB_EXPIRED;
    if (usb_layout7_request && !carplay_usb_pin_valid()) return USB_STALE;
    if (fullView()) return carplay_usb_grant_valid(usb_stream_required, usb_layout7_request) ? USB_ALLOWED : USB_UNAVAILABLE;
    int state = carplay_usb_return_state(usb_layout7_request ? 7 : last.layoutState, 0);
    if (state < 0) return -state;
    if (state == USB_RETURN_NATIVE) usb_stream_required = true;
    else if (state != USB_RETURN_PAGE || usb_stream_required) return USB_NATIVE_LOST;
    return carplay_link == CARPLAY_LINK_PHONE ? USB_ALLOWED : USB_DISCONNECTED;
  }

  void validateUsbRequest()
  {
    unsigned reason = usbGrantBlock();
    if (reason) cancelUsbReturn(reason);
  }

  void tryUsbReturn()
  {
    if (usbRequestSent()) {
      validateUsbRequest();
      return;
    }
    u32 now = GetTickCount();
    bool urgent = last.layoutState == 7;
    bool tile = last.layoutState == 3 && usb_return != USB_RETURN_NATIVE && usb_return != USB_RETURN_PAGE;
    bool discovering = usb_return == USB_RETURN_WAITING || tile;
    u32 timeout = urgent ? USB_LAYOUT7_MS : discovering ? USB_DISCOVERY_MS : USB_RETURN_TIMEOUT_MS;
    if (now - usb_left_at >= timeout) {
      cancelUsbReturn(tile ? USB_HOME : USB_EXPIRED);
      return;
    }
    int state = carplay_usb_return_state(last.layoutState, 0);
    if (state < 0) {
      cancelUsbReturn(-state);
      return;
    }
    if (state == USB_RETURN_WAITING && usb_return != USB_RETURN_WAITING) {
      cancelUsbReturn(USB_DISCONNECTED);
      return;
    }
    if ((usb_return == USB_RETURN_NATIVE && state != USB_RETURN_NATIVE) ||
        (urgent && usb_return == USB_RETURN_PAGE && state == USB_RETURN_CONNECTING)) {
      cancelUsbReturn(USB_NATIVE_LOST);
      return;
    }
    if (last.layoutState == 4) return;
    if (tile && usb_return == USB_RETURN_CONNECTING && !usb_native_page) return;
    if (tile && (carplay_stopping() || (state != USB_RETURN_NATIVE && state != USB_RETURN_PAGE))) return;
    if (state != usb_return) {
      setUsbReturn(state);
      usb_native_at = now;
    }
    if (state != USB_RETURN_NATIVE && state != USB_RETURN_PAGE) return;
    u32 settle = urgent ? 0 : state == USB_RETURN_NATIVE ? USB_RETURN_SETTLE_MS : USB_PAGE_SETTLE_MS;
    if (now - usb_native_at < settle || (!urgent && carplay_stopping()) ||
        carplay_requested() || carplay_link != CARPLAY_LINK_PHONE) return;
    if (!carplay_usb_pin_request(urgent)) {
      cancelUsbReturn(USB_STALE);
      return;
    }
    usb_stream_required = state == USB_RETURN_NATIVE;
    usb_layout7_request = urgent;
    usb_sent_at = now;
    setUsbReturn(USB_RETURN_SENT);
    armWatch();
    sysui->requestFullScreenView();
    if (urgent) {
      if (state == USB_RETURN_NATIVE) diag_checkpoint(DIAG_USB_NATIVE);
      diag_checkpoint(DIAG_USB_REQUEST);
    }
  }

  void applyGeometry(const SystemUI_LayoutInfo &l)
  {
    unsigned prev = last.layoutState;
    bool was_full = fullView();
    last = l;
    if (fullView()) diag_checkpoint(DIAG_FULL_VIEW);
    bool supported = (l.layoutState >= 2 && l.layoutState <= 4) || l.layoutState == 7;
    if (was_full && !fullView()) {
      diag_handoff(USB_DEPARTURE, prev, l.layoutState, USB_ALLOWED);
      if (usbRequestSent()) cancelUsbReturn(USB_REOPENED);
      int state = !supported ? -USB_BAD_LAYOUT : usbRequestSent() ? -USB_STALE :
                  carplay_usb_return_state(l.layoutState, &usb_native_page);
      diag_handoff(USB_DECISION, l.layoutState, state > 0 ? state : USB_RETURN_NONE, state < 0 ? -state : USB_ALLOWED);
      if (state > 0) {
        usb_left_at = usb_native_at = GetTickCount();
        setUsbReturn(state);
        armWatch();
      }
    } else if (!supported || (l.layoutState == 7 && prev != 7)) {
      cancelUsbReturn(USB_BAD_LAYOUT);
    } else if (prev == 7 && l.layoutState != 7 && (l.layoutState != 4 || !usbRequestSent())) {
      cancelUsbReturn(l.layoutState == 3 ? USB_HOME : USB_REOPENED);
    } else if (prev == 3 && l.layoutState == 2) {
      usb_native_at = GetTickCount();
    } else if (prev == 2 && l.layoutState == 3) {
      if (usbRequestSent()) rearm_on_open = false;
      else cancelUsbReturn(USB_REOPENED);
    }
    carplay_set_layout(fullView(), l.layoutState == 2 || l.layoutState == 3,
                       was_full && l.layoutState == 7 && usb_return && !usbRequestSent());
    if (l.layoutState == 2) {
      auto_launch = false;
      manual_full = false;
      auto_full_tries = 0;
      auto_full_expired = false;
      rearm_on_open = !carplay_busy && !carplay_requested();
    } else if (l.layoutState == 3) {
      if (prev != 3) {
        auto_full_expired = false;
        resetTileSettle();
      }
      if (prev == 4) {
        auto_launch = false;
        manual_full = false;
        auto_full_tries = 0;
        rearm_on_open = false;
      } else if (prev == 2 && rearm_on_open) {
        rearm_on_open = false;
        if (!carplay_busy && carplay_live >= 0 && carplay_link >= 0) {
          auto_launch = true;
          manual_full = false;
          auto_full_tries = 0;
        }
      }
    } else if (l.layoutState == 4) {
      expireFullScreenRequest();
      manual_full = false;
      auto_full_tries = 0;
      if (usbRequestSent()) {
        rearm_on_open = false;
        auto_launch = false;
        if (fullView()) {
          unsigned reason = usbGrantBlock();
          auto_launch = !reason;
          diag_handoff(USB_GRANT, usb_return, auto_launch, reason);
          if (auto_launch) diag_checkpoint(DIAG_USB_GRANT);
          else cancelUsbReturn(reason);
        }
      } else if ((prev == 2 && rearm_on_open) || (prev == 3 && !auto_full_expired)) {
        rearm_on_open = false;
        if (!carplay_busy && carplay_live >= 0 && carplay_link >= 0) auto_launch = true;
      }
      if (!fullView()) auto_launch = false;
      else if (!auto_launch) usb_return = USB_RETURN_NONE;
      auto_full_expired = false;
    } else {
      auto_launch = false;
      manual_full = false;
      auto_full_tries = 0;
      auto_full_expired = false;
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
    setProp(P_CAN_RESTART, "canRestart", carplay_can_reset());
    syncPicture();
  }

  void syncLayout(bool had_will = false, bool did = false)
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
      if (!had_will && usb_return == USB_RETURN_SENT) validateUsbRequest();
#if IPLAYVIEW_DIAG
      if (l.layoutState == 7 || last.layoutState == 7) {
        if (!had_will) diag_handoff(DIAG_LAYOUT_POLL, last.layoutState, l.layoutState, window_visible);
        diag_handoff(DIAG_LAYOUT_ORIGIN, l.x, l.y, l.layoutState);
        diag_handoff(DIAG_LAYOUT_SIZE, l.width, l.height, l.layoutState);
        diag_handoff(DIAG_LAYOUT_SECONDARY, l.secondaryX, l.secondaryY, l.layoutState);
      }
#endif
      applyGeometry(l);
    }
    if (last.layoutState == 7) {
      if (did) return;
      if (!changing && usb_return && !usbRequestSent()) tryUsbReturn();
    }
    syncWindow();
  }

  void syncWindow()
  {
    bool show = last.layoutState == 3 || last.layoutState == 4;
    if (show == window_visible || (show && (!loaded || carplay_busy))) return;
    diag_handoff(DIAG_LAYOUT_VISIBILITY, window_visible, show, last.layoutState);
    window_visible = show;
    gl_view_set_visible(show ? 1 : 0);
    if (!show) {
      view->window()->hide();
      return;
    }
    if (last.layoutState == 3) resetTileSettle();
    blank_ticks = 0;
    awaiting_frame = true;
    armWatch();
    if (plain_surface && !frames) {
      HANDLE h = CreateFileW(plain_marker, GENERIC_WRITE, 0, 0, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, 0);
      if (h != INVALID_HANDLE_VALUE) CloseHandle(h);
    }
    diag_checkpoint(DIAG_SHOW);
    view->window()->show();
    view->window()->requestActivate();
  }

  void onBeat()
  {
    if (__atomic_load_n(&render_pending, __ATOMIC_ACQUIRE) &&
        ++render_beats >= (decoder_on_frame ? 12 : 30) &&
        finish_render_wait(&render_pending, 0) &&
        shown_key && window_visible && !changing && carplay_is_showing()) {
      seen_frames = decoder_frames;
      view->quickWindow()->update();
    }
    if (covered != carplay_busy) {
      covered = carplay_busy;
      if (covered) {
        cancelUsbReturn(USB_BUSY);
        carplay_set_layout_pending(1);
      }
      setProp(P_COVERED, "covered", covered);
      if (!covered && !changing) {
        syncLayout();
        carplay_set_layout_pending(0);
        if (carplay_requested() || (window_visible && awaiting_frame && blank_ticks < 24 && !watch_timer)) armWatch();
      }
    }
    tryAutoLaunch();
    if (!changing && carplay_usb_verify_pending()) {
      syncLayout();
      if (!changing && fullView() && !covered) carplay_usb_confirm_full();
    }
    if (!changing && last.layoutState == 7 && usb_return && !usbRequestSent()) syncLayout();
    if (!changing && !asked_back && carplay_camera_return_ready()) {
      syncLayout();
      if (!changing && carplay_camera_return_ready()) {
        asked_back = true;
        armWatch();
        sysui->requestFullScreenView();
      }
    }
    if (shown_key != pictureKey()) syncPicture();
    if (!decoder_on_frame) onFrame();
    if (beats++ % (decoder_on_frame ? 8u : 20u)) return;
    if (!watch_timer && carplay_usb_release_pending()) syncLayout();
#if IPLAYVIEW_DIAG || IPLAYVIEW_GRAPHICS_DIAG
    setProp(P_REPORT_STATUS, "reportStatus", report_status());
#endif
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
    syncLaunching();
    setProp(P_CAN_RESTART, "canRestart", carplay_can_reset());
  }

  void armWatch()
  {
    watch_ticks = usb_return && !usbRequestSent() ? USB_RETURN_TIMEOUT_MS / 250 + 2 : 24;
    if (!watch_timer) watch_timer = startTimer(250, Qt::CoarseTimer);
  }

  QIVIBuiltInSystemUI *sysui;
  int watch_timer, watch_ticks, beat_timer;
  bool changing, window_visible, loaded, awaiting_frame, asked_back;
  bool auto_launch, manual_full, auto_full_expired, rearm_on_open;
  unsigned tile_generation, synced_generation, swapped_generation;
  int render_pending;
  u8 render_beats;
  unsigned frames, blank_ticks;
  int described;
  unsigned beats, seen_frames;
  int shown_key, frame_pending;
  int covered;
  int auto_full_tries;
  u32 auto_full_at, auto_full_last_at, tile_ready_at;
  int usb_return, usb_native_page;
  bool usb_stream_required, usb_layout7_request;
  u32 usb_left_at, usb_native_at, usb_sent_at;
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
static void dispatch_frame(void) { active_shell->notifyFrame(); }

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

Shell *shell_create(QQuickView *view)
{
  QIVIBuiltInSystemUI *sysui = load_ivi() ? new (ihu_alloc(1024)) QIVIBuiltInSystemUI() : 0;
  shell_meta.d.superdata = qobject_meta_import;
  Shell *s = new (ihu_alloc(sizeof(Shell) + 64)) Shell(view, sysui);
  active_shell = s;
  if (connect_sig(s, "2frameReady()", s, "1onFrame()", Qt::QueuedConnection)) decoder_on_frame = dispatch_frame;
  if (connect_sig(view->object(), "2beforeSynchronizing()", s, "1onSync()", Qt::DirectConnection))
    connect_sig(view->object(), "2frameSwapped()", s, "1onSwapSignal()", Qt::DirectConnection);
  bool ok = connect_sig(view->object(), "2frameSwapped()", s, "1onSwapped()");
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
