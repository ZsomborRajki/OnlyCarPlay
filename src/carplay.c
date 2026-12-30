#include "dipo.h"
#include "pinch.h"
#include "into.h"
#include "navigation.h"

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
  CAMERA_RETURN_MS = 5000
};

static volatile int wanted, in_full, active, ending, draining, phone_left;
static int shell_ready;
static volatile int layout_pending, layout_changing, touch_pending;
static volatile unsigned app_layout;
enum { CAMERA_NONE, CAMERA_ON, CAMERA_OVER, CAMERA_TAKEN };
static volatile int camera_back;
static dipo_state camera_source;
static volatile int camera_selected;
static volatile u32 camera_at;
static int shown;
enum { USB_OFF, USB_EARLY, USB_ASKED, USB_GAP, USB_PROMPT, USB_LOADING, USB_ADOPTING };
static volatile int usb_phase;
enum { WAIT_SHORT, WAIT_POLL, WAIT_PICTURE };
static dipo_state usb_source;
static u32 usb_started, usb_picture_at, adapter_held;
static int adapter, adapter_noted;
static int usb_adopted_gap;
static volatile u32 factory_until;
static volatile u32 live_since;
static int refused, release_after_loss, worker_started;
static volatile int stuck;
static u32 drain_started;
static volatile u32 retry_ms, retry_from;

static int is_requested(void) { return wanted && in_full && !ending; }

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
  return is_requested() && !layout_pending && !dipo_cover_last();
}

int carplay_is_connecting(void)
{
  return is_requested() && !layout_pending && !draining && !carplay_busy && carplay_link > 0 &&
         (carplay_live == CARPLAY_LIVE_IDLE || carplay_live == CARPLAY_LIVE_ASKING);
}
int carplay_is_showing(void) { return carplay_live == CARPLAY_LIVE_ACTIVE && is_requested() && !draining && !carplay_busy && !touch_pending; }
int carplay_touch_ready(void) { return !layout_pending && carplay_link == CARPLAY_LINK_PHONE && carplay_is_showing() && gl_view_state > 0; }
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
  return full_phone ? !ending && !factory_layout() : is_requested() && !layout_changing;
}

