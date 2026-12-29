#include "dipo.h"

volatile int carplay_link;
volatile int carplay_size;
volatile int carplay_busy;
volatile int carplay_live;
volatile int carplay_overlay;
volatile int carplay_x, carplay_y, carplay_w, carplay_h;

enum {
  SETTLE_MS = 60000,
  SEARCH_MS = 2000,
  CAM_NONE = 0,
  CAM_ACTIVE = 1,
  CAM_CLEARED = 2,
  CAM_READY = 3,
  CAM_CLEAR_MS = 500,
  CAM_GRANT_MS = 5000
};

static volatile int wanted, in_full, active, ending, draining, reset_pending;
static volatile int cam_state, layout_pending;
static volatile u32 live_since;
static int refused, release_after_loss;
static u32 drain_started, cam_cleared_at, try_started_at;
static wchar_t try_marker_path[300];

static int is_requested(void) { return wanted && in_full && !ending; }
int carplay_is_showing(void) { return is_requested() && !draining && !carplay_busy && carplay_live == CARPLAY_LIVE_ACTIVE; }
int carplay_requested(void) { return wanted; }
int carplay_stopping(void) { return draining || (active && !wanted); }
void carplay_set_layout_pending(int pending)
{
  layout_pending = pending;
  if (!pending) ring_wake();
}
void carplay_set_overlay(int open)
{
  int next = open ? 1 : 0;
  if (carplay_overlay && !next) touch_on_overlay_closed();
  __atomic_store_n(&carplay_overlay, next, __ATOMIC_RELEASE);
}
void carplay_touch_press(void) { touch_on_press(); }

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

