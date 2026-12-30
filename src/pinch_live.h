#pragma once
#include "types.h"

enum {
  PINCH_MAIL_BYTES = 64,
  PINCH_MAIL_MAGIC = 0x50494E43,
  PINCH_REPORT_BYTES = 12
};

typedef struct {
  u32 magic;
  volatile u32 live;
  volatile u32 seq;
  volatile u32 done;
  volatile u32 ok;
  volatile u32 pending;
  u32 finger;
  u32 time;
  u8 report[PINCH_REPORT_BYTES];
  u32 pad[5];
} pinch_mail;

typedef char pinch_mail_size[(sizeof(pinch_mail) == PINCH_MAIL_BYTES) ? 1 : -1];

void pinch_report_hook(void);
void pinch_live_bind(void);
void pinch_live_sample(u32 finger, u32 time);
u32 into_mail(void);
