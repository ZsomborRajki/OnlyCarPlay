#include "dipo.h"
#include "pinch.h"
#include "into.h"
#include "navigation.h"
#include "reconnect.h"

volatile int carplay_link;
volatile int carplay_size;
volatile int carplay_busy;
volatile int carplay_live;
volatile int carplay_x, carplay_y, carplay_w, carplay_h;

enum {
  RETRY_MS = 2000,
  RETRY_MOST_MS = 60000,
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
  ADAPTER_BACK_MS = 1000,
  CAMERA_CLEAR_MS = 500,
  CAMERA_RETURN_MS = 5000,
  MESSAGE_MS = 2000
};

static volatile int wanted, in_full, active, ending, draining, phone_left;
static int shell_ready;
static volatile int layout_pending, layout_changing, touch_pending;
static volatile unsigned app_layout;
enum { CAMERA_NONE, CAMERA_ON, CAMERA_OVER, CAMERA_TAKEN };
static volatile int camera_back;
static dipo_state camera_source;
static volatile int camera_selected;
static volatile u32 camera_at, message_at;
static int shown;
enum { USB_OFF, USB_EARLY, USB_ASKED, USB_GAP, USB_PROMPT, USB_LOADING, USB_ADOPTING };
static volatile int usb_phase;
enum { WAIT_SHORT, WAIT_POLL, WAIT_PICTURE };
static dipo_state usb_source;
static u32 usb_started, adapter_held;
static int adapter, adapter_noted;
static int usb_adopted_gap;
static volatile u32 factory_until;
static volatile u32 live_since;
static int refused, release_after_loss, worker_started;
static volatile int stuck;
static u32 drain_started;
static volatile u32 retry_ms, retry_from;
static dipo_state before_poll;
static u32 looked, changed, covered_at, since, tries, decoded, decoded_at, given, searched, usb_stopping;
enum { VIEW_CLOSED, VIEW_OPEN, VIEW_LENT, VIEW_RESUMING };
static int rival, ready, view, was_busy, draining_disconnect;
static int polled, missed, recheck, resume_picture, wait_for_poll;

static int phone_comes(void)
{
  return usb_phase == USB_PROMPT && dipo_st.session == 2 && GetTickCount() - usb_started < USB_CONNECT_MS;
}

int carplay_usb_reconnecting(void)
{
  if (!wanted) return 0;
  return reconnect_runs ? 1 + reconnect_runs : usb_phase == USB_GAP || phone_comes();
}

int carplay_usb_preventing(void)
{
  return wanted && usb_phase != USB_OFF;
}

static int usb_waiting(void)
{
  return usb_phase == USB_EARLY || usb_phase == USB_GAP;
}

static int allow_prevention(void)
{
  return wanted && active && !carplay_busy && !layout_pending && gl_view_context_ready();
}

static int allow_adapter(void)
{
  return !ending && !carplay_busy && app_layout != 7;
}

static int adapter_returns(u32 now)
{
  return adapter && adapter_held && now - adapter_held < ADAPTER_BACK_MS + 2 * ACTIVE_POLL_MS;
}

static int allow_display_claim(void)
{
  if (usb_waiting())
    return allow_prevention() && !draining && dipo_usb_ready(!!dipo_st.stream) && allow_prevention();
  return wanted && !layout_pending && !dipo_cover_last();
}

int carplay_is_connecting(void)
{
  return wanted && !layout_pending && !draining && !carplay_busy && carplay_link > 0 &&
         (carplay_live == CARPLAY_LIVE_IDLE || carplay_live == CARPLAY_LIVE_ASKING);
}
int carplay_is_showing(void) { return carplay_live == CARPLAY_LIVE_ACTIVE && wanted && !draining && !carplay_busy && !touch_pending; }
int carplay_touch_ready(void) { return !sys_faulted() && !layout_pending && carplay_link == CARPLAY_LINK_PHONE && carplay_is_showing() && gl_view_state > 0; }
int carplay_requested(void) { return wanted; }
int carplay_fault(void) { return gl_view_failed() ? CARPLAY_FAULT_PICTURE : stuck; }
static int factory_layout(void) { return app_layout == 7; }
int carplay_page_black(void)
{
  return factory_layout() && carplay_link == CARPLAY_LINK_PHONE && dipo_st.status == SAID_CARPLAY && dipo_full_phone();
}
int carplay_stopping(void) { return draining || (active && !wanted); }
void carplay_set_layout_pending(int covered, int changing)
{
  layout_changing = changing;
  layout_pending = covered || changing;
  if (!layout_pending || usb_waiting()) ring_wake();
}

static int same_identity(const dipo_state *before)
{
  return before->client == dipo_st.client && before->settings == dipo_st.settings && before->told == dipo_st.told &&
         before->session == dipo_st.session && before->screen == dipo_st.screen && before->input == dipo_st.input;
}

int carplay_lends(int full_phone)
{
  return full_phone ? !ending && !factory_layout() : wanted && !layout_changing;
}

