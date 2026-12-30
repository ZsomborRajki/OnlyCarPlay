#include "dipo.h"
#include "pinch.h"
#include "into.h"

volatile int carplay_link;
volatile int carplay_size;
volatile int carplay_busy;
volatile int carplay_live;
volatile int carplay_x, carplay_y, carplay_w, carplay_h;

enum {
  SETTLE_MS = 60000,
  ACTIVE_POLL_MS = 40,
  IDLE_POLL_MS = 300,
  PICTURE_WAIT_MS = 20,
  SEARCH_MS = 2000,
  USB_CONNECT_MS = 12000,
  USB_ANSWER_MS = 2000,
  USB_LOADING_MS = 2000,
  USB_GAP_MS = 5000,
  USB_STOP_MS = 500,
  USB_FACTORY_MS = 1500,
  CAMERA_CLEAR_MS = 500,
  CAMERA_RETURN_MS = 5000
};

static volatile int wanted, in_full, active, ending, draining, reset_pending;
static int shell_ready;
static volatile int layout_pending, layout_changing, touch_pending;
static volatile unsigned app_layout;
enum { CAMERA_NONE, CAMERA_ON, CAMERA_OVER, CAMERA_TAKEN };
static volatile int camera_back;                       /* whether the camera interrupted full-screen playback that has not come back yet */
static dipo_state camera_source;
static volatile int camera_selected;
static volatile u32 camera_at;
static int shown;
enum { USB_OFF, USB_EARLY, USB_ASKED, USB_GAP, USB_PROMPT, USB_LOADING, USB_ADOPTING };
static volatile int usb_phase;
enum { WAIT_SHORT, WAIT_POLL, WAIT_PICTURE };
static dipo_state usb_source;
static u32 usb_started, usb_picture_at;
static int usb_adopted_gap;
static volatile u32 factory_until;
static volatile u32 live_since;
static int refused, release_after_loss;
static u32 drain_started, try_started_at;
static wchar_t try_marker_path[300];

static int is_requested(void) { return wanted && in_full && !ending; }
#if IPLAYVIEW_DIAG
static void trace_usb_poll(void)
{
  static dipo_state last;
  static unsigned flags;
  static int seen;
  int watch = usb_phase;
  if (!watch || (watch == USB_PROMPT && dipo_st.session <= 1)) {
    seen = 0;
    return;
  }
  unsigned current = in_full | (layout_pending << 1) | (carplay_busy << 2);
  unsigned owner = dipo_st.screen && !dipo_st.owner_pending ? dipo_st.owner : ~0u;
  if (!seen || last.session != dipo_st.session || last.status != dipo_st.status || last.stream != dipo_st.stream)
    diag_handoff(DIAG_USB_SOURCE, dipo_st.session, dipo_st.status, dipo_st.stream);
  if (!seen || last.owner != owner || last.stream != dipo_st.stream || flags != current)
    diag_handoff(DIAG_USB_OWNER, owner, dipo_st.stream, current);
  if (seen && (last.client != dipo_st.client || last.screen != dipo_st.screen || last.input != dipo_st.input))
    diag_handoff(DIAG_USB_IDENTITY, last.client != dipo_st.client, last.screen != dipo_st.screen, last.input != dipo_st.input);
  last = dipo_st;
  last.owner = owner;
  flags = current;
  seen = 1;
}
#endif

int carplay_usb_reconnecting(void)
{
  return is_requested() && usb_phase == USB_GAP;
}

int carplay_usb_preventing(void)
{
  return is_requested() && usb_phase != USB_OFF;
}

static int usb_waiting(void)
{
  return usb_phase == USB_EARLY || usb_phase == USB_GAP;
}

static int allow_prevention(void)
{
  return is_requested() && active && !carplay_busy && !layout_pending && gl_view_context_ready();
}

static int allow_display_claim(void)
{
  if (usb_waiting())
    return allow_prevention() && !draining && dipo_usb_ready(!!dipo_st.stream) && allow_prevention();
  return is_requested() && !layout_pending;
}

int carplay_is_connecting(void)
{
  return is_requested() && !layout_pending && !draining && !carplay_busy && carplay_link > 0 &&
         (carplay_live == CARPLAY_LIVE_IDLE || carplay_live == CARPLAY_LIVE_ASKING);
}
int carplay_is_showing(void) { return carplay_live == CARPLAY_LIVE_ACTIVE && is_requested() && !draining && !carplay_busy && !touch_pending; }
int carplay_touch_ready(void) { return !layout_pending && carplay_link == CARPLAY_LINK_PHONE && carplay_is_showing() && gl_view_state > 0; }
int carplay_requested(void) { return wanted; }
int carplay_factory_layout(void) { return app_layout == 7; }
int carplay_stopping(void) { return draining || (active && !wanted); }
void carplay_set_layout_pending(int covered, int changing)
{
  layout_changing = changing;
  layout_pending = covered || changing;
  if (!layout_pending || usb_waiting()) ring_wake();
}
void carplay_touch_press(u32 point) { touch_on_press(point); }

static int acquire_try_marker(void)
{
  wsprintfW(try_marker_path, L"%sfull-try", g_data_dir);
  if (GetFileAttributesW(try_marker_path) != INVALID_FILE_ATTRIBUTES) {
    DeleteFileW(try_marker_path);
    return 0;
  }
  HANDLE h = CreateFileW(try_marker_path, GENERIC_WRITE, 0, 0, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, 0);
  if (h == INVALID_HANDLE_VALUE) return 0;
  CloseHandle(h);
  try_started_at = GetTickCount() | 1u;
  return 1;
}

