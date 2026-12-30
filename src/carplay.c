#include "dipo.h"

volatile int carplay_link;
volatile int carplay_size;
volatile int carplay_busy;
volatile int carplay_live;
volatile int carplay_x, carplay_y, carplay_w, carplay_h;

enum {
  SETTLE_MS = 60000,
  ACTIVE_POLL_MS = 40,
  SEARCH_MS = 2000,
  USB_CONNECT_MS = 12000,
  USB_FIRST_PICTURE_MS = 2000,
  USB_OWNER_LOSS_MS = 3000,
  USB_RECONNECT_MS = 10000,
  USB_BURST_MS = 500,
  USB_SILENCE_MS = 3000,
  USB_SHORT_SILENCE_MS = 1500,
  USB_MIN_CLAIM_MS = 3000,
  USB_RETRY_MIN_MS = 500,
  USB_RETRY_FOUR_MS = 950,
  USB_RETRY_LIMIT_MS = 1250,
  CAM_NONE = 0,
  CAM_ACTIVE = 1,
  CAM_CLEARED = 2,
  CAM_READY = 3,
  CAM_CLEAR_MS = 500,
  CAM_GRANT_MS = 5000
};

static volatile int wanted, in_full, active, ending, draining, reset_pending;
static int shell_ready;
static volatile int cam_state, layout_pending, touch_pending;
static volatile int active_before_sync;
enum {
  USB_WATCH_OFF, USB_WATCH_PROMPT, USB_WATCH_PHONE, USB_WATCH_PICTURE, USB_WATCH_RETRIED, USB_WATCH_HIDDEN,
  USB_WATCH_RELEASED, USB_WATCH_VERIFY, USB_WATCH_RESUME, USB_WATCH_CLAIMED
};
enum {
  USB_HOLD = 40, USB_REPLACEMENT, USB_FULL_CONFIRMED, USB_RESUME_CLAIM, USB_RESUMED, USB_HOLD_END
};
static volatile int usb_watch;
static volatile int usb_layout7_grant;
static volatile u32 usb_phone_at, usb_picture_at, usb_released_at;
static int usb_new_session, retry_size_pending;
static volatile enum { USB_RETRY_UNUSED, USB_RETRY_SENT, USB_RETRY_BOUNCED } usb_retry_state;
static u32 usb_retry_delay;
static volatile int usb_retry_armed, usb_retry_paused;
static dipo_state usb_claim, usb_pin;
static int usb_pin_state;
static volatile int usb_check_pin;
static u32 usb_claim_frame;
static volatile u32 live_since;
static int refused, release_after_loss;
static u32 drain_started, cam_cleared_at, try_started_at;
static wchar_t try_marker_path[300];