static void update_camera(u32 now)
{
  if (carplay_link != CARPLAY_LINK_PHONE || !dipo_st.screen || !dipo_st.input ||
      dipo_st.input != dipo_owned_input || dipo_pending_echo || decoder_failed) {
    cam_state = CAM_NONE;
  } else if (dipo_st.status == SAID_CAMERA) {
    if (cam_state || (dipo_taken && carplay_live == CARPLAY_LIVE_ACTIVE)) cam_state = CAM_ACTIVE;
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
}

int carplay_camera_return_ready(void)
{
  if (cam_state != CAM_READY || in_full || layout_pending || !wanted || !active || ending || draining || carplay_busy) return 0;
  u32 sess = dipo_u32(DIPO_SESSION);
  return (sess == 3 || sess == 4) && dipo_u32(DIPO_STATUS) == SAID_CARPLAY;
}

static void mark_restore_failed(void)
{
  wanted = 0;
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
  int restored = dipo_restore_touch_rects();
  int released = dipo_release_display();
  if (!restored || !released || reason == CARPLAY_LIVE_RESTORE_FAILED) mark_restore_failed();
  else carplay_live = reason;
  carplay_w = 0;
  ring_reset_stream();
}

static void finish_request(int ready)
{
  cam_state = CAM_NONE;
  ring_set_all_policy();
  if (dipo_resized && (!ready || !dipo_poll(refused) || dipo_apply_sizes(0, 0) != 0)) mark_restore_failed();
  else carplay_size = 0;
  dipo_resized = 0;
  active = 0;
}

static void handle_dipo_lost(int *ready, int *live_open, int *lent, int *displaced)
{
  int used_ipc = ring_is_open() || dipo_ipc_used();
  int uncertain = dipo_reset_after_loss(active);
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
    end_session(CARPLAY_LIVE_IDLE);
  }
  if (uncertain) carplay_live = CARPLAY_LIVE_RESTORE_FAILED;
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

static int rival_at_transition(u32 now, u32 *searched)
{
  if (*searched == now) return 0;
  *searched = now;
  return dipo_rival_running();
}

static int can_reclaim_display(void)
{
  u32 owner = 0;
  return (dipo_st.owner == OWNER_CAR || (cam_state && dipo_st.owner == OWNER_LENT)) &&
         dipo_st.screen && dipo_st.input &&
         dipo_u32(DIPO_SCREEN) == dipo_st.screen &&
         dipo_read(dipo_st.screen + 0x1C, &owner, 4) && owner == dipo_st.owner &&
         dipo_u32(DIPO_INPUT) == dipo_st.input && dipo_u32(dipo_st.input + 0x38) == 1 &&
         is_requested() && dipo_u32(DIPO_STATUS) == SAID_CARPLAY;
}

static int resume_after_pause(int *lent, u32 changed, u32 covered_at, u32 *since, u32 *decoded, u32 *decoded_at, u32 *given)
{
  *decoded = decoder_frames;
  int resumed = decoder_frame_since(covered_at + 1);
  dipo_taken = dipo_release_pending = 1;
  dipo_prev_status = SAID_CARPLAY;
  *since = *decoded_at = changed;
  *given = ring_frames_in();
  *lent = 0;
  return resumed;
}

static int sync_touch_and_size(u32 now, u32 *looked)
{
  const u32 rect[4] = { (u32)carplay_x, (u32)carplay_y, (u32)carplay_w, (u32)carplay_h };
  if (dipo_u32(DIPO_STATUS) != dipo_prev_status) {
    carplay_live = CARPLAY_LIVE_PAUSED;
    *looked = now - 250;
    return 0;
  }
  if (carplay_size != (carplay_h == FULL_H ? 2 : 1)) {
    int sz = dipo_apply_sizes(1, is_requested());
    if (sz == DIPO_SIZE_RETRY) {
      if (is_requested()) carplay_live = CARPLAY_LIVE_PAUSED;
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
  int placed = dipo_place_touch_rects(rect, is_requested());
  if (placed < 0) {
    if (is_requested()) carplay_live = CARPLAY_LIVE_PAUSED;
    *looked = now - 250;
    return 0;
  }
  if (!placed) {
    refused = 1;
    carplay_link = CARPLAY_LINK_CLOSED;
    wanted = 0;
    return 0;
  }
  return 1;
}

static DWORD carplay_worker(void *unused)
{
  u32 looked = 0, changed = 0, covered_at = 0, since = 0, tries = 0, decoded = 0, decoded_at = 0, given = 0, searched = 0;
  u32 resume_retry = 0;
  int rival = 0;
  int ready = 0, live_open = 0, lent = 0, displaced = 0, was_busy = 0;
  (void)unused;
  sys_touch_stack(8);
  for (;; ring_wait((draining || reset_pending) ? 10 : (ready && (active || wanted)) ? 4 : 100)) {
    u32 now = GetTickCount();
    if (reset_pending) {
      reset_pending = 0;
      if (carplay_can_reset() && dipo_poll(0)) {
        refused = 0;
        dipo_pending_echo = 0;
        carplay_live = CARPLAY_LIVE_IDLE;
        carplay_size = 0;
        dipo_poll(0);
      }
    }
    int activating = ready && !refused && !draining && !active && is_requested();
    if (ready && !refused && !rival && !ending && !draining && (activating || now - searched >= SEARCH_MS)) {
      searched = now;
      rival = dipo_rival_running();
    }
    if (rival) wanted = 0;
    if (active && gl_view_state < 0) {
      refused = 1;
      carplay_link = CARPLAY_LINK_CLOSED;
      wanted = 0;
    }
    if (active && (!wanted || ending)) {
      if (live_open) {
        live_open = 0;
        end_session(CARPLAY_LIVE_IDLE);
      }
      if (carplay_live > 0) carplay_live = CARPLAY_LIVE_IDLE;
      lent = displaced = was_busy = 0;
      covered_at = 0;
      finish_request(ready);
    }
    int wait_cluster = (rival || release_after_loss) && !cluster_released();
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
      } else if (done) {
        draining = 0;
      }
    }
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
    int polled = 0;
    int away = active && !in_full;
    if (away != displaced || now - looked >= ((active || !ready) ? 40u : 250u)) {
      looked = now;
      if (!ready) {
        if (dipo_is_alive()) dipo_poll_cover(1);
        if (searched && now - searched < SEARCH_MS) continue;
        searched = now | 1u;
        if (carplay_link < 0 && carplay_link != CARPLAY_LINK_RIVAL) continue;
        int link = dipo_attach();
        if (link <= 0) {
          carplay_link = link;
          continue;
        }
        ready = dipo_poll(refused);
        if (!ready) handle_dipo_lost(&ready, &live_open, &lent, &displaced);
        continue;
      }
      if (!dipo_poll(refused)) {
        handle_dipo_lost(&ready, &live_open, &lent, &displaced);
        was_busy = 0;
        covered_at = 0;
        continue;
      }
      polled = 1;
      ring_on_poll(active, dipo_st.stream);
    }
    if (!ready || !active || !wanted || ending || draining) continue;
    if (polled) update_camera(now);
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
      carplay_live = CARPLAY_LIVE_PAUSED;
      if (live_open && polled && !dipo_st.stream) ring_discard();
      else if (live_open && dipo_st.stream &&
               ((!carplay_busy && dipo_st.status == SAID_CARPLAY) || can_pump_popup(live_open, away))) {
        ring_pump(now);
      }
      continue;
    }
    if (!is_requested()) continue;
    if (carplay_live == CARPLAY_LIVE_PAUSED) {
      if (lent && rival_at_transition(now, &searched)) {
        rival = 1;
        wanted = 0;
        continue;
      }
      carplay_live = live_open ? CARPLAY_LIVE_ASKING : CARPLAY_LIVE_IDLE;
    }
    if (polled) {
      int sz = dipo_apply_sizes(1, is_requested());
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
    }
    if (carplay_link != CARPLAY_LINK_PHONE) {
      if (live_open) {
        live_open = 0;
        end_session(CARPLAY_LIVE_IDLE);
      }
      lent = 0;
      continue;
    }
    if (!live_open) {
      tries = 0;
      changed = now - 1000;
      dipo_taken = 0;
      carplay_live = CARPLAY_LIVE_ASKING;
      if (!ring_open()) {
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
      carplay_live = CARPLAY_LIVE_ASKING;
    }
    int resuming = !dipo_taken && lent && dipo_st.status == SAID_CARPLAY;
    int reclaim = resuming && (!resume_retry || (int)(now - resume_retry) >= 0) && can_reclaim_display();
    int stream_ready = resuming && dipo_st.stream && !ring_needs_sps() && !ring_was_lost();
    int due = (dipo_st.status == SAID_MEDIA || dipo_st.status == SAID_OTHER)
                  ? (now - changed > 500)
                  : (dipo_st.status == SAID_CARPLAY && now - changed > 3000);
    if (!dipo_taken && (due || reclaim || (stream_ready && dipo_st.owner)) && rival_at_transition(now, &searched)) {
      rival = 1;
      wanted = 0;
      continue;
    }
    if (reclaim) {
      if (can_reclaim_display() && dipo_write_u32(dipo_st.screen + 0x1C, OWNER_PHONE)) dipo_st.owner = OWNER_PHONE;
      else resume_retry = now + 250;
    }
    int resumed = 0;
    if (stream_ready && dipo_st.owner) {
      resumed = resume_after_pause(&lent, changed, covered_at, &since, &decoded, &decoded_at, &given);
    }
    if (!dipo_taken && due) {
      if (dipo_st.status == SAID_CARPLAY && dipo_st.stream) {
        lent = 0;
        changed = now;
        if (tries++ < 3 && dipo_notify_screen(SAID_OTHER, SAID_CARPLAY, is_requested) && dipo_wait_status(SAID_OTHER)) continue;
        if (!is_requested()) continue;
        u32 cur_st = 0;
        if (dipo_read(DIPO_STATUS, &cur_st, 4) && !dipo_status_available(cur_st)) {
          lent = 1;
          tries = 0;
          carplay_live = CARPLAY_LIVE_PAUSED;
          looked = now - 250;
          continue;
        }
      }
      if (tries++ >= 3 || !dipo_claim_display(is_requested)) {
        if (!is_requested()) continue;
        u32 cur_st = 0;
        if (dipo_read(DIPO_STATUS, &cur_st, 4) && !dipo_status_available(cur_st)) {
          dipo_taken = dipo_own_status = 0;
          lent = 1;
          changed = now;
          tries = 0;
          carplay_live = CARPLAY_LIVE_PAUSED;
          looked = now - 250;
          continue;
        }
        wanted = 0;
        live_open = 0;
        end_session(tries > 3 ? CARPLAY_LIVE_NO_PICTURE : CARPLAY_LIVE_NO_ANSWER);
        continue;
      }
      lent = 0;
      covered_at = 0;
      decoder_set_cover_ts(0);
      since = decoded_at = GetTickCount();
      decoded = decoder_frames;
      ring_mark_fresh_key();
      given = ring_frames_in();
      continue;
    }
    ring_pump(now);
    if (!dipo_taken || !is_requested()) continue;
    int fresh = resumed || decoder_frames != decoded;
    if (carplay_w && (polled || (fresh && carplay_live != CARPLAY_LIVE_ACTIVE))) {
      if (!sync_touch_and_size(now, &looked)) continue;
    }
    if (fresh && carplay_w && !ring_needs_sps()) {
      decoded = decoder_frames;
      decoded_at = now;
      given = ring_frames_in();
      if (carplay_live != CARPLAY_LIVE_ACTIVE) {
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
      wanted = 0;
      live_open = 0;
      end_session(CARPLAY_LIVE_IDLE);
      continue;
    }
    int retry_stream = ring_was_lost() ||
                       (decoded_at != since && !dipo_st.stream && dipo_st.owner == OWNER_PHONE) ||
                       (decoded_at == since && now - since > 12000) ||
                       (ring_frames_in() - given > 20 && now - decoded_at > 3000);
    if (retry_stream) {
      if (!dipo_release_display()) {
        live_open = 0;
        end_session(CARPLAY_LIVE_RESTORE_FAILED);
        continue;
      }
      changed = now;
      carplay_w = 0;
      carplay_live = CARPLAY_LIVE_ASKING;
    }
  }
  return 0;
}

void carplay_start(void)
{
  dipo_init();
  ring_init();
  if (!touch_start(&ending, &live_since) || !sys_spawn_thread(carplay_worker, 0, 128 * 1024, 249)) {
    carplay_link = CARPLAY_LINK_CLOSED;
    ending = 2;
  }
}

void carplay_set_wanted(int on)
{
  if (on && (wanted || !in_full || carplay_link <= 0 || carplay_stopping() || ending)) return;
  if (on && carplay_live < 0) carplay_live = CARPLAY_LIVE_IDLE;
  wanted = on;
  ring_wake();
}

void carplay_set_layout(int full_view, int tile_or_hidden)
{
  if (full_view && !in_full && !active && dipo_pending_echo == SAID_OTHER) dipo_pending_echo = 0;
  if (!full_view && wanted) {
    u32 st = 0;
    int interrupted = cam_state || (in_full && carplay_live == CARPLAY_LIVE_ACTIVE && dipo_read(DIPO_STATUS, &st, 4) && st == SAID_CAMERA);
    if (!tile_or_hidden || !interrupted) wanted = 0;
  }
  in_full = full_view;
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
  if (ending != 2) {
    wanted = 0;
    ending = 1;
    ring_wake();
    for (u32 t = GetTickCount(); ending != 2 && GetTickCount() - t < 24000; ) Sleep(20);
  }
  return ending == 2 && carplay_live != CARPLAY_LIVE_RESTORE_FAILED && decoder_stopped() == 1;
}
