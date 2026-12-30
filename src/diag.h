#pragma once
#include "types.h"

#ifdef __cplusplus
extern "C" {
#endif

enum {
  DIAG_MIRROR_UNKNOWN = 0,
  DIAG_MIRROR_ON,
  DIAG_MIRROR_OFF_DIAG,
  DIAG_MIRROR_OFF_CLUSTER,
  DIAG_MIRROR_OFF_HELD,
  DIAG_MIRROR_OFF_FAILED
};

enum {
  DIAG_LAUNCH, DIAG_QT, DIAG_SHELL, DIAG_CLUSTER, DIAG_QML, DIAG_SHOW,
  DIAG_WORKER, DIAG_EVENT_LOOP, DIAG_FIRST_SWAP, DIAG_FULL_REQUEST,
  DIAG_FULL_VIEW, DIAG_SHUTDOWN, DIAG_EXIT,
  DIAG_USB_WAIT, DIAG_USB_CONNECTING, DIAG_USB_EARLY_LIVE, DIAG_USB_NATIVE,
  DIAG_USB_REQUEST, DIAG_USB_GRANT, DIAG_USB_EXPIRED, DIAG_USB_CANCEL,
  DIAG_DISCOVERY, DIAG_EARLY_PHONE
};

enum {
  RESTORE_INPUT_READ, RESTORE_INPUT_CHANGED, RESTORE_INPUT_RECT,
  RESTORE_THREAD_READ, RESTORE_THREAD_CHANGED, RESTORE_THREAD_RECT,
  RESTORE_DISCONNECT_UNCERTAIN, RESTORE_DISPLAY_IDENTITY, RESTORE_DISPLAY_READ,
  RESTORE_DISPLAY_OWNER, RESTORE_DISPLAY_STREAM, RESTORE_DISPLAY_HANDOFF,
  RESTORE_GRANT_TIMEOUT, RESTORE_GRANT_CHANGED, RESTORE_GRANT_UNANSWERED,
  RESTORE_CONNECT_MARK, RESTORE_SIZE, RESTORE_DIPO_LOST, RESTORE_RECLAIM,
  RESTORE_CLAIM, RESTORE_DECODER_FAILED, RESTORE_DECODER_TIMEOUT, RESTORE_CLUSTER_TIMEOUT
};

enum {
  DIAG_GL_WARMUP = 20,
  DIAG_LAYOUT_WILL = 30, DIAG_LAYOUT_DID, DIAG_LAYOUT_ORIGIN, DIAG_LAYOUT_SIZE,
  DIAG_LAYOUT_SECONDARY, DIAG_LAYOUT_VISIBILITY, DIAG_LOOP_EXIT, DIAG_LAYOUT_POLL,
  DIAG_SESSION_OPEN, DIAG_DISPLAY_CLAIM,
  DIAG_USB_SOURCE = 50, DIAG_USB_OWNER, DIAG_USB_IDENTITY,
  DIAG_USB_SETTLE, DIAG_USB_BURST, DIAG_USB_RETRY, DIAG_USB_RETRY_SKIP, DIAG_USB_BUFFER,
  DIAG_USB_RETRY_RESULT, DIAG_USB_RETRY_BOUNCE, DIAG_USB_HANDOFF_SIZE
};

#if IPLAYVIEW_DIAG

typedef struct {
  u32 enabled, writable, direct;
  u32 alignment_ok, query_ok, mapping_ok, protection_ok;
  u32 mod16, query_bytes, available, state, type, protect;
} diag_bgra_probe;

void diag_init(void);
void diag_checkpoint(unsigned stage);
void diag_handoff(unsigned event, unsigned from, unsigned to, unsigned reason);
void diag_restore_issue(unsigned issue);
void diag_disconnected(void);
u64 diag_now(void);
int diag_mirror_disabled(void);
void diag_session_begin(void);
void diag_session_end(int reason);
void diag_flush(void);
void diag_reset_intervals(void);
void diag_mirror_reset_interval(void);
void diag_set_size(int w, int h);
void diag_set_mirror_mode(int mode);
void diag_on_bgra_probe(unsigned index, const diag_bgra_probe *probe);

void diag_on_frame_arrive(u64 arrive_t, u32 ring_superseded);
void diag_on_decode_feed(u64 arrive_t, u64 feed_t);
void diag_on_decode_out(u64 arrive_t, u64 feed_t, u64 dec_out_t);
void diag_gl_post(void);
void diag_gl_callback(void);
void begin_render_wait(int *pending);
int finish_render_wait(int *pending, int rendered);
void diag_on_gl_draw(u64 arrive_t, u64 dec_out_t, u64 enter_t, u64 submit_t, u64 exit_t, int is_fresh);
void diag_on_mirror_flip(u64 arrive_t, u64 dec_out_t, u64 conv_start_t, u64 conv_end_t, u64 flip_done_t, int direct);

void diag_superseded_dec_queue(u32 count);
void diag_superseded_dec_batch(void);
void diag_superseded_gl(void);
void diag_superseded_mirror(u32 count);

void diag_skip_wait_sps(void);
void diag_skip_covered(void);
void diag_skip_gl_size(void);
void diag_skip_gl_probe(void);
void diag_mirror_cancelled(void);

void diag_fail_ring_invalid(void);
void diag_fail_ring_lost(void);
void diag_fail_dec_queue_full(void);
void diag_fail_dec_alloc(void);
void diag_fail_dec_feed(void);
void diag_fail_dec_omx_err(void);
void diag_fail_dec_incomplete(void);
void diag_fail_dec_refill(void);
void diag_fail_dec_open(void);
void diag_fail_gl_draw(void);
void diag_fail_mirror(void);
void diag_fail_mirror_open(void);

#else

static inline void diag_init(void) {}
static inline void diag_handoff(unsigned event, unsigned from, unsigned to, unsigned reason)
{
  (void)event;
  (void)from;
  (void)to;
  (void)reason;
}
static inline void diag_checkpoint(unsigned stage) { (void)stage; }
static inline void diag_restore_issue(unsigned issue) { (void)issue; }
static inline void diag_disconnected(void) {}
static inline u64 diag_now(void) { return 0; }
static inline int diag_mirror_disabled(void) { return 0; }
static inline void diag_session_begin(void) {}
static inline void diag_session_end(int reason) { (void)reason; }
static inline void diag_flush(void) {}
static inline void diag_reset_intervals(void) {}
static inline void diag_mirror_reset_interval(void) {}
static inline void diag_set_size(int w, int h) { (void)w; (void)h; }
static inline void diag_set_mirror_mode(int mode) { (void)mode; }

static inline void diag_on_frame_arrive(u64 arrive_t, u32 ring_superseded) { (void)arrive_t; (void)ring_superseded; }
static inline void diag_on_decode_feed(u64 arrive_t, u64 feed_t) { (void)arrive_t; (void)feed_t; }
static inline void diag_on_decode_out(u64 arrive_t, u64 feed_t, u64 dec_out_t) { (void)arrive_t; (void)feed_t; (void)dec_out_t; }
static inline void diag_gl_post(void) {}
static inline void diag_gl_callback(void) {}
static inline void begin_render_wait(int *pending) { __atomic_store_n(pending, 1, __ATOMIC_RELEASE); }
static inline int finish_render_wait(int *pending, int rendered)
{
  if (!rendered) return __atomic_exchange_n(pending, 0, __ATOMIC_ACQ_REL);
  __atomic_store_n(pending, 0, __ATOMIC_RELEASE);
  return 0;
}
static inline void diag_on_gl_draw(u64 arrive_t, u64 dec_out_t, u64 enter_t, u64 submit_t, u64 exit_t, int is_fresh)
{
  (void)arrive_t; (void)dec_out_t; (void)enter_t; (void)submit_t; (void)exit_t; (void)is_fresh;
}
static inline void diag_on_mirror_flip(u64 arrive_t, u64 dec_out_t, u64 conv_start_t, u64 conv_end_t, u64 flip_done_t, int direct)
{
  (void)arrive_t; (void)dec_out_t; (void)conv_start_t; (void)conv_end_t; (void)flip_done_t; (void)direct;
}

static inline void diag_superseded_dec_queue(u32 count) { (void)count; }
static inline void diag_superseded_dec_batch(void) {}
static inline void diag_superseded_gl(void) {}
static inline void diag_superseded_mirror(u32 count) { (void)count; }

static inline void diag_skip_wait_sps(void) {}
static inline void diag_skip_covered(void) {}
static inline void diag_skip_gl_size(void) {}
static inline void diag_skip_gl_probe(void) {}
static inline void diag_mirror_cancelled(void) {}

static inline void diag_fail_ring_invalid(void) {}
static inline void diag_fail_ring_lost(void) {}
static inline void diag_fail_dec_queue_full(void) {}
static inline void diag_fail_dec_alloc(void) {}
static inline void diag_fail_dec_feed(void) {}
static inline void diag_fail_dec_omx_err(void) {}
static inline void diag_fail_dec_incomplete(void) {}
static inline void diag_fail_dec_refill(void) {}
static inline void diag_fail_dec_open(void) {}
static inline void diag_fail_gl_draw(void) {}
static inline void diag_fail_mirror(void) {}
static inline void diag_fail_mirror_open(void) {}

#endif

#ifdef __cplusplus
}
#endif