__attribute__((noinline)) static void track_camera(u32 now)
{
  int before = camera_back, state = before, interrupted = shown || wanted || retry_ms;
  if (dipo_st.session > camera_source.session) camera_source = dipo_st;
  if (state && (carplay_link <= 0 || !same_identity(&camera_source))) state = CAMERA_NONE;
  if (dipo_st.status == SAID_CAMERA) {
    if (interrupted) camera_source = dipo_st;
    if (interrupted || state) state = CAMERA_ON;
  } else if (dipo_st.status == SAID_CALL) {
    state = CAMERA_NONE;
  } else if (state == CAMERA_ON && !carplay_busy) {
    camera_selected = dipo_st.selected;
    camera_source.status = dipo_st.status;
    camera_at = now;
    state = CAMERA_OVER;
  } else if (state != CAMERA_ON) {
    if (dipo_st.status != camera_source.status) camera_selected = 0;
    if ((int)(now - camera_at) >= CAMERA_RETURN_MS) state = CAMERA_NONE;
  }
  if (dipo_st.status <= SAID_CALL) shown = 0;
  __sync_bool_compare_and_swap(&camera_back, before, state);
}

int carplay_covered(void)
{
  u32 status;
  return carplay_busy || (dipo_read(DIPO_STATUS, &status, 4) && !dipo_status_available(status));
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
  __sync_bool_compare_and_swap(&camera_back, CAMERA_OVER, back ? CAMERA_TAKEN : CAMERA_NONE);
  return back;
}

int carplay_moved_by_message(void)
{
  return !phone_left && GetTickCount() - message_at < MESSAGE_MS;
}

static void try_later(void)
{
  if (wanted) retry_ms = !retry_ms ? RETRY_MS : retry_ms < RETRY_MOST_MS / 2 ? retry_ms * 2 : RETRY_MOST_MS;
  retry_from = GetTickCount();
  wanted = 0;
}

static void refuse(void)
{
  try_later();
  refused = 1;
  carplay_link = CARPLAY_LINK_CLOSED;
}

static void mark_restore_failed(void)
{
  refuse();
  carplay_live = CARPLAY_LIVE_RESTORE_FAILED;
}

static void end_session(int reason)
{
  draining = 1;
  drain_started = GetTickCount();
  carplay_live = CARPLAY_LIVE_IDLE;
  view = VIEW_CLOSED;
  decoder_stop();
  pinch_place(0);
  int restored = dipo_restore_touch_rects();
  int released = dipo_release_display(reason == CARPLAY_LIVE_NO_PICTURE ? DIPO_EXHAUSTED : DIPO_HANDOFF);
  if (!restored || !released || reason == CARPLAY_LIVE_RESTORE_FAILED) mark_restore_failed();
  else carplay_live = reason;
  carplay_w = 0;
  ring_reset_stream();
}

static int restore_sizes(void)
{
  dipo_state before = dipo_st;
  if (dipo_poll(refused, 0)) {
    int result = dipo_apply_sizes(DIPO_SIZES_OFF, 0, 0);
    if (result != DIPO_UNAVAILABLE) return result == 0;
    if (!same_identity(&before)) return 0;
  }
  int result = dipo_poll(refused, 1);
  if (result == DIPO_POLL_RIVAL) rival = 1;
  return result != DIPO_POLL_FAILED && dipo_apply_sizes(DIPO_SIZES_OFF, 0, 1) == 0;
}

static int allow_factory(void)
{
  return factory_until && (int)(factory_until - GetTickCount()) > 0 && !wanted && !in_full &&
         !ending && !refused && !carplay_busy && !layout_pending && factory_layout();
}

static void yield_phone(void)
{
  ring_set_all_policy();
  int native = 0;
  if (!dipo_release_pending && !dipo_yield_phone(&usb_source, &native)) mark_restore_failed();
  else if (native && (wanted || factory_layout())) {
    usb_source.session = 4;
    factory_until = GetTickCount() + USB_FACTORY_MS;
  }
}

static void yield_usb(void)
{
  if (usb_waiting()) yield_phone();
  usb_phase = USB_OFF;
}

static void hold_adapter(u32 now)
{
  if (dipo_st.session < 3) {
    adapter = adapter_noted = 0;
    ring_set_all_policy();
  } else if (carplay_h != FULL_H) {
    return;
  } else if (dipo_st.stream || (dipo_st.owner != OWNER_CAR && dipo_st.owner != OWNER_PHONE)) {
    adapter_noted = 0;
    if (!dipo_st.stream || !adapter_returns(now)) adapter_held = 0;
  } else if (usb_phase == USB_OFF && carplay_live != CARPLAY_LIVE_ACTIVE && !dipo_taken) {
    if (!adapter_held) adapter_held = now ? now : 1u;
    int over = now - adapter_held >= ADAPTER_BACK_MS || dipo_st.status == SAID_CARPLAY;
    if (dipo_st.owner == OWNER_CAR) {
      adapter_noted = !over && ring_open() && dipo_prevent_takeover(allow_adapter, DIPO_USB_RETURN) == 1;
      if (adapter_noted) usb_source = dipo_st;
    } else if (over && adapter_noted) {
      yield_phone();
      adapter_noted = dipo_u32(dipo_st.screen + 0x1C) == OWNER_PHONE;
    }
    if (over && !active) ring_set_all_policy();
  }
}