static int same_identity(const dipo_state *before)
{
  return before->client == dipo_st.client && before->settings == dipo_st.settings && before->told == dipo_st.told &&
         before->session == dipo_st.session && before->screen == dipo_st.screen && before->input == dipo_st.input;
}

/* The factory player cannot play FULL_H: a phone that took it is kept from the factory page in the tile and the launcher too. */
int carplay_lends(int full_phone)
{
  return full_phone ? !ending && app_layout != 7 : is_requested() && !layout_changing;
}

static void set_camera(int from, int to)
{
  if (from == to || !__sync_bool_compare_and_swap(&camera_back, from, to)) return;
  diag_handoff(DIAG_CAMERA_STATE, to, dipo_st.status, dipo_st.owner);
}

__attribute__((noinline)) static void track_camera(u32 now)
{
  int before = camera_back, state = before;
  if (state && (carplay_link != CARPLAY_LINK_PHONE || !same_identity(&camera_source))) state = CAMERA_NONE;
  if (dipo_st.status == SAID_CAMERA) {
    if (shown) camera_source = dipo_st;
    if (shown || state) state = CAMERA_ON;
  } else if (dipo_st.status == SAID_CALL) {
    state = CAMERA_NONE;
  } else if (state == CAMERA_ON && !carplay_busy) {
    camera_selected = dipo_st.selected;
    camera_source.status = dipo_st.status;
    camera_at = now;
    state = CAMERA_OVER;
  } else if (state != CAMERA_ON) {
    if (dipo_st.status != camera_source.status) camera_selected = 0;
    if (now - camera_at >= CAMERA_RETURN_MS) state = CAMERA_NONE;
  }
  if (dipo_st.status <= SAID_CALL) shown = 0;
  set_camera(before, state);
}

int carplay_camera_over(void)
{
  return camera_back == CAMERA_OVER && !wanted && !carplay_busy && carplay_live >= 0 && GetTickCount() - camera_at >= CAMERA_CLEAR_MS;
}

int carplay_take_camera_return(void)
{
  if (!carplay_camera_over() || (app_layout == 4 && !in_full)) return 0;
  int back = in_full || app_layout == 3 || (app_layout == 2 && camera_selected);
  camera_at = GetTickCount();
  set_camera(CAMERA_OVER, back ? CAMERA_TAKEN : CAMERA_NONE);
  return back;
}

static void mark_restore_failed(void)
{
  wanted = 0;
  refused = 1;
  carplay_link = CARPLAY_LINK_CLOSED;
  carplay_live = CARPLAY_LIVE_RESTORE_FAILED;
  diag_session_end(CARPLAY_LIVE_RESTORE_FAILED);
  if (!active && !draining) diag_flush();
}

static void leave_active(int state)
{
  int was_active = carplay_live == CARPLAY_LIVE_ACTIVE;
  carplay_live = state;
  if (was_active) cluster_wake();
}

static void end_session(int reason)
{
  draining = 1;
  drain_started = GetTickCount();
  leave_active(CARPLAY_LIVE_IDLE);
  decoder_stop();
  pinch_place(0);
  int restored = dipo_restore_touch_rects();
  int released = dipo_release_display(reason == CARPLAY_LIVE_NO_PICTURE ? DIPO_EXHAUSTED : DIPO_HANDOFF);
  if (!restored || !released || reason == CARPLAY_LIVE_RESTORE_FAILED) mark_restore_failed();
  else carplay_live = reason;
  if (carplay_live != CARPLAY_LIVE_RESTORE_FAILED) diag_session_end(carplay_live);
  carplay_w = 0;
  ring_reset_stream();
}

static int restore_sizes(int *rival)
{
  dipo_state before = dipo_st;
  if (dipo_poll(refused, 0)) {
    int result = dipo_apply_sizes(0, 0, 0);
    if (result != DIPO_UNAVAILABLE) return result == 0;
    if (!same_identity(&before)) return 0;
  }
  int result = dipo_poll(refused, 1);
  if (result == DIPO_POLL_RIVAL) *rival = 1;
  return result != DIPO_POLL_FAILED && dipo_apply_sizes(0, 0, 1) == 0;
}

static int allow_factory(void)
{
  return factory_until && (int)(factory_until - GetTickCount()) > 0 && !wanted && !in_full &&
         !ending && !refused && !carplay_busy && !layout_pending && carplay_factory_layout();
}

static void yield_usb(void)
{
  if (usb_waiting()) {
    ring_set_all_policy();
    int native = 0;
    if (!dipo_release_pending && !dipo_yield_phone(&usb_source, &native)) {
      diag_restore_issue(RESTORE_DISPLAY_OWNER);
      mark_restore_failed();
    } else if (native && (wanted || carplay_factory_layout())) {
      usb_source.session = 4;
      factory_until = GetTickCount() + USB_FACTORY_MS;
    }
  }
  if (usb_waiting() || usb_phase == USB_ASKED)
    diag_handoff(DIAG_USB_YIELD, dipo_st.session, dipo_st.status, usb_phase);
  usb_phase = USB_OFF;
}

static void release_request(int ready, int *rival)
{
  ring_set_all_policy();
  if (ready && !dipo_clear_connect_mark()) {
    diag_restore_issue(RESTORE_CONNECT_MARK);
    mark_restore_failed();
  }
  if (dipo_resized && (!ready || !restore_sizes(rival))) {
    diag_restore_issue(RESTORE_SIZE);
    mark_restore_failed();
  } else carplay_size = 0;
  dipo_resized = 0;
}