__attribute__((noinline)) static void track_camera(u32 now)
{
  int before = camera_back, state = before, interrupted = shown || is_requested() || retry_ms;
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

static void try_later(void)
{
  if (wanted) retry_ms = !retry_ms ? RETRY_MS : retry_ms < RETRY_MOST_MS / 2 ? retry_ms * 2 : RETRY_MOST_MS;
  retry_from = GetTickCount();
  wanted = 0;
}

static void mark_restore_failed(void)
{
  try_later();
  refused = 1;
  carplay_link = CARPLAY_LINK_CLOSED;
  carplay_live = CARPLAY_LIVE_RESTORE_FAILED;
}

static void end_session(int reason)
{
  draining = 1;
  drain_started = GetTickCount();
  carplay_live = CARPLAY_LIVE_IDLE;
  decoder_stop();
  pinch_place(0);
  int restored = dipo_restore_touch_rects();
  int released = dipo_release_display(reason == CARPLAY_LIVE_NO_PICTURE ? DIPO_EXHAUSTED : DIPO_HANDOFF);
  if (!restored || !released || reason == CARPLAY_LIVE_RESTORE_FAILED) mark_restore_failed();
  else carplay_live = reason;
  carplay_w = 0;
  ring_reset_stream();
}

static int restore_sizes(int *rival)
{
  dipo_state before = dipo_st;
  if (dipo_poll(refused, 0)) {
    int result = dipo_apply_sizes(DIPO_SIZES_OFF, 0, 0);
    if (result != DIPO_UNAVAILABLE) return result == 0;
    if (!same_identity(&before)) return 0;
  }
  int result = dipo_poll(refused, 1);
  if (result == DIPO_POLL_RIVAL) *rival = 1;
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

static void give_back_sizes(int ready, int *rival)
{
  if (!ready || !restore_sizes(rival)) mark_restore_failed();
  else carplay_size = dipo_resized = 0;
}

static void offer_sizes(const dipo_state *before)
{
  if ((carplay_size == 2 || (carplay_size && dipo_st.session > 2)) &&
      before->settings == dipo_st.settings && before->told == dipo_st.told) return;
  int size = dipo_apply_sizes(DIPO_SIZES_OFFERED, 0, 0);
  if (size > 0) carplay_size = size;
  else if (size == DIPO_SIZE_ERR) {
    refused = 1;
    carplay_link = CARPLAY_LINK_CLOSED;
    try_later();
  }
}

static void handle_dipo_lost(int *ready, int *live_open, int *lent)
{
  int ended = dipo_ended();
  try_later();
  if (active && !ended) return;
  usb_phase = USB_OFF;
  *ready = 0;
  if (ended) {
    dipo_forget();
    ring_forget();
  } else dipo_close();
  pinch_close();
  map_gone();
  into_gone();
  if (ended) {
    adapter = adapter_noted = 0;
    active = refused = stuck = shown = phone_left = *lent = 0;
    camera_back = CAMERA_NONE;
    carplay_live = CARPLAY_LIVE_IDLE;
    ring_set_all_policy();
    decoder_set_cover_ts(0);
    if (*live_open) end_session(CARPLAY_LIVE_IDLE);
    *live_open = 0;
  }
  carplay_link = refused ? CARPLAY_LINK_CLOSED : CARPLAY_LINK_NONE;
  if (draining || !cluster_released()) release_after_loss = 1;
  else if (!refused) dipo_release_owner();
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
    carplay_live = CARPLAY_LIVE_PAUSED;
    *looked = now - 250;
    return 0;
  }
  if (carplay_size != (carplay_h == FULL_H ? 2 : 1)) {
    int sz = dipo_apply_sizes(DIPO_SIZES_ON, is_requested(), recheck);
    if (sz == DIPO_UNAVAILABLE || sz == DIPO_COVERED) return sz;
    if (sz == DIPO_SIZE_RETRY) {
      if (is_requested()) carplay_live = CARPLAY_LIVE_PAUSED;
      *looked = now - 250;
      return 0;
    }
    if (sz < 0) {
      refused = 1;
      carplay_link = CARPLAY_LINK_CLOSED;
      try_later();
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
    try_later();
    return 0;
  }
  touch_pending = 0;
  pinch_place(rect);
  return 1;
}

static DWORD worker_wait_ms(int ready, int wait_for_poll, u32 looked)
{
  if (usb_waiting() || usb_phase == USB_ASKED ||
      (usb_phase == USB_PROMPT && dipo_st.session == 2 && GetTickCount() - usb_started < USB_CONNECT_MS)) return 4;
  if (draining) return 10;
  if (!ready) return 100;
  if (!active && !wanted) {
    u32 idle = GetTickCount();
    if (camera_back >= CAMERA_OVER || adapter_returns(idle)) return ACTIVE_POLL_MS;
    idle -= looked;
    return dipo_st.session != 4 || factory_until || idle >= IDLE_POLL_MS - 100 ? 100 : IDLE_POLL_MS - idle;
  }
  if (!wait_for_poll || !wanted || ending || (dipo_st.stream && wait_for_poll != WAIT_PICTURE)) return 4;
  u32 elapsed = GetTickCount() - looked;
  if (elapsed >= ACTIVE_POLL_MS) return 0;
  u32 left = ACTIVE_POLL_MS - elapsed;
  return wait_for_poll == WAIT_PICTURE && left > PICTURE_WAIT_MS ? PICTURE_WAIT_MS : left;
}

static int playing_undisturbed(u32 now)
{
  return is_requested() && carplay_live == CARPLAY_LIVE_ACTIVE && usb_phase == USB_OFF &&
         !camera_back && !layout_pending && !touch_pending && !decoder_failed &&
         gl_view_context_ready() && ring_wakes_worker() && !dipo_ipc_news(now);
}

static void worker_wait(int ready, int wait_for_poll, u32 looked)
{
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
  for (int wait_for_poll = 0, resume_picture = 0;; worker_wait(ready, wait_for_poll, looked)) {
    resume_picture = 0;
    wait_for_poll = WAIT_SHORT;
    u32 now = GetTickCount();
    if (refused && ready && !active && !draining && !ending && now - retry_from >= (retry_ms ? retry_ms : RETRY_MS)) {
      stuck = decoder_stopped() != 1 ? CARPLAY_FAULT_DECODER : cluster_released() ? 0 : CARPLAY_FAULT_CLUSTER;
      if (stuck || gl_view_state < 0 || !dipo_poll(1, 0) || !dipo_restore_touch_rects() || !dipo_free_display() ||
          (dipo_resized && !restore_sizes(&rival))) try_later();
      else {
        dipo_clear_connect();
        refused = dipo_resized = 0;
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
    if (rival) {
      wanted = 0;
      map_end();
    }
    if (gl_view_state < 0) {
      refused = 1;
      carplay_link = CARPLAY_LINK_CLOSED;
      wanted = 0;
    }
    if (active && (!wanted || ending)) {
      u32 status;
      if (!in_full && dipo_read(DIPO_STATUS, &status, 4) && status == SAID_CAMERA) {
        camera_source = dipo_st;
        __sync_bool_compare_and_swap(&camera_back, CAMERA_NONE, CAMERA_ON);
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
      if (!adapter || ending || carplay_h != FULL_H) ring_set_all_policy();
      dipo_clear_connect();
      active = 0;
      adapter_held = now ? now : 1u;
    }
    if (dipo_resized && (ending || rival || (!active && carplay_fault()))) give_back_sizes(ready, &rival);
    if (factory_until && !active) {
      if (!ready || rival || refused || ending || wanted || carplay_busy || (int)(factory_until - now) <= 0)
        factory_until = 0;
      else if (allow_factory()) {
        dipo_resume_factory(&usb_source, allow_factory);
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
        mark_restore_failed();
        draining = 0;
      } else if (done) draining = 0;
    }
    if (!draining) draining_disconnect = 0;
    if (release_after_loss) {
      if (draining) continue;
      release_after_loss = 0;
      if (carplay_live != CARPLAY_LIVE_RESTORE_FAILED) dipo_release_owner();
    }
    if (ending) {
      if (active || draining) continue;
      leave_adapter();
      pinch_close();
      map_end();
      dipo_close();
      dipo_release_owner();
      ending = 2;
      return 0;
    }
    if (rival) {
      if (draining) continue;
      leave_adapter();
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
        try_later();
        carplay_live = CARPLAY_LIVE_NO_TOUCH;
        continue;
      }
      active = 1;
      looked = now - 250;
    }
    dipo_state before_poll;
    int recheck = 0, polled;
poll_again:
    polled = 0;
    if ((usb_phase == USB_PROMPT && dipo_st.session == 2 && dipo_u32(DIPO_SESSION) != 2) ||
        ((usb_waiting() || usb_phase == USB_ASKED) && !dipo_st.stream &&
         dipo_u32(dipo_st.screen + 0x1C) != OWNER_PHONE)) looked = now - 250;
    if (recheck || (active && dipo_ipc_news(now)) || now - looked >= ((active || !ready || camera_back >= CAMERA_OVER || adapter_returns(now)) ? ACTIVE_POLL_MS : 250u)) {
      looked = now;
      if (!ready) {
        if (dipo_is_alive()) dipo_poll_cover();
        if (searched && now - searched < SEARCH_MS) continue;
        searched = now | 1u;
        if (carplay_link == CARPLAY_LINK_UNSUPPORTED) continue;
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
      if (dipo_st.session <= 2) phone_left = 0;
      else if (!recheck && before_poll.session <= 2) retry_ms = 0;
    }
    pinch_poll(now);
    map_poll(now);
observed:
    if (usb_phase == USB_EARLY && usb_source.session == 3 && dipo_st.session == 4)
      usb_source.session = 4;
    if (usb_phase == USB_EARLY && carplay_busy) yield_usb();
    if (usb_waiting()) {
      if (!allow_prevention() || !same_identity(&usb_source) || dipo_st.status != usb_source.status ||
          (dipo_st.owner != OWNER_CAR && dipo_st.owner != OWNER_PHONE) ||
          now - usb_started >= (usb_phase == USB_GAP ? USB_GAP_MS : USB_CONNECT_MS)) {
        yield_usb();
        try_later();
        continue;
      }
    } else if (usb_phase == USB_ASKED || usb_phase == USB_LOADING || usb_phase == USB_ADOPTING) {
      if (!allow_prevention() || !same_identity(&usb_source) || dipo_st.status != usb_source.status ||
          (dipo_st.owner != OWNER_CAR && dipo_st.owner != OWNER_PHONE) ||
          now - usb_started >= (usb_phase == USB_ASKED ? USB_ANSWER_MS : USB_CONNECT_MS)) {
        if (usb_phase == USB_ADOPTING) try_later();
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
      if (dipo_prevent_takeover(allow_prevention, DIPO_USB_CONNECT) != 1 && usb_waiting()) {
        try_later();
        continue;
      }
    }
    if (polled) {
      if ((!active || carplay_busy) && carplay_link > 0 && !ending && !carplay_fault()) offer_sizes(&before_poll);
      if (adapter) hold_adapter(now);
      if (camera_back || shown || is_requested() || retry_ms) track_camera(now);
      if (live_open) ring_on_poll(active, dipo_st.stream);
      if (active && gl_view_context_ready()) dipo_track_connect(now, usb_phase == USB_PROMPT || usb_phase == USB_EARLY);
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
      carplay_live = CARPLAY_LIVE_PAUSED;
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
      int sz = dipo_apply_sizes(DIPO_SIZES_ON, is_requested(), recheck);
      if (sz == DIPO_COVERED) goto observed;
      if (sz == DIPO_UNAVAILABLE) goto unavailable;
      if (sz == DIPO_SIZE_RETRY) {
        looked = now - 250;
        continue;
      }
      if (sz < 0) {
        refused = 1;
        carplay_link = CARPLAY_LINK_CLOSED;
        try_later();
        continue;
      }
      carplay_size = sz;
      if (dipo_st.session <= 1) usb_started = now;
      if (dipo_st.session <= 2 && sz == 2) usb_phase = USB_PROMPT;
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
        try_later();
        carplay_live = CARPLAY_LIVE_NO_RING;
        continue;
      }
      int guarded = dipo_prevent_takeover(allow_prevention, DIPO_USB_CONNECT);
      if (guarded != 1) {
        ring_set_all_policy();
        if (guarded == DIPO_COVERED && !dipo_connect_ready(now)) {
          carplay_live = CARPLAY_LIVE_ASKING;
          wait_for_poll = WAIT_POLL;
        } else try_later();
        continue;
      }
      usb_started = now;
      usb_source = dipo_st;
      usb_phase = USB_EARLY;
    }
    int unkeyed = !live_open && adapter && dipo_st.stream && usb_phase == USB_OFF;
    int adopting = unkeyed || (usb_waiting() && dipo_st.stream);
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
      carplay_live = CARPLAY_LIVE_ASKING;
      if (!usb_waiting() && !ring_open()) {
        try_later();
        end_session(CARPLAY_LIVE_NO_RING);
        continue;
      }
      if (!decoder_prepare()) {
        try_later();
        end_session(CARPLAY_LIVE_NO_DECODER);
        continue;
      }
      live_open = 1;
    }
    if (dipo_taken && dipo_st.status != dipo_prev_status) {
      dipo_taken = 0;
      tries = 0;
      changed = now;
      carplay_live = CARPLAY_LIVE_ASKING;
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
      if (is_requested()) carplay_live = CARPLAY_LIVE_PAUSED;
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
          carplay_live = CARPLAY_LIVE_PAUSED;
          looked = now - 250;
          continue;
        }
      }
      if (!allow_display_claim()) continue;
      __sync_bool_compare_and_swap(&camera_back, CAMERA_OVER, CAMERA_TAKEN);
      int claim = adopting && dipo_st.owner == OWNER_PHONE ? dipo_adopt_display(allow_display_claim) :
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
          try_later();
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
          carplay_live = CARPLAY_LIVE_PAUSED;
          looked = now - 250;
          continue;
        }
        try_later();
        live_open = 0;
        end_session(tries > 3 ? CARPLAY_LIVE_NO_PICTURE : CARPLAY_LIVE_NO_ANSWER);
        continue;
      }
      usb_stopping = 0;
      if (usb_waiting()) {
        usb_adopted_gap = usb_phase == USB_GAP;
        usb_phase = adopting ? USB_ADOPTING : USB_ASKED;
        usb_started = GetTickCount();
        if (adopting) adapter = 1;
      } else if (tries == 1 && !lent && !dipo_st.stream && allow_prevention() &&
                 (dipo_st.status == SAID_OTHER || dipo_st.status == SAID_MEDIA) &&
                 (dipo_st.session == 3 || dipo_st.session == 4)) {
        usb_source = dipo_st;
        usb_started = GetTickCount();
        usb_phase = USB_ASKED;
      } else usb_phase = USB_OFF;
      lent = 0;
      if (unkeyed) goto restart;
      since = decoded_at = GetTickCount();
      decoded = decoder_frames;
      resuming = adapter && !adopting && dipo_st.stream && !ring_needs_sps();
      if (!resuming) {
        covered_at = 0;
        decoder_set_cover_ts(0);
        ring_mark_fresh_key();
      }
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
        try_later();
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
      }
      carplay_live = CARPLAY_LIVE_ACTIVE;
      if (now - since > 5000) tries = retry_ms = 0;
    }
    if (decoder_failed) {
      try_later();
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
        live_open = lent = resuming = 0;
        end_session(CARPLAY_LIVE_ASKING);
        looked = now - 250;
        continue;
      }
      try_later();
      continue;
    }
    usb_stopping = 0;
    if (dipo_st.owner == OWNER_CAR && decoded_at != since && now - since > 1500) {
owner_lost:
      phone_left = 1;
      wanted = retry_ms = 0;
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
        try_later();
        continue;
      }
      usb_phase = USB_OFF;
      if (first_timeout || stalled_decode) decoder_fallback_if_stalled();
restart:
      if (!dipo_release_display(DIPO_RETRY)) {
        live_open = 0;
        end_session(CARPLAY_LIVE_RESTORE_FAILED);
        continue;
      }
      changed = now;
      carplay_w = 0;
      carplay_live = CARPLAY_LIVE_ASKING;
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
  worker_started = sys_spawn_thread(carplay_worker, 128 * 1024, 249);
}

void carplay_enable(void)
{
  if (shell_ready) return;
  if (!worker_started) worker_started = sys_spawn_thread(carplay_worker, 128 * 1024, 249);
  if (!worker_started || !touch_start(&ending, &live_since)) return;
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