static void leave_adapter(void)
{
  if (adapter_noted) yield_phone();
  ring_set_all_policy();
  adapter = adapter_noted = 0;
}

static void give_back_sizes(void)
{
  if (!ready || !restore_sizes()) mark_restore_failed();
  else carplay_size = dipo_resized = 0;
}

static void offer_sizes(void)
{
  if ((carplay_size == 2 || (carplay_size && dipo_st.session > 2)) &&
      before_poll.settings == dipo_st.settings && before_poll.told == dipo_st.told) return;
  int size = dipo_apply_sizes(DIPO_SIZES_OFFERED, 0, 0);
  if (size > 0) carplay_size = size;
  else if (size == DIPO_SIZE_ERR) refuse();
}

static void handle_dipo_lost(void)
{
  int ended = dipo_ended();
  try_later();
  if (active && !ended) return;
  usb_phase = USB_OFF;
  ready = 0;
  if (ended) {
    dipo_forget();
    ring_forget();
  } else dipo_close();
  pinch_close();
  map_gone();
  reconnect_gone();
  into_gone();
  if (ended) {
    adapter = adapter_noted = 0;
    active = refused = stuck = shown = phone_left = 0;
    camera_back = CAMERA_NONE;
    carplay_live = CARPLAY_LIVE_IDLE;
    ring_set_all_policy();
    decoder_set_cover_ts(0);
    if (view) end_session(CARPLAY_LIVE_IDLE);
  }
  carplay_link = refused ? CARPLAY_LINK_CLOSED : CARPLAY_LINK_NONE;
  if (draining || !cluster_released()) release_after_loss = 1;
  else if (!refused) dipo_release_owner();
}

static int can_pump_popup(void)
{
  return view && !dipo_pending_echo && !decoder_failed &&
         carplay_link == CARPLAY_LINK_PHONE &&
         dipo_st.status == SAID_POPUP && dipo_st.stream &&
         dipo_st.owner == OWNER_PHONE && dipo_st.screen &&
         dipo_st.input && dipo_st.input == dipo_owned_input;
}

static void yield_to_rival(void)
{
  rival = 1;
  wanted = 0;
}

static int rival_at_transition(u32 now)
{
  if (searched == now) return 0;
  searched = now;
  if (!dipo_rival_running()) return 0;
  yield_to_rival();
  return 1;
}

static void resume_after_pause(void)
{
  decoded = decoder_frames;
  dipo_taken = dipo_release_pending = 1;
  dipo_prev_status = SAID_CARPLAY;
  since = decoded_at = changed;
  given = ring_frames_in();
  decoder_watch_output();
  view = VIEW_RESUMING;
}

static int sync_touch_and_size(u32 now, int check)
{
  const u32 rect[4] = { (u32)carplay_x, (u32)carplay_y, (u32)carplay_w, (u32)carplay_h };
  int status = check ? dipo_check_status(dipo_prev_status, 1) : dipo_st.status == dipo_prev_status;
  if (status < 0) return status;
  if (!status) {
    carplay_live = CARPLAY_LIVE_PAUSED;
    looked = now - 250;
    return 0;
  }
  if (carplay_size != (carplay_h == FULL_H ? 2 : 1)) {
    int sz = dipo_apply_sizes(DIPO_SIZES_ON, wanted, check);
    if (sz == DIPO_UNAVAILABLE || sz == DIPO_COVERED) return sz;
    if (sz == DIPO_SIZE_RETRY) {
      if (wanted) carplay_live = CARPLAY_LIVE_PAUSED;
      looked = now - 250;
      return 0;
    }
    if (sz < 0) {
      refuse();
      return 0;
    }
    carplay_size = sz;
  }
  int placed = dipo_place_touch_rects(rect, wanted, check);
  if (placed == DIPO_UNAVAILABLE || placed == DIPO_COVERED) return placed;
  if (placed == -1) {
    touch_pending = 1;
    looked = now - 250;
    return 0;
  }
  if (placed <= 0) {
    refuse();
    return 0;
  }
  touch_pending = 0;
  pinch_place(rect);
  return 1;
}

static DWORD worker_wait_ms(void)
{
  if (usb_waiting() || usb_phase == USB_ASKED || phone_comes()) return 4;
  if (draining) return 10;
  if (!ready) return 100;
  if (!active && !wanted) {
    u32 idle = GetTickCount();
    if (camera_back >= CAMERA_OVER || adapter_returns(idle)) return ACTIVE_POLL_MS;
    idle -= looked;
    return dipo_st.session != 4 || factory_until || idle >= IDLE_POLL_MS - 100 ? 100 : IDLE_POLL_MS - idle;
  }
  if (!wait_for_poll || !wanted || (dipo_st.stream && wait_for_poll != WAIT_PICTURE)) return 4;
  u32 elapsed = GetTickCount() - looked;
  if (elapsed >= ACTIVE_POLL_MS) return 0;
  u32 left = ACTIVE_POLL_MS - elapsed;
  return wait_for_poll == WAIT_PICTURE && left > PICTURE_WAIT_MS ? PICTURE_WAIT_MS : left;
}