static void handle_dipo_lost(int *ready, int *live_open, int *lent)
{
  usb_phase = USB_OFF;
  int used_ipc = ring_is_open() || dipo_ipc_used();
  int uncertain = dipo_reset_after_loss(active);
  if (uncertain) diag_restore_issue(RESTORE_DIPO_LOST);
  wanted = 0;
  pinch_close();
  into_gone();
  *ready = 0;
  active = 0;
  *lent = 0;
  camera_back = CAMERA_NONE;
  shown = 0;
  ring_set_all_policy();
  decoder_set_cover_ts(0);
  if (uncertain || used_ipc) refused = 1;
  carplay_link = refused ? CARPLAY_LINK_CLOSED : CARPLAY_LINK_NONE;
  carplay_size = 0;
  if (*live_open) {
    *live_open = 0;
    end_session(uncertain ? CARPLAY_LIVE_RESTORE_FAILED : CARPLAY_LIVE_IDLE);
  }
  else if (uncertain) mark_restore_failed();
  if (carplay_live != CARPLAY_LIVE_RESTORE_FAILED) {
    if (draining || !cluster_released()) release_after_loss = 1;
    else dipo_release_owner();
  }
}

static int can_pump_popup(int live_open)
{
  return live_open && !dipo_pending_echo && !decoder_failed &&
         carplay_link == CARPLAY_LINK_PHONE &&
         dipo_st.status == SAID_POPUP && dipo_st.stream &&
         dipo_st.owner == OWNER_PHONE && dipo_st.screen &&
         dipo_st.input && dipo_st.input == dipo_owned_input;
}

static int rival_at_transition(u32 now, u32 *searched)
{
  if (*searched == now) return 0;
  *searched = now;
  return dipo_rival_running();
}

static int resume_after_pause(int *lent, u32 changed, u32 *since, u32 *decoded, u32 *decoded_at, u32 *given)
{
  *decoded = decoder_frames;
  dipo_taken = dipo_release_pending = 1;
  dipo_prev_status = SAID_CARPLAY;
  *since = *decoded_at = changed;
  *given = ring_frames_in();
  decoder_watch_output();
  *lent = 0;
  return 1;
}

static int sync_touch_and_size(u32 now, u32 *looked, int recheck)
{
  const u32 rect[4] = { (u32)carplay_x, (u32)carplay_y, (u32)carplay_w, (u32)carplay_h };
  int status = recheck ? dipo_check_status(dipo_prev_status, 1) : dipo_st.status == dipo_prev_status;
  if (status < 0) return status;
  if (!status) {
    leave_active(CARPLAY_LIVE_PAUSED);
    *looked = now - 250;
    return 0;
  }
  if (carplay_size != (carplay_h == FULL_H ? 2 : 1)) {
    int sz = dipo_apply_sizes(1, is_requested(), recheck);
    if (sz == DIPO_UNAVAILABLE || sz == DIPO_COVERED) return sz;
    if (sz == DIPO_SIZE_RETRY) {
      if (is_requested()) leave_active(CARPLAY_LIVE_PAUSED);
      *looked = now - 250;
      return 0;
    }
    if (sz < 0) {
      refused = 1;
      carplay_link = CARPLAY_LINK_CLOSED;
      wanted = 0;
      return 0;
    }
    carplay_size = sz;
  }
  int placed = dipo_place_touch_rects(rect, is_requested(), recheck);
  if (placed == DIPO_UNAVAILABLE || placed == DIPO_COVERED) return placed;
  if (placed == -1) {
    touch_pending = 1;
    *looked = now - 250;
    return 0;
  }
  if (placed <= 0) {
    refused = 1;
    carplay_link = CARPLAY_LINK_CLOSED;
    wanted = 0;
    return 0;
  }
  touch_pending = 0;
  pinch_place(rect);
  return 1;
}

static DWORD worker_wait_ms(int ready, int wait_for_poll, u32 looked)
{
  if (usb_waiting() || usb_phase == USB_ASKED || (usb_phase == USB_PROMPT && dipo_st.session == 2)) return 4;
  if (draining || reset_pending) return 10;
  if (!ready) return 100;
  if (!active && !wanted) {
    if (camera_back >= CAMERA_OVER) return ACTIVE_POLL_MS;
    u32 idle = GetTickCount() - looked;
    return factory_until || try_started_at || idle >= IDLE_POLL_MS - 100 ? 100 : IDLE_POLL_MS - idle;
  }
  if (!wait_for_poll || !wanted || ending || (dipo_st.stream && wait_for_poll != WAIT_PICTURE)) return 4;
  u32 elapsed = GetTickCount() - looked;
  if (elapsed >= ACTIVE_POLL_MS) return 0;
  u32 left = ACTIVE_POLL_MS - elapsed;
  return wait_for_poll == WAIT_PICTURE && left > PICTURE_WAIT_MS ? PICTURE_WAIT_MS : left;
}

static int playing_undisturbed(u32 now)
{
  return is_requested() && !reset_pending && carplay_live == CARPLAY_LIVE_ACTIVE && usb_phase == USB_OFF &&
         !camera_back && !layout_pending && !touch_pending && !decoder_failed &&
         gl_view_context_ready() && ring_wakes_worker() && !dipo_ipc_news(now);
}

