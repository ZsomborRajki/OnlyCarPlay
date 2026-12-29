#pragma once
#include <ihu/ihu.h>
#include "types.h"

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
int sys_write_file(const wchar_t *path, const void *data, DWORD n);

enum {
  FULL_X = 10,
  FULL_Y = 56,
  FULL_W = 748,
  FULL_H = 856
};

enum {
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
extern volatile int carplay_overlay;
extern volatile int carplay_x, carplay_y, carplay_w, carplay_h;

void carplay_start(void);
int carplay_requested(void);
int carplay_stopping(void);
int carplay_is_showing(void);
void carplay_set_wanted(int on);
void carplay_set_overlay(int open);
void carplay_set_layout_pending(int pending);
void carplay_set_layout(int full_view, int tile_or_hidden);
int carplay_camera_return_ready(void);
void carplay_touch_press(void);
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
  DECODER_CFG_SPS = 1,
  DECODER_CFG_PPS = 2
};

enum {
  DECODER_DIRECT_OFF = 0,
  DECODER_DIRECT_PROBE = 1,
  DECODER_DIRECT_ALL = 2,
  DECODER_MAX_DIRECT = 32
};

int decoder_prepare(void);
void decoder_set_direct_enabled(int on);
int decoder_direct_buffers(u8 **data, int *stride, int *rows, u32 *gen);
void decoder_set_direct_mode(int mode, u32 gen);
int decoder_direct_held(void);
void decoder_copy_uncached(u8 *dst, const u8 *src, u32 len);
void decoder_start(int w, int h, int crop_x, int crop_y, int crop_w, int crop_h);
void decoder_push(const u8 *data, u32 len, u32 ts, int kind, int cfg_mask);
void decoder_push_key(const u8 *cfg, u32 cfg_len, const u8 *idr, u32 idr_len, u32 ts, int cfg_mask, int idr_cfg_mask);
int decoder_room(void);
int decoder_frame_since(u32 since);
void decoder_set_cover_ts(u32 ts);
void decoder_stop(void);
int decoder_stopped(void);
const u8 *decoder_take_gl(const u8 **uv, int *w, int *h, int *fresh, int *direct_idx);
const u8 *decoder_take_mirror(const u8 **uv, int *w, int *h, int *stride, u32 *seq);
void decoder_release_mirror(void);

int gl_view_init(void);
void gl_view_place(int x, int y, int w, int h);
void gl_view_draw(void);
int gl_view_needs_release(void);
void gl_view_release_direct(void);
void gl_view_shutdown(void);
extern volatile int gl_view_state;

void nv12_row_to_bgra(u32 *dst, const u8 *y, const u8 *uv, int count);

void cluster_init(void);
void cluster_emergency_restore(void);
void cluster_set_enabled(int on);
int cluster_status(void);
void cluster_set_mode(int mode);
int cluster_get_mode(void);
void cluster_set_trim(int trim);
int cluster_get_trim(void);
int cluster_shutdown(void);

#ifdef __cplusplus
}
#endif