static int playing_undisturbed(u32 now)
{
  return wanted && carplay_live == CARPLAY_LIVE_ACTIVE && usb_phase == USB_OFF &&
         !camera_back && !layout_pending && !touch_pending && !decoder_failed &&
         gl_view_context_ready() && ring_wakes_worker() && !dipo_ipc_news(now);
}

static void worker_wait(void)
{
  if (missed) return;
  ring_wait(worker_wait_ms());
  if (wait_for_poll != WAIT_PICTURE) return;
  for (u32 now; now = GetTickCount(), now - looked < ACTIVE_POLL_MS && playing_undisturbed(now);) {
    ring_pump(now);
    ring_wait(playing_undisturbed(now) ? worker_wait_ms() : 4);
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
      next = now + (link > 0 ? 200u : SEARCH_MS);
    }
    ring_wait(100);
  }
  if (!ending) return 1;
  dipo_close();
  ending = 2;
  return 0;
}

static void phone_missed(void)
{
  if (recheck || (polled && !same_identity(&before_poll))) {
    handle_dipo_lost();
    was_busy = 0;
    covered_at = 0;
    return;
  }
  carplay_busy = missed = 1;
  resume_picture = carplay_live == CARPLAY_LIVE_ACTIVE;
  if (active) carplay_live = CARPLAY_LIVE_PAUSED;
}

static void phone_leaves(void)
{
  phone_left = 1;
  wanted = retry_ms = 0;
  end_session(CARPLAY_LIVE_IDLE);
}

static void restart_stream(u32 now)
{
  if (!dipo_release_display(DIPO_RETRY)) {
    end_session(CARPLAY_LIVE_RESTORE_FAILED);
    return;
  }
  changed = now;
  carplay_w = 0;
  carplay_live = CARPLAY_LIVE_ASKING;
}

static void put_right(void)
{
  stuck = decoder_stopped() != 1 ? CARPLAY_FAULT_DECODER : cluster_released() ? 0 : CARPLAY_FAULT_CLUSTER;
  if (stuck || gl_view_state < 0 || !dipo_poll(1, 0) || !dipo_restore_touch_rects() || !dipo_free_display() ||
      (dipo_resized && !restore_sizes())) {
    try_later();
    return;
  }
  dipo_clear_connect();
  refused = dipo_resized = dipo_pending_echo = 0;
  carplay_live = CARPLAY_LIVE_IDLE;
  carplay_size = 0;
  dipo_poll(0, 0);
}

static void leave_screen(u32 now)
{
  u32 status;
  if (!in_full && dipo_read(DIPO_STATUS, &status, 4) && status == SAID_CAMERA) {
    camera_source = dipo_st;
    __sync_bool_compare_and_swap(&camera_back, CAMERA_NONE, CAMERA_ON);
  }
  shown = 0;
  yield_usb();
  if (view)
    end_session(carplay_live == CARPLAY_LIVE_RESTORE_FAILED ? CARPLAY_LIVE_RESTORE_FAILED : CARPLAY_LIVE_IDLE);
  if (carplay_live > 0) carplay_live = CARPLAY_LIVE_IDLE;
  was_busy = 0;
  covered_at = 0;
  if (!adapter || ending || carplay_h != FULL_H) ring_set_all_policy();
  dipo_clear_connect();
  active = 0;
  adapter_held = now ? now : 1u;
}

static void show_factory(u32 now)
{
  if (!ready || rival || refused || ending || wanted || carplay_busy || (int)(factory_until - now) <= 0)
    factory_until = 0;
  else if (allow_factory()) {
    dipo_resume_factory(&usb_source, allow_factory);
    factory_until = 0;
  }
}

static void drain(void)
{
  int wait_cluster = ((draining_disconnect && !ending) || rival || release_after_loss) && !cluster_released();
  if (wait_cluster && !draining) {
    draining = 1;
    drain_started = GetTickCount();
  }
  if (draining) {
    int done = decoder_stopped();
    if (done > 0 && wait_cluster) done = 0;
    if (done < 0 || (!done && GetTickCount() - drain_started >= DECODER_STOP_MS)) {
      mark_restore_failed();
      draining = 0;
    } else if (done) draining = 0;
  }
  if (draining) return;
  draining_disconnect = 0;
  if (release_after_loss && carplay_live != CARPLAY_LIVE_RESTORE_FAILED) dipo_release_owner();
  release_after_loss = 0;
}

static int look(u32 now)
{
  polled = 0;
  if ((usb_phase == USB_PROMPT && dipo_st.session == 2 && dipo_u32(DIPO_SESSION) != 2) ||
      ((usb_waiting() || usb_phase == USB_ASKED) && !dipo_st.stream &&
       dipo_u32(dipo_st.screen + 0x1C) != OWNER_PHONE)) looked = now - 250;
  if (!recheck && !(active && dipo_ipc_news(now)) &&
      now - looked < (active || !ready || camera_back >= CAMERA_OVER || adapter_returns(now) ? ACTIVE_POLL_MS : 250u)) return 1;
  looked = now;
  if (!ready) {
    dipo_poll_cover();
    if (searched && now - searched < SEARCH_MS) return 0;
    searched = now | 1u;
    if (carplay_link == CARPLAY_LINK_UNSUPPORTED) return 0;
    int link = dipo_attach();
    if (link <= 0) {
      carplay_link = link;
      return 0;
    }
    ready = dipo_poll(refused, 0);
    if (!ready) handle_dipo_lost();
    return 0;
  }
  if (!recheck) before_poll = dipo_st;
  int result = dipo_poll(refused, recheck);
  if (result == DIPO_POLL_FAILED) {
    phone_missed();
    return 0;
  }
  if (result == DIPO_POLL_RIVAL && !refused) {
    yield_to_rival();
    return 0;
  }
  polled = 1;
  if (dipo_st.session <= 2) phone_left = 0;
  else if (!recheck && before_poll.session <= 2) retry_ms = 0;
  return 1;
}

