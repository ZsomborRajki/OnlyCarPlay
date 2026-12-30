#pragma once
#include <ihu/ihu.h>
#include "types.h"
#include "diag.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef struct { int raw[8]; } sys_lock;

#define sys_lock_init(l) InitializeCriticalSection(l)
#define sys_lock_enter(l) EnterCriticalSection(l)
#define sys_lock_leave(l) LeaveCriticalSection(l)

extern wchar_t g_base_dir[260];
extern const wchar_t *g_data_dir;
extern void *(*sys_copy)(void *, const void *, size_t);

void sys_init(void);
void sys_zero(void *dst, size_t n);
void sys_touch_stack(int pages);
int sys_spawn_thread(DWORD (*fn)(void *), void *arg, DWORD stack, int prio);
HANDLE sys_load_dll(const char *name);
void *sys_sym(HANDLE dll, const char *name);
#if IPLAYVIEW_DIAG || IPLAYVIEW_GRAPHICS_DIAG
enum { REPORT_IDLE, REPORT_BUSY, REPORT_SAVED, REPORT_NO_DRIVE, REPORT_NOT_READY, REPORT_FAILED };
u32 report_snapshot(const char **data);
int report_status(void);
void report_export(void);
#endif
int sys_write_file(const wchar_t *path, const void *data, DWORD n);

enum {
  FULL_X = 10,
  FULL_Y = 56,
  FULL_W = 748,
  FULL_H = 856
};

enum {
  CARPLAY_LINK_RIVAL = -3,
  CARPLAY_LINK_UNSUPPORTED = -2,
  CARPLAY_LINK_CLOSED = -1,
  CARPLAY_LINK_NONE = 0,
  CARPLAY_LINK_READY = 1,
  CARPLAY_LINK_PHONE = 2
};

enum {
  CARPLAY_LIVE_NO_TOUCH = -7,
  CARPLAY_LIVE_RESTORE_FAILED = -6,
  CARPLAY_LIVE_INTERRUPTED = -5,
  CARPLAY_LIVE_NO_DECODER = -4,
  CARPLAY_LIVE_NO_PICTURE = -3,
  CARPLAY_LIVE_NO_ANSWER = -2,
  CARPLAY_LIVE_NO_RING = -1,
  CARPLAY_LIVE_IDLE = 0,
  CARPLAY_LIVE_ASKING = 1,
  CARPLAY_LIVE_ACTIVE = 2,
  CARPLAY_LIVE_PAUSED = 3
};

extern volatile int carplay_link;
extern volatile int carplay_size;
extern volatile int carplay_busy;
extern volatile int carplay_live;
extern volatile int carplay_x, carplay_y, carplay_w, carplay_h;

void carplay_start(void);
void carplay_enable(void);
int carplay_requested(void);
int carplay_stopping(void);
int carplay_is_connecting(void);
int carplay_is_showing(void);
int carplay_touch_ready(void);
void carplay_set_wanted(int on);
void carplay_set_layout_pending(int covered, int changing);
void carplay_set_layout(int full_view, unsigned layout);
int carplay_camera_over(void);
int carplay_take_camera_return(void);
int carplay_lends(int full_phone);
int carplay_factory_layout(void);
int carplay_usb_reconnecting(void);
int carplay_usb_preventing(void);
void carplay_touch_press(u32 point);
int carplay_can_reset(void);
int carplay_resetting(void);
void carplay_reset(void);
int carplay_shutdown(void);

enum {
  DECODER_COPY_STOP_MS = 4000,
  DECODER_STOP_MS = 8500
};

extern volatile int decoder_failed;
extern volatile unsigned decoder_frames;
extern void (*volatile decoder_on_frame)(void);

enum {
  DECODER_MAX_DIRECT = 32
};

int decoder_prepare(void);
typedef struct {
  const u8 *data;
  int idx, count, stride, rows;
  u32 gen;
#if IPLAYVIEW_DIAG
  u64 arrive_t;
  u64 dec_out_t;
  int is_fresh;
#endif
} decoder_image;
void decoder_release_gl(int ok, int gpu_slot);
void decoder_direct_gpu_done(u32 gen, u32 mask);
void decoder_copy_uncached(u8 *dst, const u8 *src, u32 len);
void decoder_watch_output(void);
void decoder_fallback_if_stalled(void);
int decoder_start(int w, int h, int crop_x, int crop_y, int crop_w, int crop_h);
#if IPLAYVIEW_DIAG
void decoder_push_at(const u8 *data, u32 len, u32 ts, int is_idr, int has_config, u32 prior_len, u64 arrive_t);
#else
void decoder_push(const u8 *data, u32 len, u32 ts, int is_idr, int has_config, u32 prior_len);
#endif
int decoder_room(void);
int decoder_backlog(void);
void decoder_set_cover_ts(u32 ts);
int decoder_latest_frame(u32 *seq, u32 *ts);
void decoder_stop(void);
int decoder_stopped(void);
int decoder_take_gl(int *w, int *h, decoder_image *image);
int gl_view_init(void);
int gl_view_context_ready(void);
#if IPLAYVIEW_GRAPHICS_DIAG
int gl_view_can_play(void);
#endif
void gl_view_place(int x, int y, int w, int h);
void gl_view_set_visible(int visible);
void gl_view_invalidate(void);
void gl_view_draw(void);
void gl_view_poll_direct(void);
int gl_view_needs_release(void);
int gl_view_release_direct(void);
void gl_view_shutdown(void);
extern volatile int gl_view_state;

void map_rows_to_bgra(u32 *dst0, u32 *dst1, const u8 *y0, const u8 *y1, const u8 *u, const u8 *v, int count);

void cluster_init(void);
void cluster_wake(void);
void cluster_disconnect(void);
void cluster_emergency_restore(void);
int cluster_released(void);
int cluster_shutdown(u32 start);

#ifdef __cplusplus
}
#endif