static void worker_wait(int ready, int wait_for_poll, u32 looked, int resume_picture)
{
  if (resume_picture && carplay_live != CARPLAY_LIVE_ACTIVE) cluster_wake();
  ring_wait(worker_wait_ms(ready, wait_for_poll, looked));
  if (wait_for_poll != WAIT_PICTURE) return;
  for (u32 now; now = GetTickCount(), now - looked < ACTIVE_POLL_MS && playing_undisturbed(now);) {
    ring_pump(now);
    ring_wait(playing_undisturbed(now) ? worker_wait_ms(ready, wait_for_poll, looked) : 4);
  }
}

static int wait_for_shell(void)
{
  u32 next = 0;
  while (!ending && !__atomic_load_n(&shell_ready, __ATOMIC_ACQUIRE)) {
    u32 now = GetTickCount();
    if (!next || (int)(now - next) >= 0) {
      int link = dipo_discover();
      if (ending || __atomic_load_n(&shell_ready, __ATOMIC_ACQUIRE)) break;
      if (link == CARPLAY_LINK_PHONE) diag_checkpoint(DIAG_EARLY_PHONE);
      next = now + (link > 0 ? 200u : SEARCH_MS);
    }
    ring_wait(100);
  }
  if (!ending) return 1;
  dipo_close();
  ending = 2;
  return 0;
}

