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
int sys_faulted(void);
void sys_touch_stack(int pages);
int sys_spawn_thread(DWORD (*fn)(void *), DWORD stack, int prio);
HANDLE sys_load_dll(const char *name);
void *sys_sym(HANDLE dll, const char *name);
void *sys_ipi(const char *name);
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
  CARPLAY_LIVE_NO_DECODER = -4,
  CARPLAY_LIVE_NO_PICTURE = -3,
  CARPLAY_LIVE_NO_ANSWER = -2,
  CARPLAY_LIVE_NO_RING = -1,
  CARPLAY_LIVE_IDLE = 0,
  CARPLAY_LIVE_ASKING = 1,
  CARPLAY_LIVE_ACTIVE = 2,
  CARPLAY_LIVE_PAUSED = 3
};

enum {
  CARPLAY_FAULT_PICTURE = 1,
  CARPLAY_FAULT_DECODER = 2,
  CARPLAY_FAULT_CLUSTER = 3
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
int carplay_covered(void);
int carplay_camera_over(void);
int carplay_take_camera_return(void);
int carplay_moved_by_message(void);
int carplay_lends(int full_phone);
int carplay_usb_reconnecting(void);
int carplay_usb_preventing(void);
int carplay_page_black(void);
int carplay_fault(void);
int carplay_shutdown(void);

enum {
  DECODER_COPY_STOP_MS = 4000,
  DECODER_STOP_MS = 8500
};

extern volatile int decoder_failed;
extern volatile unsigned decoder_frames;

enum {
  DECODER_MAX_DIRECT = 32
};

int decoder_prepare(void);
typedef struct {
  const u8 *data;
  int idx, stride, rows;
  u32 gen;
} decoder_image;
void decoder_release_gl(int ok, int gpu_slot);
void decoder_direct_gpu_done(u32 gen, u32 mask);
void decoder_watch_output(void);
void decoder_fallback_if_stalled(void);
int decoder_start(int w, int h);
u8 *decoder_buffer(u32 front, u32 len);
void decoder_push(u8 *data, u32 len, u32 ts, int is_idr, int has_config, u32 prior_len);
int decoder_room(void);
int decoder_backlog(void);
void decoder_set_cover_ts(u32 ts);
int decoder_latest_frame(u32 *seq, u32 *ts);
void decoder_stop(void);
int decoder_stopped(void);
int decoder_take_gl(int *w, int *h, decoder_image *image);
int gl_view_init(void);
int gl_view_context_ready(void);
int gl_view_failed(void);
void gl_view_place(int x, int y, int w, int h);
void gl_view_set_visible(int visible);
void gl_view_invalidate(void);
void gl_view_draw(void);
void gl_view_poll_direct(void);
int gl_view_needs_release(void);
int gl_view_release_direct(void);
void gl_view_shutdown(void);
extern volatile int gl_view_state;

void touch_on_press(u32 point);

void shell_on_frame(void);

void map_rows_to_bgra(u32 *dst0, u32 *dst1, const u8 *y0, const u8 *y1, const u8 *u, const u8 *v, int count);

void cluster_init(void);
void cluster_wake(void);
void cluster_emergency_restore(void);
int cluster_released(void);
int cluster_shutdown(u32 start);

int song_init(void);
enum { SONG_ASKED = 2 };
int song_poll(int shown, u32 now);
void song_emergency_restore(void);

extern volatile u32 menu_unknown;
extern volatile int menu_tells_speed;
void menu_init(void);
void menu_begin(void);
int menu_read(u32 at, void *to, u32 bytes);
void menu_close(void);

extern volatile int slow_on;
void slow_init(void);
void slow_switch(void);
void slow_poll(u32 now);

void dipo_emergency_restore(void);

#ifdef __cplusplus
}
#endif