static int guard_usb(u32 now)
{
  if (usb_phase == USB_EARLY && usb_source.session == 3 && dipo_st.session == 4) usb_source.session = 4;
  if (usb_phase == USB_EARLY && carplay_busy) yield_usb();
  if (usb_phase == USB_OFF || usb_phase == USB_PROMPT) return 1;
  if (!allow_prevention() || !same_identity(&usb_source) || dipo_st.status != usb_source.status ||
      (dipo_st.owner != OWNER_CAR && dipo_st.owner != OWNER_PHONE) ||
      now - usb_started >= (usb_phase == USB_GAP ? USB_GAP_MS : usb_phase == USB_ASKED ? USB_ANSWER_MS : USB_CONNECT_MS)) {
    int waiting = usb_waiting(), adopting = usb_phase == USB_ADOPTING;
    yield_usb();
    if (waiting || adopting) try_later();
    return !waiting;
  }
  if (usb_phase == USB_ASKED && dipo_st.stream) usb_phase = USB_LOADING;
  if ((!usb_waiting() && usb_phase != USB_ASKED) || !polled || dipo_st.owner != OWNER_CAR || dipo_st.stream) return 1;
  if (rival_at_transition(now)) return 0;
  if (dipo_prevent_takeover(allow_prevention, DIPO_USB_CONNECT) == 1 || !usb_waiting()) return 1;
  try_later();
  return 0;
}

static int covered(u32 now)
{
  if (carplay_busy) {
    covered_at = now ? now : 1u;
    decoder_set_cover_ts(covered_at);
  }
  if ((carplay_busy || was_busy) && view && covered_at) ring_mark_covered(covered_at);
  was_busy = carplay_busy;
  if (!carplay_busy && !(view == VIEW_LENT && layout_pending)) return 0;
  if (view) view = VIEW_LENT;
  dipo_taken = 0;
  changed = now;
  tries = 0;
  carplay_live = CARPLAY_LIVE_PAUSED;
  wait_for_poll = carplay_busy && !dipo_pending_echo &&
                  (dipo_st.status == SAID_CAMERA || dipo_st.status == SAID_CALL ||
                   dipo_st.status == SAID_OFF || dipo_st.status == SAID_POPUP);
  if (view && polled && !dipo_st.stream) ring_discard();
  else if (view && dipo_st.stream &&
           ((!carplay_busy && dipo_st.status == SAID_CARPLAY) || can_pump_popup())) ring_pump(now);
  return 1;
}

static int covered_meanwhile(u32 now)
{
  u32 status;
  if (!carplay_busy && (!dipo_read(DIPO_STATUS, &status, 4) || dipo_status_available(status))) return 0;
  dipo_taken = dipo_own_status = 0;
  view = VIEW_LENT;
  tries = 0;
  changed = now;
  carplay_live = CARPLAY_LIVE_PAUSED;
  looked = now - 250;
  return 1;
}

static int hold_usb(u32 now)
{
  if (!polled || usb_phase != USB_PROMPT || view || dipo_st.stream ||
      (dipo_st.status != SAID_OTHER && dipo_st.status != SAID_MEDIA) ||
      dipo_st.owner != OWNER_CAR || !dipo_st.screen || !dipo_st.input) return 1;
  if (rival_at_transition(now)) return 0;
  if (!ring_open()) {
    try_later();
    carplay_live = CARPLAY_LIVE_NO_RING;
    return 0;
  }
  int guarded = dipo_prevent_takeover(allow_prevention, DIPO_USB_CONNECT);
  if (guarded == 1) {
    usb_started = now;
    usb_source = dipo_st;
    usb_phase = USB_EARLY;
    return 1;
  }
  ring_set_all_policy();
  if (guarded == DIPO_COVERED && !dipo_connect_ready(now)) {
    carplay_live = CARPLAY_LIVE_ASKING;
    wait_for_poll = WAIT_POLL;
  } else try_later();
  return 0;
}

