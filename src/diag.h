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

#if IPLAYVIEW_DIAG

void diag_init(void);
u64 diag_now(void);
int diag_mirror_disabled(void);
void diag_session_begin(void);
void diag_session_end(int reason);
void diag_flush(void);
void diag_reset_intervals(void);
void diag_mirror_reset_interval(void);
void diag_set_size(int w, int h);
void diag_set_mirror_mode(int mode);

void diag_on_frame_arrive(u64 arrive_t, u32 ring_superseded);
void diag_on_decode_feed(u64 arrive_t, u64 feed_t);
void diag_on_decode_out(u64 arrive_t, u64 feed_t, u64 dec_out_t);
void diag_on_gl_draw(u64 arrive_t, u64 dec_out_t, u64 enter_t, u64 submit_t, u64 exit_t, int is_fresh);
void diag_on_mirror_flip(u64 arrive_t, u64 dec_out_t, u64 conv_start_t, u64 conv_end_t, u64 flip_done_t);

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
static inline void diag_on_gl_draw(u64 arrive_t, u64 dec_out_t, u64 enter_t, u64 submit_t, u64 exit_t, int is_fresh)
{
  (void)arrive_t; (void)dec_out_t; (void)enter_t; (void)submit_t; (void)exit_t; (void)is_fresh;
}
static inline void diag_on_mirror_flip(u64 arrive_t, u64 dec_out_t, u64 conv_start_t, u64 conv_end_t, u64 flip_done_t)
{
  (void)arrive_t; (void)dec_out_t; (void)conv_start_t; (void)conv_end_t; (void)flip_done_t;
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