static DWORD carplay_worker(void *unused)
{
  u32 looked = 0, changed = 0, covered_at = 0, since = 0, tries = 0, decoded = 0, decoded_at = 0, given = 0, searched = 0;
  u32 usb_stopping = 0;
  int rival = 0, draining_disconnect = 0;
  int ready = 0, live_open = 0, lent = 0, was_busy = 0, resuming = 0;
  (void)unused;
  sys_touch_stack(8);
  if (!wait_for_shell()) return 0;
  for (int wait_for_poll = 0, resume_picture = 0;; worker_wait(ready, wait_for_poll, looked, resume_picture)) {
    resume_picture = 0;
    wait_for_poll = WAIT_SHORT;
    u32 now = GetTickCount();
#if IPLAYVIEW_DIAG
    if (ready) dipo_trace_menu(app_layout);
#endif
    if (reset_pending) {
      reset_pending = 0;
      if (carplay_can_reset() && dipo_poll(0, 0) && dipo_clear_connect_mark()) {
        refused = 0;
        dipo_pending_echo = 0;
        carplay_live = CARPLAY_LIVE_IDLE;
        carplay_size = 0;
        dipo_poll(0, 0);
      }
    }
    int activating = ready && !refused && !draining && !active && is_requested() && gl_view_context_ready();
    if (ready && !refused && !rival && !ending && !draining && (activating || now - searched >= SEARCH_MS)) {
      searched = now;
      rival = dipo_rival_running();
    }
    if (rival) wanted = 0;
    if (gl_view_state < 0) {
      refused = 1;
      carplay_link = CARPLAY_LINK_CLOSED;
      wanted = 0;
    }
    if (active && (!wanted || ending)) {
      u32 status;
      if (shown && !in_full && dipo_read(DIPO_STATUS, &status, 4) && status == SAID_CAMERA) {
        camera_source = dipo_st;
        set_camera(CAMERA_NONE, CAMERA_ON);
      }
      shown = 0;
      yield_usb();
      if (live_open) {
        live_open = 0;
        end_session(carplay_live == CARPLAY_LIVE_RESTORE_FAILED ? CARPLAY_LIVE_RESTORE_FAILED : CARPLAY_LIVE_IDLE);
      }
      if (carplay_live > 0) carplay_live = CARPLAY_LIVE_IDLE;
      lent = was_busy = resuming = 0;
      covered_at = 0;
      release_request(ready, &rival);
      active = 0;
      if (!draining) diag_flush();
    }
    if (factory_until && !active) {
      if (!ready || rival || refused || ending || wanted || carplay_busy || (int)(factory_until - now) <= 0)
        factory_until = 0;
      else if (allow_factory()) {
        int sent = dipo_resume_factory(&usb_source, allow_factory);
        diag_handoff(DIAG_USB_FACTORY, usb_source.session, 7, sent);
        (void)sent;
        factory_until = 0;
      }
    }
    int wait_cluster = ((draining_disconnect && !ending) || rival || release_after_loss) && !cluster_released();
    if (wait_cluster && !draining) {
      draining = 1;
      drain_started = GetTickCount();
    }
    if (draining) {
      int done = decoder_stopped();
      if (done > 0 && wait_cluster) done = 0;
      if (done < 0 || (!done && GetTickCount() - drain_started >= DECODER_STOP_MS)) {
        diag_restore_issue(done < 0 ? RESTORE_DECODER_FAILED : wait_cluster ? RESTORE_CLUSTER_TIMEOUT : RESTORE_DECODER_TIMEOUT);
        mark_restore_failed();
        draining = 0;
        diag_flush();
      } else if (done) {
        draining = 0;
        diag_flush();
      }
    }
    if (!draining) draining_disconnect = 0;
    if (release_after_loss) {
      if (draining) continue;
      release_after_loss = 0;
      if (carplay_live != CARPLAY_LIVE_RESTORE_FAILED) dipo_release_owner();
    }
    if (try_started_at && !draining && (!active || (int)(now - try_started_at) > SETTLE_MS)) {
      try_started_at = 0;
      DeleteFileW(try_marker_path);
    }
    if (ending) {
      if (active || draining) continue;
      pinch_close();
      dipo_close();
      dipo_release_owner();
      ending = 2;
      return 0;
    }
    if (rival) {
      if (draining) continue;
      pinch_close();
      into_gone();
      camera_back = CAMERA_NONE;
      rival = 0;
      if (!refused) {
        ready = 0;
        dipo_release_owner();
        carplay_live = CARPLAY_LIVE_IDLE;
        carplay_link = CARPLAY_LINK_RIVAL;
        wanted = 0;
        searched = GetTickCount();
        continue;
      }
    }
    if (activating && is_requested()) {
      if (!touch_prepare()) {
        wanted = 0;
        carplay_live = CARPLAY_LIVE_NO_TOUCH;
        continue;
      }
      if (!acquire_try_marker()) {
        wanted = 0;
        carplay_live = CARPLAY_LIVE_INTERRUPTED;
        continue;
      }
      active = 1;
      cluster_wake();
      looked = now - 250;
    }
    dipo_state before_poll;
    int recheck = 0, polled;
poll_again:
    polled = 0;
    if ((usb_phase == USB_PROMPT && dipo_st.session == 2 && dipo_u32(DIPO_SESSION) != 2) ||
        ((usb_waiting() || usb_phase == USB_ASKED) && !dipo_st.stream &&
         dipo_u32(dipo_st.screen + 0x1C) != OWNER_PHONE)) looked = now - 250;
    if (recheck || (active && dipo_ipc_news(now)) || now - looked >= ((active || !ready || camera_back >= CAMERA_OVER) ? ACTIVE_POLL_MS : 250u)) {
      looked = now;
      if (!ready) {
        if (dipo_is_alive()) dipo_poll_cover();
        if (searched && now - searched < SEARCH_MS) continue;
        searched = now | 1u;
        if (carplay_link < 0 && carplay_link != CARPLAY_LINK_RIVAL) continue;
        int link = dipo_attach();
        if (link <= 0) {
          carplay_link = link;
          continue;
        }
        ready = dipo_poll(refused, 0);
        if (!ready) handle_dipo_lost(&ready, &live_open, &lent);
        continue;
      }
      if (!recheck) before_poll = dipo_st;
      int result = dipo_poll(refused, recheck);
      if (result == DIPO_POLL_FAILED) goto unavailable;
      if (result == DIPO_POLL_RIVAL && !refused) {
        rival = 1;
        wanted = 0;
        continue;
      }
      polled = 1;
    }
    pinch_poll(now);
observed:
#if IPLAYVIEW_DIAG
    if (polled) trace_usb_poll();
#endif
    if (usb_phase == USB_EARLY && usb_source.session == 3 && dipo_st.session == 4)
      usb_source.session = 4;
    if (usb_phase == USB_EARLY && carplay_busy) yield_usb();
    if (usb_waiting()) {
      if (!allow_prevention() || !same_identity(&usb_source) || dipo_st.status != usb_source.status ||
          (dipo_st.owner != OWNER_CAR && dipo_st.owner != OWNER_PHONE) ||
          now - usb_started >= (usb_phase == USB_GAP ? USB_GAP_MS : USB_CONNECT_MS)) {
        yield_usb();
        wanted = 0;
        continue;
      }
    } else if (usb_phase == USB_ASKED || usb_phase == USB_LOADING || usb_phase == USB_ADOPTING) {
      if (!allow_prevention() || !same_identity(&usb_source) || dipo_st.status != usb_source.status ||
          (dipo_st.owner != OWNER_CAR && dipo_st.owner != OWNER_PHONE) ||
          now - usb_started >= (usb_phase == USB_ASKED ? USB_ANSWER_MS : USB_CONNECT_MS)) {
        if (usb_phase == USB_ADOPTING) wanted = 0;
        yield_usb();
      } else if (usb_phase == USB_ASKED && dipo_st.stream) {
        usb_phase = USB_LOADING;
      }
    }
    if ((usb_waiting() || usb_phase == USB_ASKED) && polled && dipo_st.owner == OWNER_CAR && !dipo_st.stream) {
      if (rival_at_transition(now, &searched)) {
        rival = 1;
        wanted = 0;
        continue;
      }
      if (dipo_prevent_takeover(allow_prevention, DIPO_USB_CONNECT) == 1)
        diag_handoff(DIAG_USB_PREVENT, dipo_st.session, dipo_st.status, usb_phase);
      else if (usb_waiting()) {
        wanted = 0;
        continue;
      }
    }
    if (polled) {
      if (camera_back || shown) track_camera(now);
      if (live_open) ring_on_poll(active, dipo_st.stream);
      if (active && gl_view_context_ready() && !dipo_track_connect(now, usb_phase == USB_PROMPT || usb_phase == USB_EARLY)) {
        diag_restore_issue(RESTORE_CONNECT_MARK);
        mark_restore_failed();
      }
    }
    if (!ready || !active || !wanted || ending || draining) continue;
    if (carplay_busy) {
      covered_at = now ? now : 1u;
      decoder_set_cover_ts(covered_at);
      if (live_open) ring_mark_covered(covered_at);
      was_busy = 1;
    } else if (was_busy) {
      was_busy = 0;
      if (live_open && covered_at) ring_mark_covered(covered_at);
    }
    if (carplay_busy || (lent && layout_pending)) {
      if (live_open) lent = 1;
      dipo_taken = 0;
      changed = now;
      tries = 0;
      leave_active(CARPLAY_LIVE_PAUSED);
      wait_for_poll = carplay_busy && !dipo_pending_echo &&
                      (dipo_st.status == SAID_CAMERA || dipo_st.status == SAID_CALL ||
                       dipo_st.status == SAID_OFF || dipo_st.status == SAID_POPUP);
      if (live_open && polled && !dipo_st.stream) ring_discard();
      else if (live_open && dipo_st.stream &&
               ((!carplay_busy && dipo_st.status == SAID_CARPLAY) || can_pump_popup(live_open))) {
        ring_pump(now);
      }
      continue;
    }
    if (!is_requested()) continue;
    if (live_open && dipo_st.session <= 1) {
      live_open = lent = resuming = 0;
      draining_disconnect = 1;
      end_session(CARPLAY_LIVE_IDLE);
      looked = now - 250;
      continue;
    }
    if (resume_picture && dipo_st.status == dipo_prev_status && dipo_st.owner != OWNER_PHONE) goto owner_lost;
    if (!gl_view_context_ready()) {
      if (live_open && dipo_taken && dipo_st.status == dipo_prev_status) goto pump;
      continue;
    }
    if (carplay_live == CARPLAY_LIVE_PAUSED) {
      if (lent && rival_at_transition(now, &searched)) {
        rival = 1;
        wanted = 0;
        continue;
      }
      carplay_live = live_open ? CARPLAY_LIVE_ASKING : CARPLAY_LIVE_IDLE;
    }
    if (polled) {
      int sz = dipo_apply_sizes(1, is_requested(), recheck);
      if (sz == DIPO_COVERED) goto observed;
      if (sz == DIPO_UNAVAILABLE) goto unavailable;
      if (sz == DIPO_SIZE_RETRY) {
        looked = now - 250;
        continue;
      }
      if (sz < 0) {
        refused = 1;
        carplay_link = CARPLAY_LINK_CLOSED;
        wanted = 0;
        continue;
      }
      carplay_size = sz;
      if (dipo_st.session <= 1 && sz == 2) usb_phase = USB_PROMPT;
    }
    if (carplay_link != CARPLAY_LINK_PHONE) {
      if (live_open) {
        live_open = 0;
        end_session(CARPLAY_LIVE_IDLE);
      }
      lent = 0;
      wait_for_poll = carplay_link == CARPLAY_LINK_READY;
      continue;
    }
    if (layout_pending && !live_open) {
      wait_for_poll = WAIT_POLL;
      continue;
    }
    if (polled && usb_phase == USB_PROMPT && !live_open && !dipo_st.stream &&
        (dipo_st.status == SAID_OTHER || dipo_st.status == SAID_MEDIA) &&
        dipo_st.owner == OWNER_CAR && dipo_st.screen && dipo_st.input) {
      if (rival_at_transition(now, &searched)) {
        rival = 1;
        wanted = 0;
        continue;
      }
      if (!ring_open()) {
        wanted = 0;
        carplay_live = CARPLAY_LIVE_NO_RING;
        continue;
      }
      int guarded = dipo_prevent_takeover(allow_prevention, DIPO_USB_CONNECT);
      if (guarded != 1) {
        ring_set_all_policy();
        if (guarded == DIPO_COVERED && !dipo_connect_ready(now)) {
          carplay_live = CARPLAY_LIVE_ASKING;
          wait_for_poll = WAIT_POLL;
        } else wanted = 0;
        continue;
      }
      usb_started = now;
      usb_source = dipo_st;
      usb_phase = USB_EARLY;
      diag_handoff(DIAG_USB_PREVENT, dipo_st.session, dipo_st.status, usb_phase);
    }
    int adopting = usb_waiting() && dipo_st.stream;
    if (!live_open && ((!polled && usb_phase) || (adopting ? dipo_st.session != 4 :
        (usb_phase == USB_GAP || !dipo_connect_ready(now))))) {
      carplay_live = CARPLAY_LIVE_ASKING;
      wait_for_poll = WAIT_POLL;
      continue;
    }
    if (!live_open) {
      tries = 0;
      changed = now - 1000;
      dipo_taken = 0;
      leave_active(CARPLAY_LIVE_ASKING);
      diag_handoff(DIAG_SESSION_OPEN, dipo_st.session, dipo_st.status, dipo_st.stream);
      diag_session_begin();
      if (!usb_waiting() && !ring_open()) {
        wanted = 0;
        end_session(CARPLAY_LIVE_NO_RING);
        continue;
      }
      if (!decoder_prepare()) {
        wanted = 0;
        end_session(CARPLAY_LIVE_NO_DECODER);
        continue;
      }
      live_open = 1;
    }
    if (dipo_taken && dipo_st.status != dipo_prev_status) {
      dipo_taken = 0;
      tries = 0;
      changed = now;
      leave_active(CARPLAY_LIVE_ASKING);
    }
    int resume_due = !dipo_taken && lent && dipo_st.status == SAID_CARPLAY;
    int stream_ready = resume_due && dipo_st.stream && !ring_needs_sps() && !ring_was_lost();
    int due = (dipo_st.status == SAID_MEDIA || dipo_st.status == SAID_OTHER)
            ? (now - changed > 500)
            : (dipo_st.status == SAID_CARPLAY && now - changed > 3000);
    if (!dipo_taken && (due || (stream_ready && dipo_st.owner == OWNER_PHONE)) && rival_at_transition(now, &searched)) {
      rival = 1;
      wanted = 0;
      continue;
    }
    if (carplay_busy) {
      if (is_requested()) leave_active(CARPLAY_LIVE_PAUSED);
      looked = now - 250;
      continue;
    }
    if (stream_ready && dipo_st.owner == OWNER_PHONE) {
      resuming = resume_after_pause(&lent, changed, &since, &decoded, &decoded_at, &given);
    }
    if (!dipo_taken && due) {
      if (!allow_display_claim()) continue;
      if (dipo_st.status == SAID_CARPLAY && dipo_st.stream) {
        lent = 0;
        changed = now;
        if (tries++ < 3 && dipo_notify_screen(SAID_OTHER, SAID_CARPLAY, allow_display_claim) && dipo_wait_status(SAID_OTHER)) continue;
        if (!allow_display_claim()) {
          --tries;
          continue;
        }
        u32 cur_st = 0;
        if (dipo_read(DIPO_STATUS, &cur_st, 4) && !dipo_status_available(cur_st)) {
          lent = 1;
          tries = 0;
          leave_active(CARPLAY_LIVE_PAUSED);
          looked = now - 250;
          continue;
        }
      }
      if (!adopting && tries < 3) diag_handoff(DIAG_DISPLAY_CLAIM, dipo_st.owner, dipo_st.status, dipo_st.stream);
      if (!allow_display_claim()) continue;
      set_camera(CAMERA_OVER, CAMERA_TAKEN);
      int claim = adopting ? dipo_adopt_display(allow_display_claim) :
                  tries++ >= 3 ? 0 : dipo_claim_display(allow_display_claim);
      if (claim == DIPO_UNAVAILABLE) {
        recheck = 1;
        goto unavailable;
      }
      if (claim == DIPO_CLAIM_RIVAL) {
        rival = 1;
        wanted = 0;
        continue;
      }
      if (claim < 0) {
        diag_restore_issue(RESTORE_CLAIM);
        mark_restore_failed();
        continue;
      }
      if (!claim) {
        if (!adopting && usb_phase == USB_EARLY && !dipo_release_pending && allow_prevention() &&
            dipo_st.session == 4 && same_identity(&usb_source) && dipo_st.status == usb_source.status &&
            dipo_usb_ready(1)) {
          looked = now - 250;
          continue;
        }
        if (adopting) {
          wanted = 0;
          continue;
        }
        if (usb_waiting()) yield_usb();
        if (!allow_display_claim()) {
          --tries;
          continue;
        }
        u32 cur_st = 0;
        if (carplay_busy || (dipo_read(DIPO_STATUS, &cur_st, 4) && !dipo_status_available(cur_st))) {
          dipo_taken = dipo_own_status = 0;
          lent = 1;
          changed = now;
          tries = 0;
          leave_active(CARPLAY_LIVE_PAUSED);
          looked = now - 250;
          continue;
        }
        wanted = 0;
        live_open = 0;
        end_session(tries > 3 ? CARPLAY_LIVE_NO_PICTURE : CARPLAY_LIVE_NO_ANSWER);
        continue;
      }
      usb_stopping = 0;
      if (usb_waiting()) {
        if (adopting) diag_handoff(DIAG_USB_ADOPT, dipo_st.session, dipo_st.status, usb_phase);
        usb_adopted_gap = usb_phase == USB_GAP;
        usb_phase = adopting ? USB_ADOPTING : USB_ASKED;
        usb_started = GetTickCount();
      } else if (tries == 1 && !lent && !dipo_st.stream && allow_prevention() &&
                 (dipo_st.status == SAID_OTHER || dipo_st.status == SAID_MEDIA) &&
                 (dipo_st.session == 3 || dipo_st.session == 4)) {
        usb_source = dipo_st;
        usb_started = GetTickCount();
        usb_phase = USB_ASKED;
      } else usb_phase = USB_OFF;
      lent = 0;
      covered_at = 0;
      decoder_set_cover_ts(0);
      resuming = 0;
      since = decoded_at = GetTickCount();
      decoded = decoder_frames;
      ring_mark_fresh_key();
      given = ring_frames_in();
      decoder_watch_output();
      continue;
    }
pump:
    ring_pump(now);
    if (!dipo_taken || !is_requested()) continue;
    u32 seq, ts;
    int have_picture = (resume_picture || resuming || decoder_frames != decoded) && decoder_latest_frame(&seq, &ts);
    int fresh = have_picture && (resuming && ts ? (int)(ts - covered_at) > 0 : seq != decoded);
    if (gl_view_context_ready() && carplay_w && (polled || (fresh && carplay_live != CARPLAY_LIVE_ACTIVE))) {
      int synced = sync_touch_and_size(now, &looked, recheck || usb_phase == USB_ADOPTING);
      if (synced == DIPO_COVERED) goto observed;
      if (synced == DIPO_UNAVAILABLE) goto unavailable;
      if (!synced) continue;
      if (resume_picture && have_picture && dipo_st.stream && !ring_needs_sps() && !ring_was_lost() && !decoder_failed)
        carplay_live = CARPLAY_LIVE_ACTIVE;
    }
    if (fresh && carplay_w && !ring_needs_sps()) {
      if (usb_phase == USB_ADOPTING && (!allow_prevention() || !dipo_usb_ready(1))) {
        wanted = 0;
        continue;
      }
      dipo_confirm_start();
      resuming = 0;
      decoded = seq;
      decoded_at = now;
      given = ring_frames_in();
      decoder_watch_output();
      if (carplay_live != CARPLAY_LIVE_ACTIVE) {
        camera_back = CAMERA_NONE;
        shown = 1;
        if (usb_phase == USB_ADOPTING) usb_phase = usb_adopted_gap ? USB_OFF : USB_LOADING;
        usb_picture_at = now;
        live_since = now;
        covered_at = 0;
        decoder_set_cover_ts(0);
        cluster_wake();
      }
      carplay_live = CARPLAY_LIVE_ACTIVE;
      if (now - since > 5000) tries = 0;
    }
    if (decoder_failed) {
      wanted = 0;
      live_open = 0;
      end_session(CARPLAY_LIVE_NO_DECODER);
      continue;
    }
    if (usb_phase == USB_LOADING && decoded_at != since && decoded_at - usb_picture_at >= USB_LOADING_MS)
      usb_phase = USB_OFF;
    if (usb_phase == USB_LOADING && dipo_st.session == 4 && decoded_at != since &&
        (dipo_st.owner == OWNER_CAR || !dipo_st.stream) && allow_prevention()) {
      if (dipo_st.stream || dipo_st.owner != OWNER_CAR) {
        if (!usb_stopping) usb_stopping = now;
        if (now - usb_stopping < USB_STOP_MS) {
          looked = now - 250;
          continue;
        }
        usb_stopping = 0;
        if (dipo_st.owner == OWNER_CAR) goto owner_lost;
        usb_phase = USB_OFF;
        continue;
      }
      if (rival_at_transition(now, &searched)) {
        rival = 1;
        wanted = 0;
        continue;
      }
      if (ring_open() && dipo_prevent_takeover(allow_prevention, DIPO_USB_GAP) == 1) {
        usb_phase = USB_GAP;
        usb_started = now;
        diag_handoff(DIAG_USB_PREVENT, dipo_st.session, dipo_st.status, usb_phase);
        live_open = lent = resuming = 0;
        end_session(CARPLAY_LIVE_ASKING);
        draining_disconnect = 1;
        looked = now - 250;
        continue;
      }
      wanted = 0;
      continue;
    }
    usb_stopping = 0;
    if (dipo_st.owner == OWNER_CAR && decoded_at != since && now - since > 1500) {
owner_lost:
      wanted = 0;
      live_open = lent = resuming = 0;
      end_session(CARPLAY_LIVE_IDLE);
      continue;
    }
    int stalled_decode = ring_frames_in() - given > 20 && now - decoded_at > 3000;
    int first_timeout = carplay_live != CARPLAY_LIVE_ACTIVE && decoded_at == since && now - since > PHONE_START_MS;
    int retry_stream = ring_was_lost() ||
                       (decoded_at != since && !dipo_st.stream && dipo_st.owner == OWNER_PHONE) ||
                       first_timeout || stalled_decode;
    if (retry_stream) {
      if (usb_phase == USB_ADOPTING) {
        wanted = 0;
        continue;
      }
      usb_phase = USB_OFF;
      if (first_timeout || stalled_decode) decoder_fallback_if_stalled();
      if (!dipo_release_display(DIPO_RETRY)) {
        live_open = 0;
        end_session(CARPLAY_LIVE_RESTORE_FAILED);
        continue;
      }
      changed = now;
      carplay_w = 0;
      leave_active(CARPLAY_LIVE_ASKING);
    } else if (playing_undisturbed(now)) wait_for_poll = WAIT_PICTURE;
    continue;

unavailable:
    if (recheck || (polled && !same_identity(&before_poll))) {
      handle_dipo_lost(&ready, &live_open, &lent);
      was_busy = 0;
      covered_at = 0;
      continue;
    }
    carplay_busy = 1;
    resume_picture = carplay_live == CARPLAY_LIVE_ACTIVE;
    if (active) carplay_live = CARPLAY_LIVE_PAUSED;
    recheck = 1;
    goto poll_again;
  }
  return 0;
}