static int ready_for_phone(u32 now)
{
  if (carplay_live == CARPLAY_LIVE_PAUSED) {
    if (view == VIEW_LENT && rival_at_transition(now)) return 0;
    carplay_live = view ? CARPLAY_LIVE_ASKING : CARPLAY_LIVE_IDLE;
  }
  if (polled) {
    int size = dipo_apply_sizes(DIPO_SIZES_ON, wanted, recheck);
    if (size == DIPO_UNAVAILABLE) phone_missed();
    else if (size == DIPO_COVERED || size == DIPO_SIZE_RETRY) looked = now - 250;
    else if (size < 0) refuse();
    if (size < 0) return 0;
    carplay_size = size;
    if (dipo_st.session <= 1 || reconnect_runs == RECONNECT_ACTS) usb_started = now;
    if (dipo_st.session <= 2 && size == 2) usb_phase = USB_PROMPT;
  }
  if (carplay_link != CARPLAY_LINK_PHONE) {
    if (view) end_session(CARPLAY_LIVE_IDLE);
    wait_for_poll = carplay_link == CARPLAY_LINK_READY;
    return 0;
  }
  if (layout_pending && !view) {
    wait_for_poll = WAIT_POLL;
    return 0;
  }
  if (!view && carplay_size == 1 && (!polled || reconnect_due(now))) {
    wait_for_poll = WAIT_POLL;
    return 0;
  }
  return hold_usb(now);
}

static int begin_stream(u32 now)
{
  tries = 0;
  changed = now - 1000;
  dipo_taken = 0;
  carplay_live = CARPLAY_LIVE_ASKING;
  if (!usb_waiting() && !ring_open()) {
    try_later();
    end_session(CARPLAY_LIVE_NO_RING);
  } else if (!decoder_prepare()) {
    try_later();
    end_session(CARPLAY_LIVE_NO_DECODER);
  } else view = VIEW_OPEN;
  return view;
}

static void claim_refused(u32 now, int adopting)
{
  if (!adopting && usb_phase == USB_EARLY && !dipo_release_pending && allow_prevention() &&
      dipo_st.session == 4 && same_identity(&usb_source) && dipo_st.status == usb_source.status &&
      dipo_usb_ready(1)) {
    looked = now - 250;
    return;
  }
  if (adopting) {
    try_later();
    return;
  }
  if (usb_waiting()) yield_usb();
  if (!allow_display_claim()) --tries;
  else if (!covered_meanwhile(now)) {
    try_later();
    end_session(tries > 3 ? CARPLAY_LIVE_NO_PICTURE : CARPLAY_LIVE_NO_ANSWER);
  }
}

static void claim_given(u32 now, int adopting, int unkeyed)
{
  usb_stopping = 0;
  if (usb_waiting()) {
    usb_adopted_gap = usb_phase == USB_GAP;
    usb_phase = adopting ? USB_ADOPTING : USB_ASKED;
    usb_started = GetTickCount();
    if (adopting) adapter = 1;
  } else if (tries == 1 && view != VIEW_LENT && !dipo_st.stream && allow_prevention() &&
             (dipo_st.status == SAID_OTHER || dipo_st.status == SAID_MEDIA) &&
             (dipo_st.session == 3 || dipo_st.session == 4)) {
    usb_source = dipo_st;
    usb_started = GetTickCount();
    usb_phase = USB_ASKED;
  } else usb_phase = USB_OFF;
  view = VIEW_OPEN;
  if (unkeyed) {
    restart_stream(now);
    return;
  }
  since = decoded_at = GetTickCount();
  decoded = decoder_frames;
  if (adapter && !adopting && dipo_st.stream && !ring_needs_sps()) view = VIEW_RESUMING;
  else {
    covered_at = 0;
    decoder_set_cover_ts(0);
    ring_mark_fresh_key();
  }
  given = ring_frames_in();
  decoder_watch_output();
}

static int claim_screen(u32 now)
{
  int unkeyed = !view && adapter && dipo_st.stream && usb_phase == USB_OFF;
  int adopting = unkeyed || (usb_waiting() && dipo_st.stream);
  if (!view && ((!polled && usb_phase) || (adopting ? dipo_st.session != 4 :
      (usb_phase == USB_GAP || !dipo_connect_ready(now))))) {
    carplay_live = CARPLAY_LIVE_ASKING;
    wait_for_poll = WAIT_POLL;
    return 0;
  }
  if (!view && !begin_stream(now)) return 0;
  if (dipo_taken && dipo_st.status != dipo_prev_status) {
    dipo_taken = 0;
    tries = 0;
    changed = now;
    carplay_live = CARPLAY_LIVE_ASKING;
  }
  int resumes = !dipo_taken && view == VIEW_LENT && dipo_st.status == SAID_CARPLAY && dipo_st.owner == OWNER_PHONE &&
                dipo_st.stream && !ring_needs_sps() && !ring_was_lost();
  int due = !dipo_taken && (dipo_st.status == SAID_MEDIA || dipo_st.status == SAID_OTHER ? now - changed > 500 :
                            dipo_st.status == SAID_CARPLAY && now - changed > 3000);
  if ((due || resumes) && rival_at_transition(now)) return 0;
  if (carplay_busy) {
    if (wanted) carplay_live = CARPLAY_LIVE_PAUSED;
    looked = now - 250;
    return 0;
  }
  if (resumes) resume_after_pause();
  if (resumes || !due) return 1;
  if (!allow_display_claim()) return 0;
  if (dipo_st.status == SAID_CARPLAY && dipo_st.stream) {
    view = VIEW_OPEN;
    changed = now;
    if (tries++ < 3 && dipo_notify_screen(SAID_OTHER, SAID_CARPLAY, allow_display_claim) && dipo_wait_status(SAID_OTHER)) return 0;
    if (!allow_display_claim()) {
      --tries;
      return 0;
    }
    if (covered_meanwhile(now) || !allow_display_claim()) return 0;
  }
  __sync_bool_compare_and_swap(&camera_back, CAMERA_OVER, CAMERA_TAKEN);
  int claim = adopting && dipo_st.owner == OWNER_PHONE ? dipo_adopt_display(allow_display_claim) :
              tries++ >= 3 ? 0 : dipo_claim_display(allow_display_claim);
  if (claim == DIPO_UNAVAILABLE) {
    recheck = 1;
    phone_missed();
  } else if (claim == DIPO_CLAIM_RIVAL) yield_to_rival();
  else if (claim < 0) mark_restore_failed();
  else if (!claim) claim_refused(now, adopting);
  else claim_given(now, adopting, unkeyed);
  return 0;
}

