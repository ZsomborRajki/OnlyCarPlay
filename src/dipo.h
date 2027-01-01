#pragma once
#include "app.h"

enum {
  DIPO_SOUND_WAITS = 0x18C0C,
  DIPO_START = 0x41BF8,
  DIPO_SOURCE = 0x41DAC,
  DIPO_KEY = 0xBF138,
  DIPO_TEXT_END = 0xC18A4,
  DIPO_TEXT_NEW = 0xC1948,
  DIPO_WAIT = 0xC1958,
  DIPO_POST_NUMBER = 0xC1B20,
  DIPO_AWAY = 0xC2AD8,
  DIPO_STATUS = 0xC2ADC,
  DIPO_CLIENT = 0xD038C,
  DIPO_SESSION = 0xD0390,
  DIPO_ASK_KIND = 0xD0398,
  DIPO_SOUND = 0xD03A4,
  DIPO_SCREEN = 0xD03A8,
  DIPO_INPUT = 0xD03AC,
  DIPO_ASK = 0xD03B9,
  DIPO_ASK_NOT = 0xD03BC,
  DIPO_STREAM = 0xD03ED,
  DIPO_CALLS = 0xD0574
};

enum {
  PHONE_START_MS = 12000,
  STOCK_W = 748,
  STOCK_H = 480
};

enum {
  SAID_CAMERA = 0,
  SAID_CALL = 1,
  SAID_MEDIA = 2,
  SAID_CARPLAY = 3,
  SAID_OFF = 4,
  SAID_POPUP = 5,
  SAID_OTHER = 6
};

enum {
  OWNER_CAR = 0,
  OWNER_LENT = 1,
  OWNER_CALL = 2,
  OWNER_PHONE = 3
};

enum {
  DIPO_POLL_FAILED,
  DIPO_POLL_OK,
  DIPO_POLL_RIVAL
};

enum {
  DIPO_SIZES_OFF,
  DIPO_SIZES_ON,
  DIPO_SIZES_OFFERED
};

enum {
  DIPO_CLAIM_RIVAL = 2,
  DIPO_SIZE_ERR = -1,
  DIPO_SIZE_RETRY = -2,
  DIPO_UNAVAILABLE = -3,
  DIPO_COVERED = -4
};

typedef struct {
  u32 client, settings, told, screen, input, session, status, owner, stream;
  int owner_pending, selected;
} dipo_state;

enum { IPC_ROOM = 0x10400, IPC_FREE = 0, IPC_CALLED = 1, IPC_ANSWERED = 3, IPC_DONE = 4 };

typedef struct {
  u32 bytes, room, put, got, state, data[4];
} ipc_queue;

typedef struct {
  volatile ipc_queue *q;
  HANDLE map, mutex, event, wake;
} ipc_link;

extern dipo_state dipo_st;
extern u32 dipo_owned_input;
extern volatile int dipo_pending_echo;
extern u32 dipo_prev_status;
extern int dipo_taken, dipo_release_pending, dipo_own_status, dipo_resized;

void dipo_init(void);
int dipo_discover(void);
int dipo_attach(void);
int dipo_rival_running(void);
void dipo_close(void);
void dipo_release_owner(void);
int dipo_cover_last(void);
void dipo_end_left_call(u32 now);
int dipo_read(u32 addr, void *dst, u32 n);
u32 dipo_u32(u32 addr);
HANDLE dipo_process(void);
int dipo_write(u32 addr, const void *src, u32 n);
int dipo_write_u32(u32 addr, u32 v);
int dipo_status_available(u32 s);
int dipo_check_status(u32 expected, int recheck);
int dipo_poll(int refused, int recheck);
void dipo_poll_cover(void);
int dipo_read_process(HANDLE process, u32 addr, void *dst, u32 n);
int dipo_write_process(HANDLE process, u32 addr, const void *src, u32 n);
int dipo_code_is(HANDLE process, u32 at, u32 words, u32 is);
HANDLE dipo_open_program(const wchar_t *exe, u32 *pid);
int dipo_open_queue(u32 pid, ipc_link *to);
void *dipo_open_shared(const wchar_t *name, HANDLE *map_out);
int dipo_wait_mutex(HANDLE h, DWORD ms);
int dipo_ended(void);
int dipo_full_phone(void);
int dipo_ipc_news(u32 now);
void dipo_forget(void);
void dipo_track_connect(u32 now, int stabilize);
int dipo_connect_ready(u32 now);
void dipo_clear_connect(void);
int dipo_notify_screen(u32 status, u32 expected, int (*allow)(void));
int dipo_wait_status(u32 target);
int dipo_apply_sizes(int on, int allow_now, int recheck);
int dipo_place_touch_rects(const u32 rect[4], int allow_now, int recheck);
int dipo_restore_touch_rects(void);
int dipo_claim_display(int (*allow)(void));
enum dipo_prevention { DIPO_USB_CONNECT, DIPO_USB_GAP, DIPO_USB_RETURN };
int dipo_prevent_takeover(int (*allow)(void), enum dipo_prevention mode);
int dipo_yield_phone(const dipo_state *source, int *native);
int dipo_let_go(void);
void dipo_resume_factory(const dipo_state *source, int (*allow)(void));
int dipo_usb_ready(int streaming);
int dipo_adopt_display(int (*allow)(void));
void dipo_confirm_start(void);
int dipo_start_unanswered(void);
enum dipo_release_mode { DIPO_HANDOFF, DIPO_RETRY, DIPO_EXHAUSTED };
int dipo_release_display(enum dipo_release_mode mode);
int dipo_free_display(void);

void ring_init(void);
void ring_wake(void);
void ring_wait(DWORD ms);
int ring_open(void);
void ring_forget(void);
void ring_on_poll(int active, u32 stream);
void ring_set_all_policy(void);
void ring_discard(void);
void ring_reset_stream(void);
void ring_pump(u32 now);
int ring_needs_sps(void);
int ring_was_lost(void);
int ring_wakes_worker(void);
void ring_mark_fresh_key(void);
void ring_mark_covered(u32 covered_ts);
u32 ring_frames_in(void);
u32 ring_keys(void);

extern volatile int touch_forget;
int touch_start(const volatile u32 *live_since_ptr);
void touch_wake(void);
int touch_prepare(void);
