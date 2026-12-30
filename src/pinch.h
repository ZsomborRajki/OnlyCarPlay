#pragma once
#include "types.h"

typedef struct {
  u32 finger, time, down, x, y;
} touch_sample;

enum { CONTACT_MS = 150 };

typedef struct {
  u32 (*offer)(const u8 *descriptor, u32 bytes, u32 now);
  int (*accepted)(u32 connection);
  int (*report)(u32 connection, const u8 *data, u32 bytes);
  void (*close)(u32 connection);
} touch_provider;

extern touch_provider multitouch;

void pinch_init(void);
void pinch_poll(int waiting, u32 previous_session, u32 now);
void pinch_suspend(void);
void pinch_close(void);
u32 pinch_connection(void);
u32 pinch_cancel(void);
u32 pinch_update(u32 connection, const touch_sample *samples, int from, int count, int start_at, u32 now);