static int follow_usb(u32 now)
{
  if (usb_phase == USB_LOADING && decoded_at != since && decoded_at - live_since >= USB_LOADING_MS)
    usb_phase = USB_OFF;
  if (usb_phase != USB_LOADING || dipo_st.session != 4 || decoded_at == since ||
      (dipo_st.owner != OWNER_CAR && dipo_st.stream) || !allow_prevention()) {
    usb_stopping = 0;
    return 1;
  }
  if (dipo_st.stream || dipo_st.owner != OWNER_CAR) {
    if (!usb_stopping) usb_stopping = now;
    if (now - usb_stopping < USB_STOP_MS) {
      looked = now - 250;
      return 0;
    }
    usb_stopping = 0;
    if (dipo_st.owner == OWNER_CAR) phone_leaves();
    else usb_phase = USB_OFF;
    return 0;
  }
  if (rival_at_transition(now)) return 0;
  if (!ring_open() || dipo_prevent_takeover(allow_prevention, DIPO_USB_GAP) != 1) {
    try_later();
    return 0;
  }
  usb_phase = USB_GAP;
  usb_started = now;
  end_session(CARPLAY_LIVE_ASKING);
  looked = now - 250;
  return 0;
}

static void set_live(void)
{
  carplay_live = CARPLAY_LIVE_ACTIVE;
  touch_wake();
}

static void show_picture(u32 now, u32 seq)
{
  dipo_confirm_start();
  view = VIEW_OPEN;
  decoded = seq;
  decoded_at = now;
  given = ring_frames_in();
  decoder_watch_output();
  if (carplay_live != CARPLAY_LIVE_ACTIVE) {
    camera_back = CAMERA_NONE;
    shown = 1;
    if (usb_phase == USB_ADOPTING) usb_phase = usb_adopted_gap ? USB_OFF : USB_LOADING;
    live_since = now;
    covered_at = 0;
    decoder_set_cover_ts(0);
    set_live();
  }
  if (now - since > 5000) tries = retry_ms = 0;
}

static void play(u32 now)
{
  ring_pump(now);
  if (!dipo_taken || !wanted) return;
  u32 seq, ts;
  int have_picture = (resume_picture || view == VIEW_RESUMING || decoder_frames != decoded) && decoder_latest_frame(&seq, &ts);
  int fresh = have_picture && (view == VIEW_RESUMING && ts ? (int)(ts - covered_at) > 0 : seq != decoded);
  if (gl_view_context_ready() && carplay_w && (polled || (fresh && carplay_live != CARPLAY_LIVE_ACTIVE))) {
    int synced = sync_touch_and_size(now, recheck || usb_phase == USB_ADOPTING);
    if (synced == DIPO_UNAVAILABLE) phone_missed();
    else if (synced == DIPO_COVERED) looked = now - 250;
    if (synced <= 0) return;
    if (resume_picture && have_picture && dipo_st.stream && !ring_needs_sps() && !ring_was_lost() && !decoder_failed) set_live();
  }
  if (fresh && carplay_w && !ring_needs_sps()) {
    if (usb_phase == USB_ADOPTING && (!allow_prevention() || !dipo_usb_ready(1))) {
      try_later();
      return;
    }
    show_picture(now, seq);
  }
  if (decoder_failed) {
    try_later();
    end_session(CARPLAY_LIVE_NO_DECODER);
    return;
  }
  if (!follow_usb(now)) return;
  if (dipo_st.owner == OWNER_CAR && decoded_at != since && now - since > 1500) {
    phone_leaves();
    return;
  }
  int stalled = ring_frames_in() - given > 20 && now - decoded_at > 3000;
  int first_timeout = carplay_live != CARPLAY_LIVE_ACTIVE && decoded_at == since && now - since > PHONE_START_MS;
  if (stalled || first_timeout || ring_was_lost() ||
      (decoded_at != since && !dipo_st.stream && dipo_st.owner == OWNER_PHONE)) {
    if (usb_phase == USB_ADOPTING) {
      try_later();
      return;
    }
    usb_phase = USB_OFF;
    if (first_timeout || stalled) decoder_fallback_if_stalled();
    restart_stream(now);
  } else if (playing_undisturbed(now)) wait_for_poll = WAIT_PICTURE;
}