static int is_requested(void) { return wanted && in_full && !ending; }
#if IPLAYVIEW_DIAG
static void trace_usb_poll(void)
{
  static dipo_state last;
  static unsigned flags;
  static int seen;
  int watch = usb_watch;
  if (!watch || (watch == USB_WATCH_PROMPT && dipo_st.session <= 1)) {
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

static int defer_usb_claim(void)
{
  return layout_pending && (usb_watch == USB_WATCH_PHONE || usb_watch >= USB_WATCH_RELEASED) &&
         !dipo_taken && !dipo_release_pending;
}

static int allow_display_claim(void)
{
  return is_requested() && !defer_usb_claim() && (!usb_check_pin || carplay_usb_pin_valid());
}

enum { USB_RETRY_CHANGED = 1, USB_RETRY_EXPIRED, USB_RETRY_UNSAFE, USB_RETRY_PAUSED, USB_RETRY_RIVAL };

static void skip_usb_retry(int reason)
{
  if (__sync_bool_compare_and_swap(&usb_retry_armed, 1, 0))
    diag_handoff(DIAG_USB_RETRY_SKIP, GetTickCount() - usb_released_at, dipo_st.session, reason);
}

int carplay_is_connecting(void)
{
  return is_requested() && !layout_pending && !draining && !carplay_busy && carplay_link > 0 &&
         (carplay_live == CARPLAY_LIVE_IDLE || carplay_live == CARPLAY_LIVE_ASKING);
}
int carplay_is_showing(void) { return is_requested() && !draining && !carplay_busy && !touch_pending && carplay_live == CARPLAY_LIVE_ACTIVE; }
int carplay_requested(void) { return wanted; }
int carplay_stopping(void) { return draining || (active && !wanted); }
void carplay_set_layout_pending(int pending)
{
  layout_pending = pending;
  if (pending) {
    skip_usb_retry(USB_RETRY_PAUSED);
    if (usb_watch == USB_WATCH_RETRIED && carplay_live == CARPLAY_LIVE_ASKING) {
      ring_set_all_policy();
      usb_retry_paused = 1;
    }
  } else ring_wake();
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

static void update_camera(u32 now, int was_showing)
{
  if (carplay_link != CARPLAY_LINK_PHONE || !dipo_st.screen || !dipo_st.input ||
      dipo_st.input != dipo_owned_input || dipo_pending_echo || decoder_failed) {
    cam_state = CAM_NONE;
  } else if (dipo_st.status == SAID_CAMERA) {
    if (cam_state || (dipo_taken && (active_before_sync || was_showing))) cam_state = CAM_ACTIVE;
  } else if (cam_state && dipo_st.status == SAID_CARPLAY) {
    if (cam_state == CAM_ACTIVE) {
      cam_cleared_at = now;
      cam_state = CAM_CLEARED;
    }
    if (now - cam_cleared_at >= CAM_GRANT_MS) cam_state = CAM_NONE;
    else if (now - cam_cleared_at >= CAM_CLEAR_MS) cam_state = CAM_READY;
  } else {
    cam_state = CAM_NONE;
  }
  active_before_sync = 0;
}

int carplay_camera_return_ready(void)
{
  if (cam_state != CAM_READY || in_full || layout_pending || !wanted || !active || ending || draining || carplay_busy) return 0;
  u32 sess = dipo_u32(DIPO_SESSION);
  return (sess == 3 || sess == 4) && dipo_u32(DIPO_STATUS) == SAID_CARPLAY;
}

static int same_identity(const dipo_state *before)
{
  return before->client == dipo_st.client && before->settings == dipo_st.settings && before->told == dipo_st.told &&
         before->session == dipo_st.session && before->screen == dipo_st.screen && before->input == dipo_st.input;
}

int carplay_usb_pin_request(int urgent)
{
  __atomic_store_n(&usb_pin_state, 0, __ATOMIC_RELEASE);
  if (!urgent) return 1;
  usb_pin = usb_watch == USB_WATCH_HIDDEN && usb_retry_state != USB_RETRY_UNUSED ? usb_claim : dipo_st;
  if (!usb_pin.client || !usb_pin.input || !usb_pin.screen || !dipo_identity_matches(&usb_pin)) return 0;
  __atomic_store_n(&usb_pin_state, 1, __ATOMIC_RELEASE);
  return 1;
}

int carplay_usb_pin_valid(void)
{
  return __atomic_load_n(&usb_pin_state, __ATOMIC_ACQUIRE) == 1 && dipo_identity_matches(&usb_pin);
}

static int note_usb_owner_loss(u32 now, u32 decoded_at, u32 claim_ms)
{
  if (usb_watch != USB_WATCH_PICTURE || dipo_st.owner != OWNER_CAR || !is_requested() ||
      carplay_link != CARPLAY_LINK_PHONE || dipo_st.status != SAID_OTHER ||
      now - usb_phone_at >= USB_CONNECT_MS || decoded_at - usb_picture_at >= USB_FIRST_PICTURE_MS) return 0;
  usb_released_at = now;
  usb_new_session = 0;
  usb_retry_state = USB_RETRY_UNUSED;
  u32 frames = decoder_frames - usb_claim_frame;
  usb_retry_delay = frames == 4 ? USB_RETRY_FOUR_MS : USB_RETRY_MIN_MS;
  u32 silence = now - decoded_at;
  int stalled = silence >= USB_SILENCE_MS ||
                (frames == 4 && silence >= USB_SHORT_SILENCE_MS && claim_ms >= USB_MIN_CLAIM_MS);
  usb_retry_armed = !layout_pending && !carplay_busy && dipo_taken && dipo_release_pending &&
                    usb_claim.owner == OWNER_CAR && usb_claim.status == SAID_OTHER && !usb_claim.stream &&
                    dipo_st.session == 4 && same_identity(&usb_claim) &&
                    carplay_w == FULL_W && carplay_h == FULL_H && frames >= 3 && frames <= 5 &&
                    ring_frames_in() == frames && decoded_at - usb_picture_at <= USB_BURST_MS && stalled;
  if (!__sync_bool_compare_and_swap(&usb_watch, USB_WATCH_PICTURE, USB_WATCH_RELEASED)) return 0;
  diag_handoff(USB_HOLD, dipo_st.session, dipo_st.status, dipo_st.stream);
  diag_handoff(DIAG_USB_BURST, frames, silence, usb_retry_armed);
  return 1;
}

int carplay_usb_reconnecting(void)
{
  return usb_watch >= USB_WATCH_RELEASED && is_requested();
}

int carplay_usb_verify_pending(void)
{
  return usb_watch == USB_WATCH_VERIFY && is_requested() && !layout_pending && !carplay_busy;
}

void carplay_usb_confirm_full(void)
{
  if (carplay_usb_verify_pending() && __sync_bool_compare_and_swap(&usb_watch, USB_WATCH_VERIFY, USB_WATCH_RESUME)) {
    diag_handoff(USB_FULL_CONFIRMED, GetTickCount() - usb_released_at, 4, 0);
    ring_wake();
  }
}

static void cancel_usb_hold(int reason)
{
  diag_handoff(USB_HOLD_END, GetTickCount() - usb_released_at, dipo_st.session, reason);
  usb_retry_armed = 0;
  usb_watch = USB_WATCH_OFF;
  wanted = 0;
}

void carplay_usb_cancel_hidden(unsigned reason)
{
  if (__sync_bool_compare_and_swap(&usb_watch, USB_WATCH_HIDDEN, USB_WATCH_OFF))
    diag_handoff(USB_HOLD_END, GetTickCount() - usb_released_at, dipo_st.session, reason);
}

static int usb_replacement(u32 now)
{
  if (now - usb_released_at >= USB_RECONNECT_MS) return -USB_EXPIRED;
  if (carplay_busy) return -USB_BUSY;
  if (dipo_st.session <= 1) return -USB_DISCONNECTED;
  if (dipo_st.session > 4) return -USB_UNAVAILABLE;
  if (usb_retry_state != USB_RETRY_UNUSED && !same_identity(&usb_claim)) return -USB_STALE;
  if ((dipo_st.status != SAID_OTHER && dipo_st.status != SAID_CARPLAY) ||
      (dipo_st.owner != OWNER_CAR && dipo_st.owner != OWNER_PHONE)) return -USB_PROTECTED;
  if (usb_retry_armed) {
    if (dipo_st.stream || dipo_st.owner != OWNER_CAR || dipo_st.status != SAID_OTHER || !same_identity(&usb_claim))
      skip_usb_retry(USB_RETRY_CHANGED);
    else if (layout_pending || !gl_view_context_ready()) skip_usb_retry(USB_RETRY_PAUSED);
    else if (now - usb_released_at >= USB_RETRY_LIMIT_MS) skip_usb_retry(USB_RETRY_EXPIRED);
  }
  if (usb_layout7_grant) {
    if (dipo_st.session < 3 || !dipo_st.screen || !dipo_st.input || dipo_st.owner != OWNER_PHONE ||
        (!dipo_st.stream && usb_layout7_grant == USB_RETURN_NATIVE)) return -USB_NATIVE_LOST;
    return !!dipo_st.stream;
  }
  if (dipo_st.session == 2) {
    usb_new_session = 1;
    return 0;
  }
  if (!dipo_st.screen || !dipo_st.input) return -USB_UNAVAILABLE;
  if (dipo_st.stream) return dipo_st.owner == OWNER_PHONE;
  if (dipo_st.owner != OWNER_CAR || dipo_st.status != SAID_OTHER) return 0;
  return usb_new_session || (usb_retry_armed && now - usb_released_at >= usb_retry_delay);
}

static int allow_usb_retry(void)
{
  return usb_retry_armed && usb_watch == USB_WATCH_RESUME && is_requested() &&
         !layout_pending && !draining && !carplay_busy && gl_view_context_ready() &&
         GetTickCount() - usb_released_at < USB_RETRY_LIMIT_MS;
}

static int resume_usb_display(int retry)
{
  if (usb_replacement(GetTickCount()) != 1 || !gl_view_context_ready()) return 0;
  if (!retry) return dipo_resume_display(allow_display_claim, 0);
  if (!allow_usb_retry() || !dipo_retry_available()) {
    skip_usb_retry(USB_RETRY_UNSAFE);
    return 0;
  }
  diag_handoff(DIAG_USB_RETRY, GetTickCount() - usb_released_at, dipo_st.session, dipo_st.stream);
  usb_retry_state = USB_RETRY_SENT;
  int claim = dipo_resume_display(allow_usb_retry, 1);
#if IPLAYVIEW_DIAG
  unsigned reason = claim == 1 ? 0 : claim == 0 ? 1 : claim == DIPO_CLAIM_RIVAL ? 2 : 3;
  diag_handoff(DIAG_USB_RETRY_RESULT, GetTickCount() - usb_released_at, claim == 1, reason);
#endif
  usb_retry_armed = 0;
  return claim;
}

int carplay_usb_release_pending(void)
{
  return in_full && usb_watch >= USB_WATCH_RETRIED && GetTickCount() - usb_released_at < USB_OWNER_LOSS_MS;
}

static int usb_screen_owner(void)
{
  u32 screen, owner;
  if (!dipo_read(DIPO_SCREEN, &screen, 4) || !screen || screen != dipo_st.screen ||
      !dipo_read(screen + 0x1C, &owner, 4)) return -USB_READ_FAILED;
  return owner == OWNER_PHONE || owner == OWNER_CAR ? (int)owner : -USB_PROTECTED;
}

int carplay_usb_return_state(unsigned layout, int *native_page)
{
  int watch = usb_watch;
  if (in_full && usb_layout7_grant) return -USB_STALE;
  if (in_full && (!wanted || (watch >= USB_WATCH_RETRIED && layout != 7))) return -USB_NO_REQUEST;
  if (ending || carplay_link <= 0 || carplay_live < 0) return -USB_UNAVAILABLE;
  if (carplay_busy) return -USB_BUSY;
  if (!watch) return -USB_NOT_ARMED;
  if (watch == USB_WATCH_HIDDEN && usb_retry_state != USB_RETRY_UNUSED && !dipo_identity_matches(&usb_claim))
    return -USB_STALE;
  if (in_full && watch >= USB_WATCH_RETRIED && GetTickCount() - usb_released_at >= USB_OWNER_LOSS_MS)
    return -USB_EXPIRED;
  if (in_full && watch == USB_WATCH_PHONE && GetTickCount() - usb_phone_at >= USB_CONNECT_MS) return -USB_EXPIRED;
  if (in_full && watch == USB_WATCH_PICTURE && GetTickCount() - usb_picture_at >= USB_FIRST_PICTURE_MS)
    return -USB_ESTABLISHED;
  u32 session, status;
  if (!dipo_read(DIPO_SESSION, &session, 4) || !dipo_read(DIPO_STATUS, &status, 4)) return -USB_READ_FAILED;
  if (!dipo_status_available(status)) return -USB_PROTECTED;
  if (session > 4) return -USB_UNAVAILABLE;
  if (session <= 1) return layout == 2 && watch == USB_WATCH_PROMPT ? USB_RETURN_WAITING : -USB_DISCONNECTED;
  if (native_page) *native_page = status == SAID_CARPLAY;
  if (layout == 7) {
    int owner = usb_screen_owner();
    if (owner < 0) return owner;
    if (owner == OWNER_CAR) return USB_RETURN_CONNECTING;
  }
  if (in_full && watch == USB_WATCH_PICTURE && layout != 7) return USB_RETURN_EARLY_LIVE;
  if (session < 3 || status != SAID_CARPLAY) return USB_RETURN_CONNECTING;
  u8 stream;
  if (!dipo_read(DIPO_STREAM, &stream, 1)) return -USB_READ_FAILED;
  return stream ? USB_RETURN_NATIVE : USB_RETURN_PAGE;
}

int carplay_usb_grant_valid(int stream_required, int require_phone_owner)
{
  if (!usb_watch || ending || carplay_busy || carplay_link != CARPLAY_LINK_PHONE || carplay_live < 0) return 0;
  int held = usb_watch == USB_WATCH_HIDDEN;
  if (held && usb_retry_state != USB_RETRY_UNUSED && !dipo_identity_matches(&usb_claim)) return 0;
  if (held && (!require_phone_owner || GetTickCount() - usb_released_at >= USB_RECONNECT_MS)) return 0;
  if (require_phone_owner && usb_screen_owner() != OWNER_PHONE) return 0;
  u32 session = dipo_u32(DIPO_SESSION);
  if (session != 3 && session != 4) return 0;
  u32 status = dipo_u32(DIPO_STATUS);
  if (!dipo_status_available(status) || (held && status == SAID_MEDIA)) return 0;
  u8 stream;
  return !stream_required || (!held && status != SAID_CARPLAY) || (dipo_read(DIPO_STREAM, &stream, 1) && stream);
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
  active_before_sync = 0;
  drain_started = GetTickCount();
  leave_active(CARPLAY_LIVE_IDLE);
  decoder_stop();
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

static void retire_usb_retry(u32 now)
{
  ring_yield_release();
  diag_handoff(DIAG_USB_RETRY_BOUNCE, now - usb_released_at, dipo_st.owner, dipo_st.stream);
  usb_retry_state = USB_RETRY_BOUNCED;
  retry_size_pending = dipo_resized;
  __sync_bool_compare_and_swap(&usb_watch, USB_WATCH_RETRIED, USB_WATCH_RELEASED);
}

static void settle_retry_size(int leaving)
{
  int same = same_identity(&usb_claim);
  if (!leaving && same && !dipo_st.stream) {
    if (!carplay_is_connecting() || !dipo_retry_available()) return;
    int result = dipo_restore_retry_size();
    if (result == DIPO_SIZE_RETRY) return;
    if (result) {
      diag_restore_issue(RESTORE_SIZE);
      mark_restore_failed();
    }
  } else if (!same || !dipo_st.stream || dipo_st.owner != OWNER_PHONE) {
    diag_restore_issue(RESTORE_SIZE);
  }
  retry_size_pending = dipo_resized = carplay_size = 0;
}

static void release_request(int ready, int *rival)
{
  cam_state = CAM_NONE;
  ring_set_all_policy();
  if (ready && !dipo_clear_connect_mark()) {
    diag_restore_issue(RESTORE_CONNECT_MARK);
    mark_restore_failed();
  }
  if (retry_size_pending) settle_retry_size(1);
  if (dipo_resized && (!ready || !restore_sizes(rival))) {
    diag_restore_issue(RESTORE_SIZE);
    mark_restore_failed();
  } else carplay_size = 0;
  dipo_resized = 0;
}

static void handle_dipo_lost(int *ready, int *live_open, int *lent, int *displaced)
{
  usb_watch = USB_WATCH_OFF;
  int used_ipc = ring_is_open() || dipo_ipc_used();
  int uncertain = dipo_reset_after_loss(active);
  retry_size_pending = 0;
  if (uncertain) diag_restore_issue(RESTORE_DIPO_LOST);
  wanted = 0;
  *ready = 0;
  active = 0;
  *lent = 0;
  cam_state = CAM_NONE;
  *displaced = 0;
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

static int can_pump_popup(int live_open, int away)
{
  return live_open && !away && !dipo_pending_echo && !decoder_failed &&
         carplay_link == CARPLAY_LINK_PHONE &&
         dipo_st.status == SAID_POPUP && dipo_st.stream &&
         dipo_st.owner == OWNER_PHONE && dipo_st.screen &&
         dipo_st.input && dipo_st.input == dipo_owned_input;
}

static int restore_interrupted_owner(u32 owner)
{
  u32 screen = dipo_st.screen, menu, current, input, active_screen;
  if (!dipo_read(DIPO_SCREEN, &active_screen, 4)) return 0;
  if (active_screen != screen) return 1;
  if (!dipo_read(screen + 0x1C, &current, 4)) return 0;
  if (current != OWNER_PHONE) return 1;
  if (!dipo_read(screen + 0x58, &menu, 4) && !dipo_read(screen + 0x58, &menu, 4) &&
      !dipo_read(DIPO_STATUS, &menu, 4)) return 0;
  if (menu == SAID_CALL || menu == SAID_CAMERA) owner = OWNER_CALL;
  else if (menu == SAID_MEDIA || menu == SAID_OTHER || menu == SAID_OFF) owner = OWNER_CAR;
  if (!dipo_read(DIPO_SCREEN, &active_screen, 4)) return 0;
  if (active_screen != screen) return 1;
  if (!dipo_read(DIPO_INPUT, &input, 4)) return 0;
  if (input != dipo_st.input) return 1;
  if (!dipo_read(screen + 0x1C, &current, 4)) return 0;
  if (current != OWNER_PHONE) return 1;
  return dipo_write_u32(screen + 0x1C, owner) &&
         dipo_read(screen + 0x1C, &current, 4) && current == owner;
}

static int rival_at_transition(u32 now, u32 *searched)
{
  if (*searched == now) return 0;
  *searched = now;
  return dipo_rival_running();
}

static int can_reclaim_display(void)
{
  u32 owner = 0;
  return (dipo_st.owner == OWNER_CAR || dipo_st.owner == OWNER_LENT || dipo_st.owner == OWNER_CALL) &&
         dipo_st.screen && dipo_st.input &&
         dipo_u32(DIPO_SCREEN) == dipo_st.screen &&
         dipo_read(dipo_st.screen + 0x1C, &owner, 4) && owner == dipo_st.owner &&
         dipo_u32(DIPO_INPUT) == dipo_st.input && dipo_u32(dipo_st.input + 0x38) == 1 &&
         is_requested() && dipo_u32(DIPO_STATUS) == SAID_CARPLAY;
}

static int reclaim_display(void)
{
  u32 owner = dipo_st.owner;
  if (!can_reclaim_display() || !dipo_write_u32(dipo_st.screen + 0x1C, OWNER_PHONE)) return 0;
  if (dipo_u32(DIPO_SCREEN) != dipo_st.screen || dipo_u32(DIPO_STATUS) != SAID_CARPLAY ||
      dipo_u32(dipo_st.screen + 0x1C) != OWNER_PHONE) {
    if (!restore_interrupted_owner(owner)) {
      diag_restore_issue(RESTORE_RECLAIM);
      mark_restore_failed();
    }
    carplay_busy = 1;
    return 0;
  }
  dipo_st.owner = OWNER_PHONE;
  return 1;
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
  return 1;
}

static DWORD worker_wait_ms(int ready, int wait_for_poll, u32 looked)
{
  if (draining || reset_pending) return 10;
  if (!ready || (!active && !wanted)) return 100;
  if (!wait_for_poll || !wanted || ending || dipo_st.stream) return 4;
  u32 elapsed = GetTickCount() - looked;
  return elapsed < ACTIVE_POLL_MS ? ACTIVE_POLL_MS - elapsed : 0;
}

static void worker_wait(int ready, int wait_for_poll, u32 looked, int resume_picture)
{
  if (resume_picture && carplay_live != CARPLAY_LIVE_ACTIVE) cluster_wake();
  ring_wait(worker_wait_ms(ready, wait_for_poll, looked));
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
  u32 resume_retry = 0;
  int rival = 0, draining_disconnect = 0, retry_streaming = 0;
  int ready = 0, live_open = 0, lent = 0, displaced = 0, was_busy = 0, resuming = 0;
  (void)unused;
  sys_touch_stack(8);
  if (!wait_for_shell()) return 0;
  for (int wait_for_poll = 0, resume_picture = 0;; worker_wait(ready, wait_for_poll, looked, resume_picture)) {
    resume_picture = 0;
    wait_for_poll = 0;
    u32 now = GetTickCount();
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
      if (live_open && usb_watch == USB_WATCH_HIDDEN && usb_retry_state == USB_RETRY_SENT &&
          decoded_at == since && dipo_poll(refused, 0) && same_identity(&usb_claim) && dipo_retire_retry())
        retire_usb_retry(now);
#if IPLAYVIEW_DIAG
      if (usb_watch == USB_WATCH_HIDDEN && usb_retry_state == USB_RETRY_BOUNCED) {
        ring_track_release();
        ring_log_release(2);
      }
#endif
      if (live_open) {
        live_open = 0;
        if (usb_watch == USB_WATCH_HIDDEN) ring_track_release();
        end_session(carplay_live == CARPLAY_LIVE_RESTORE_FAILED ? CARPLAY_LIVE_RESTORE_FAILED : CARPLAY_LIVE_IDLE);
      }
      if (carplay_live > 0) carplay_live = CARPLAY_LIVE_IDLE;
      lent = displaced = was_busy = resuming = 0;
      covered_at = 0;
      release_request(ready, &rival);
      active = 0;
      if (!draining) diag_flush();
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
      dipo_close();
      dipo_release_owner();
      ending = 2;
      return 0;
    }
    if (rival) {
      if (draining) continue;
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
      looked = now - 250;
    }
    dipo_state before_poll;
    int recheck = 0, polled, away;
poll_again:
    polled = 0;
    away = active && !in_full;
    if (recheck || away != displaced || (active && dipo_ipc_news(now)) || now - looked >= ((active || !ready) ? ACTIVE_POLL_MS : 250u)) {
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
        if (!ready) handle_dipo_lost(&ready, &live_open, &lent, &displaced);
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
observed:
#if IPLAYVIEW_DIAG
    if (polled) trace_usb_poll();
#endif
    if (polled && __atomic_load_n(&usb_pin_state, __ATOMIC_ACQUIRE) == 1 && !same_identity(&usb_pin))
      __sync_bool_compare_and_swap(&usb_pin_state, 1, -1);
    if (usb_check_pin && is_requested() && __atomic_load_n(&usb_pin_state, __ATOMIC_ACQUIRE) != 1) {
      cancel_usb_hold(USB_STALE);
      continue;
    }
    if (retry_size_pending && polled) settle_retry_size(0);
    if (usb_watch == USB_WATCH_RETRIED && is_requested()) {
      if (carplay_busy || !same_identity(&usb_claim) ||
          (dipo_st.owner != OWNER_PHONE && dipo_st.owner != OWNER_CAR) ||
          (dipo_st.status != SAID_OTHER && dipo_st.status != SAID_CARPLAY)) {
        cancel_usb_hold(USB_NATIVE_LOST);
        continue;
      }
      if (polled) {
        if (dipo_st.owner == OWNER_CAR && !dipo_st.stream && !retry_streaming && decoded_at == since) {
          if (!dipo_retire_retry()) cancel_usb_hold(USB_NATIVE_LOST);
          else {
            retire_usb_retry(now);
            live_open = 0;
            end_session(CARPLAY_LIVE_IDLE);
            looked = now - 250;
          }
          continue;
        }
        if (retry_streaming && !dipo_st.stream) ring_capture_release(0);
        else if (usb_retry_paused && decoded_at == since) ring_yield_release();
        else ring_track_release();
        retry_streaming = dipo_st.stream;
      }
      if (dipo_st.owner != OWNER_PHONE || dipo_st.status != SAID_OTHER || !dipo_st.stream) {
        if (now - usb_released_at >= USB_OWNER_LOSS_MS) cancel_usb_hold(USB_EXPIRED);
        else {
          leave_active(CARPLAY_LIVE_ASKING);
          wait_for_poll = 1;
        }
        continue;
      }
      if (decoded_at == since && now - usb_released_at >= USB_RECONNECT_MS) {
        cancel_usb_hold(USB_EXPIRED);
        continue;
      }
      if (decoded_at == since && layout_pending) {
        wait_for_poll = 1;
        continue;
      }
      if (decoded_at == since && usb_retry_paused) {
        usb_retry_paused = 0;
        if (!ring_open_replacement()) {
          cancel_usb_hold(USB_NATIVE_LOST);
          continue;
        }
      }
      if (decoded_at != since && now - usb_released_at >= USB_OWNER_LOSS_MS)
        __sync_bool_compare_and_swap(&usb_watch, USB_WATCH_RETRIED, USB_WATCH_OFF);
    }
    int bounced = usb_retry_state == USB_RETRY_BOUNCED && carplay_usb_reconnecting();
    if (carplay_usb_reconnecting()) {
      if (usb_layout7_grant && !active) {
        if (now - usb_released_at >= USB_RECONNECT_MS) cancel_usb_hold(USB_EXPIRED);
        wait_for_poll = 1;
        continue;
      }
      int replacement = usb_replacement(now);
      if (bounced && usb_watch == USB_WATCH_CLAIMED && layout_pending && replacement == 1) {
        ring_track_release();
        wait_for_poll = 1;
        continue;
      }
      if (replacement < 0 ||
          (usb_watch == USB_WATCH_CLAIMED && polled &&
           (dipo_st.owner != OWNER_PHONE || dipo_st.status != dipo_prev_status || dipo_st.session < 3 || !dipo_borrow_valid()))) {
        cancel_usb_hold(replacement < 0 ? -replacement : USB_NATIVE_LOST);
        continue;
      }
      if (usb_watch != USB_WATCH_CLAIMED) {
        ring_track_release();
        if (!replacement) {
          __sync_bool_compare_and_swap(&usb_watch, USB_WATCH_VERIFY, USB_WATCH_RELEASED);
          __sync_bool_compare_and_swap(&usb_watch, USB_WATCH_RESUME, USB_WATCH_RELEASED);
          wait_for_poll = 1;
          continue;
        }
        if (!draining && !layout_pending && gl_view_context_ready() &&
            __sync_bool_compare_and_swap(&usb_watch, USB_WATCH_RELEASED, USB_WATCH_VERIFY))
          diag_handoff(USB_REPLACEMENT, dipo_st.session, dipo_st.status, dipo_st.stream);
        if (usb_watch != USB_WATCH_RESUME || draining || layout_pending || !gl_view_context_ready()) {
          wait_for_poll = 1;
          continue;
        }
        if (!polled) {
          looked = now - 250;
          continue;
        }
        if (!dipo_st.stream && !usb_new_session) {
          if (rival_at_transition(now, &searched)) {
            skip_usb_retry(USB_RETRY_RIVAL);
            rival = 1;
            wanted = 0;
            continue;
          }
          if (!allow_usb_retry() || !dipo_retry_available()) {
            skip_usb_retry(USB_RETRY_UNSAFE);
            __sync_bool_compare_and_swap(&usb_watch, USB_WATCH_RESUME, USB_WATCH_RELEASED);
            continue;
          }
        }
      }
    }
    if (polled) {
      int watch = usb_watch;
      if (watch == USB_WATCH_HIDDEN) ring_track_release();
      if (watch != USB_WATCH_RESUME && live_open) ring_on_poll(active, dipo_st.stream);
      if (carplay_busy || (watch != USB_WATCH_PROMPT && (!in_full || !wanted) && dipo_st.session <= 1))
        usb_watch = USB_WATCH_OFF;
      else if (watch == USB_WATCH_PROMPT && dipo_st.session >= 2) {
        usb_phone_at = now;
        __sync_bool_compare_and_swap(&usb_watch, USB_WATCH_PROMPT, USB_WATCH_PHONE);
      }
      if (active && gl_view_context_ready() && !dipo_track_connect(now, usb_watch == USB_WATCH_PHONE)) {
        diag_restore_issue(RESTORE_CONNECT_MARK);
        mark_restore_failed();
      }
    }
    if (!ready || !active || !wanted || ending || draining) continue;
    if (polled && (live_open || cam_state)) update_camera(now, resume_picture || carplay_live == CARPLAY_LIVE_ACTIVE);
    if (away && (!cam_state || (!displaced && cam_state == CAM_ACTIVE && !dipo_display_released()))) {
      wanted = 0;
      continue;
    }
    if (displaced && !away && !carplay_busy) cam_state = CAM_NONE;
    displaced = away;
    if (carplay_busy) {
      covered_at = now ? now : 1u;
      decoder_set_cover_ts(covered_at);
      if (live_open) ring_mark_covered(covered_at);
      was_busy = 1;
    } else if (was_busy) {
      was_busy = 0;
      if (live_open && covered_at) ring_mark_covered(covered_at);
    }
    if (carplay_busy || away || (lent && layout_pending)) {
      resume_retry = 0;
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
               ((!carplay_busy && dipo_st.status == SAID_CARPLAY) || can_pump_popup(live_open, away))) {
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
    int wait_picture = bounced || (usb_layout7_grant && usb_check_pin);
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
    if (usb_watch == USB_WATCH_RESUME && !dipo_st.stream && !dipo_connect_ready(now)) {
      wait_for_poll = 1;
      continue;
    }
    if (polled && !wait_picture) {
      int retry = usb_watch == USB_WATCH_RESUME && !dipo_st.stream && !usb_new_session;
      if (retry && !allow_usb_retry()) continue;
      int sz = dipo_apply_sizes(1, is_requested(), recheck || retry || usb_check_pin);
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
      if (dipo_st.session <= 1 && sz == 2) usb_watch = USB_WATCH_PROMPT;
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
    if (defer_usb_claim()) {
      wait_for_poll = 1;
      continue;
    }
    if (!live_open && usb_watch != USB_WATCH_RESUME &&
        ((!polled && usb_watch == USB_WATCH_PHONE) || !dipo_connect_ready(now))) {
      carplay_live = CARPLAY_LIVE_ASKING;
      wait_for_poll = 1;
      continue;
    }
    if (!live_open) {
      tries = 0;
      changed = now - 1000;
      dipo_taken = 0;
      leave_active(CARPLAY_LIVE_ASKING);
      diag_handoff(DIAG_SESSION_OPEN, dipo_st.session, dipo_st.status, dipo_st.stream);
      diag_session_begin();
      if (!(usb_watch == USB_WATCH_RESUME && dipo_st.stream ? ring_open_replacement() : ring_open())) {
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
    int reclaim = resume_due && (!resume_retry || (int)(now - resume_retry) >= 0) && can_reclaim_display();
    int stream_ready = resume_due && dipo_st.stream && !ring_needs_sps() && !ring_was_lost();
    int due = usb_watch == USB_WATCH_RESUME ||
              ((dipo_st.status == SAID_MEDIA || dipo_st.status == SAID_OTHER)
                  ? (now - changed > 500)
                  : (dipo_st.status == SAID_CARPLAY && now - changed > 3000));
    if (!dipo_taken && (due || reclaim || (stream_ready && dipo_st.owner == OWNER_PHONE)) && rival_at_transition(now, &searched)) {
      rival = 1;
      wanted = 0;
      continue;
    }
    if (reclaim && !reclaim_display()) resume_retry = now + 250;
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
      int replacement = usb_watch == USB_WATCH_RESUME;
      if (!replacement && dipo_st.status == SAID_CARPLAY && dipo_st.stream) {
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
      if (replacement) diag_handoff(USB_RESUME_CLAIM, dipo_st.session, dipo_st.status, dipo_st.stream);
      else if (tries < 3) diag_handoff(DIAG_DISPLAY_CLAIM, dipo_st.owner, dipo_st.status, dipo_st.stream);
      if (!allow_display_claim()) continue;
      int retry = replacement && !dipo_st.stream && !usb_new_session;
      if (retry) {
        ring_capture_release(1);
        retry_streaming = 0;
        usb_retry_paused = 0;
      }
      int claim = replacement ? resume_usb_display(retry) :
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
        if (retry && !dipo_taken && !dipo_release_pending) {
          live_open = 0;
          end_session(CARPLAY_LIVE_IDLE);
          release_request(ready, &rival);
          __sync_bool_compare_and_swap(&usb_watch, USB_WATCH_RESUME, USB_WATCH_RELEASED);
          looked = now - 250;
          continue;
        }
        if (usb_watch == USB_WATCH_RESUME) {
          cancel_usb_hold(USB_NATIVE_LOST);
          continue;
        }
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
      if (replacement) {
        __sync_bool_compare_and_swap(&usb_watch, USB_WATCH_RESUME, retry ? USB_WATCH_RETRIED : USB_WATCH_CLAIMED);
        if (retry) looked = now - 250;
        if (retry && layout_pending) {
          ring_set_all_policy();
          usb_retry_paused = 1;
        } else ring_on_poll(1, dipo_st.stream);
      } else if (usb_watch == USB_WATCH_PHONE) {
        usb_claim = dipo_st;
        usb_claim_frame = decoder_frames;
      }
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
    if (polled) active_before_sync = dipo_taken && carplay_live == CARPLAY_LIVE_ACTIVE;
    ring_pump(now);
    if (!dipo_taken || !is_requested()) continue;
    u32 seq, ts;
    int have_picture = (resume_picture || resuming || decoder_frames != decoded) && decoder_latest_frame(&seq, &ts);
    int fresh = have_picture && (resuming && ts ? (int)(ts - covered_at) > 0 : seq != decoded);
    if (gl_view_context_ready() && carplay_w && ((polled && !wait_picture) ||
        (fresh && carplay_live != CARPLAY_LIVE_ACTIVE))) {
      if (bounced && layout_pending) continue;
      if (usb_check_pin && !carplay_usb_pin_valid()) {
        cancel_usb_hold(USB_STALE);
        continue;
      }
      int synced = sync_touch_and_size(now, &looked, recheck || usb_check_pin || bounced);
      if (synced == DIPO_COVERED) goto observed;
      if (synced == DIPO_UNAVAILABLE) goto unavailable;
      if (!synced) continue;
      active_before_sync = 0;
      if (resume_picture && have_picture && dipo_st.stream && !ring_needs_sps() && !ring_was_lost() && !decoder_failed)
        carplay_live = CARPLAY_LIVE_ACTIVE;
    }
    if (fresh && carplay_w && !ring_needs_sps() && (!(usb_check_pin || bounced) || gl_view_context_ready())) {
      if (!dipo_confirm_start()) {
        cancel_usb_hold(USB_NATIVE_LOST);
        continue;
      }
      if (usb_check_pin) {
        usb_check_pin = 0;
        __atomic_store_n(&usb_pin_state, 0, __ATOMIC_RELEASE);
      }
      resuming = 0;
      decoded = seq;
      decoded_at = now;
      given = ring_frames_in();
      decoder_watch_output();
      if (carplay_live != CARPLAY_LIVE_ACTIVE) {
        if (usb_watch == USB_WATCH_CLAIMED || usb_watch == USB_WATCH_RETRIED) {
          diag_handoff(USB_RESUMED, now - usb_released_at, carplay_h, 0);
          __sync_bool_compare_and_swap(&usb_watch, USB_WATCH_CLAIMED, USB_WATCH_OFF);
        } else if (usb_watch == USB_WATCH_PHONE || usb_watch == USB_WATCH_PROMPT) {
          usb_picture_at = now;
          usb_watch = USB_WATCH_PICTURE;
        }
        live_since = now;
        covered_at = 0;
        decoder_set_cover_ts(0);
      }
      cam_state = CAM_NONE;
      carplay_live = CARPLAY_LIVE_ACTIVE;
      if (now - since > 5000) tries = 0;
    }
    if (decoder_failed) {
      wanted = 0;
      live_open = 0;
      end_session(CARPLAY_LIVE_NO_DECODER);
      continue;
    }
    if (dipo_st.owner == OWNER_CAR && decoded_at != since && now - since > 1500) {
owner_lost:
      if (!note_usb_owner_loss(now, decoded_at, now - since)) wanted = 0;
      live_open = lent = resuming = 0;
      end_session(CARPLAY_LIVE_IDLE);
      if (carplay_usb_reconnecting()) {
        ring_capture_release(0);
        draining_disconnect = 1;
        release_request(ready, &rival);
        looked = now - 250;
      }
      continue;
    }
    int stalled_decode = ring_frames_in() - given > 20 && now - decoded_at > 3000;
    int first_timeout = decoded_at == since && now - since > PHONE_START_MS;
    int retry_stream = ring_was_lost() ||
                       (decoded_at != since && !dipo_st.stream && dipo_st.owner == OWNER_PHONE) ||
                       first_timeout || stalled_decode;
    if (retry_stream) {
      if (usb_watch == USB_WATCH_CLAIMED || usb_watch == USB_WATCH_RETRIED) {
        cancel_usb_hold(USB_NATIVE_LOST);
        continue;
      }
      if (first_timeout || stalled_decode) decoder_fallback_if_stalled();
      if (!dipo_release_display(DIPO_RETRY)) {
        live_open = 0;
        end_session(CARPLAY_LIVE_RESTORE_FAILED);
        continue;
      }
      changed = now;
      carplay_w = 0;
      leave_active(CARPLAY_LIVE_ASKING);
    }
    continue;

unavailable:
    if (recheck || (polled && !same_identity(&before_poll))) {
      handle_dipo_lost(&ready, &live_open, &lent, &displaced);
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

void carplay_set_wanted(int on, int usb_grant)
{
  if (on && (wanted || !in_full || carplay_link <= 0 || carplay_stopping() || ending)) return;
  if (usb_grant && (!usb_watch || carplay_busy || carplay_live < 0 || carplay_link != CARPLAY_LINK_PHONE)) return;
  if (on && carplay_live < 0) carplay_live = CARPLAY_LIVE_IDLE;
  if (!on && carplay_usb_reconnecting()) cancel_usb_hold(USB_CANCELLED);
  usb_check_pin = usb_grant && __atomic_load_n(&usb_pin_state, __ATOMIC_ACQUIRE);
  if (usb_check_pin && !carplay_usb_pin_valid()) return;
  if (usb_grant && usb_watch == USB_WATCH_HIDDEN) {
    usb_layout7_grant = usb_grant;
    if (!__sync_bool_compare_and_swap(&usb_watch, USB_WATCH_HIDDEN, USB_WATCH_RELEASED)) return;
  } else {
    usb_layout7_grant = USB_RETURN_NONE;
    u32 session;
    usb_watch = on && !carplay_busy && carplay_link == CARPLAY_LINK_READY &&
                dipo_read(DIPO_SESSION, &session, 4) && session <= 1 ? USB_WATCH_PROMPT : USB_WATCH_OFF;
  }
  wanted = on;
  if (!on) cluster_wake();
  ring_wake();
}

void carplay_set_layout(int full_view, int tile_or_hidden, int usb_departure)
{
  if (full_view && !in_full && !active && dipo_pending_echo == SAID_OTHER) dipo_pending_echo = 0;
  if (!full_view) usb_retry_armed = 0;
  if (!full_view && wanted) {
    if (carplay_usb_reconnecting() || usb_watch == USB_WATCH_RETRIED) {
      wanted = 0;
      if (usb_departure) usb_watch = USB_WATCH_HIDDEN;
      else cancel_usb_hold(tile_or_hidden ? USB_HOME : USB_BAD_LAYOUT);
    } else {
      u32 st = 0;
      int interrupted = cam_state || (in_full && (active_before_sync || carplay_live == CARPLAY_LIVE_ACTIVE) &&
                                      dipo_read(DIPO_STATUS, &st, 4) && st == SAID_CAMERA);
      if (!tile_or_hidden || !interrupted) wanted = 0;
    }
  }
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