void carplay_start(void)
{
  dipo_init();
  ring_init();
  if (!sys_spawn_thread(carplay_worker, 0, 128 * 1024, 249)) {
    carplay_link = CARPLAY_LINK_CLOSED;
    ending = 2;
  }
}

void carplay_enable(void)
{
  if (ending) return;
#if IPLAYVIEW_GRAPHICS_DIAG
  int can_play = gl_view_can_play();
#else
  int can_play = 1;
#endif
  if (!can_play || !touch_start(&ending, &live_since)) {
    carplay_link = CARPLAY_LINK_CLOSED;
    ending = 1;
  } else __atomic_store_n(&shell_ready, 1, __ATOMIC_RELEASE);
  ring_wake();
}

void carplay_set_wanted(int on)
{
  if (on && (wanted || !in_full || carplay_link <= 0 || carplay_stopping() || ending)) return;
  if (on && carplay_live < 0) carplay_live = CARPLAY_LIVE_IDLE;
  wanted = on;
  factory_until = 0;
  if (!on) {
    camera_back = CAMERA_NONE;
    cluster_wake();
  }
  ring_wake();
}

void carplay_set_layout(int full_view, unsigned layout)
{
  if (full_view || layout == 2 || layout == 3) factory_until = 0;
  if (full_view && !in_full && !active && dipo_pending_echo == SAID_OTHER) dipo_pending_echo = 0;
  if (!full_view) wanted = 0;
  app_layout = layout;
  int leaving = in_full && !full_view;
  in_full = full_view;
  if (leaving) cluster_wake();
  ring_wake();
}

int carplay_can_reset(void)
{
  return carplay_live == CARPLAY_LIVE_RESTORE_FAILED && !active && !draining && !ending &&
         decoder_stopped() == 1 && cluster_released() && dipo_is_alive();
}

int carplay_resetting(void)
{
  return reset_pending != 0;
}

void carplay_reset(void)
{
  if (carplay_can_reset()) {
    reset_pending = 1;
    ring_wake();
  }
}

int carplay_shutdown(void)
{
  if (!ending) {
    wanted = 0;
    ending = 1;
    ring_wake();
  }
  for (u32 t = GetTickCount(); ending != 2 && GetTickCount() - t < 24000; ) Sleep(20);
  return ending == 2 && !dipo_start_unanswered() && carplay_live != CARPLAY_LIVE_RESTORE_FAILED && decoder_stopped() == 1;
}