static DWORD carplay_worker(void *unused)
{
  (void)unused;
  sys_touch_stack(8);
  if (!wait_for_shell()) return 0;
  reconnect_init();
  for (;; worker_wait()) {
    u32 now = GetTickCount();
    wait_for_poll = WAIT_SHORT;
    recheck = missed;
    resume_picture &= recheck;
    missed = 0;
    if (refused && ready && !active && !draining && !ending && now - retry_from >= (retry_ms ? retry_ms : RETRY_MS)) put_right();
    int activating = ready && !refused && !draining && !active && wanted && gl_view_context_ready();
    if (ready && !refused && !rival && !ending && !draining && (activating || now - searched >= SEARCH_MS)) {
      searched = now;
      rival = dipo_rival_running();
    }
    if (rival) {
      wanted = 0;
      map_end();
    }
    if (gl_view_state < 0) {
      refused = 1;
      carplay_link = CARPLAY_LINK_CLOSED;
      wanted = 0;
    }
    if (active && !wanted) leave_screen(now);
    if (dipo_resized && (ending || rival || (!active && carplay_fault()))) give_back_sizes();
    if (factory_until && !active) show_factory(now);
    drain();
    int closing = ending;
    if (draining && (closing || rival || release_after_loss)) continue;
    if (closing && active) continue;
    if (closing || rival) {
      leave_adapter();
      pinch_close();
      if (closing) break;
      reconnect_gone();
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
    if (activating && wanted) {
      if (!touch_prepare()) {
        try_later();
        carplay_live = CARPLAY_LIVE_NO_TOUCH;
        continue;
      }
      active = 1;
      looked = now - 250;
    }
    if (!look(now)) continue;
    if (polled) dipo_end_left_call(now);
    pinch_poll(now);
    map_poll(now);
    reconnect_poll(now);
    if (!guard_usb(now)) continue;
    if (polled) {
      if ((!active || carplay_busy) && carplay_link > 0 && !ending && !carplay_fault()) offer_sizes();
      if (adapter) hold_adapter(now);
      if (camera_back || shown || wanted || retry_ms) track_camera(now);
      u32 at = message_at;
      if (layout_changing ? now - at < MESSAGE_MS : dipo_st.status == SAID_POPUP) __sync_bool_compare_and_swap(&message_at, at, now);
      if (view) ring_on_poll(active, dipo_st.stream);
      if (active && gl_view_context_ready()) dipo_track_connect(now, usb_phase == USB_PROMPT || usb_phase == USB_EARLY);
    }
    if (!ready || !active || !wanted || draining || covered(now)) continue;
    if (view && dipo_st.session <= 1) {
      draining_disconnect = 1;
      end_session(CARPLAY_LIVE_IDLE);
      looked = now - 250;
    } else if (resume_picture && dipo_st.status == dipo_prev_status && dipo_st.owner != OWNER_PHONE) phone_leaves();
    else if (gl_view_context_ready() ? ready_for_phone(now) && claim_screen(now) :
             view && dipo_taken && dipo_st.status == dipo_prev_status) play(now);
  }
  map_end();
  dipo_close();
  dipo_release_owner();
  ending = 2;
  return 0;
}

void carplay_start(void)
{
  dipo_init();
  ring_init();
  worker_started = sys_spawn_thread(carplay_worker, 128 * 1024, 249);
}

void carplay_enable(void)
{
  if (shell_ready) return;
  if (!worker_started) worker_started = sys_spawn_thread(carplay_worker, 128 * 1024, 249);
  if (!worker_started || !touch_start(&live_since)) return;
  __atomic_store_n(&shell_ready, 1, __ATOMIC_RELEASE);
  ring_wake();
}

void carplay_set_wanted(int on)
{
  if (on && (wanted || !in_full || carplay_link <= 0 || carplay_stopping() || ending)) return;
  if (on == CARPLAY_AGAIN && (phone_left || (retry_ms && GetTickCount() - retry_from < retry_ms))) return;
  if (on != CARPLAY_AGAIN) phone_left = retry_ms = 0;
  if (on && carplay_live < 0) carplay_live = CARPLAY_LIVE_IDLE;
  wanted = !!on;
  factory_until = 0;
  if (!on) camera_back = CAMERA_NONE;
  ring_wake();
}

void carplay_set_layout(int full_view, unsigned layout)
{
  if (full_view || layout == 2 || layout == 3) factory_until = 0;
  if (full_view && !in_full && !active && dipo_pending_echo == SAID_OTHER) dipo_pending_echo = 0;
  if (!full_view) wanted = phone_left = retry_ms = 0;
  else if (!in_full) message_at = 0;
  app_layout = layout;
  in_full = full_view;
  ring_wake();
}

int carplay_shutdown(void)
{
  if (!ending) {
    wanted = 0;
    ending = worker_started ? 1 : 2;
    ring_wake();
  }
  for (u32 t = GetTickCount(); ending != 2 && GetTickCount() - t < 24000; ) Sleep(20);
  return ending == 2 && !dipo_start_unanswered() && carplay_live != CARPLAY_LIVE_RESTORE_FAILED && decoder_stopped() == 1;
}
