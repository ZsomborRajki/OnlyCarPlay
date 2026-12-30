#pragma once
#include "types.h"

enum {
  PINCH_MAIL_BYTES = 64,
  PINCH_MAIL_MAGIC = 0x50494E43,
  PINCH_REPORT_BYTES = 12
};

typedef struct {
  u32 magic;
  u32 inside;
  u32 session_next;
  u32 sender;
  u32 thread_thunk[4];
  volatile u32 live;
  volatile u32 seq;
  volatile u32 done;
  volatile u32 ok;
  volatile u32 thread;
  u8 report[PINCH_REPORT_BYTES];
} pinch_mail;

typedef char pinch_mail_size[(sizeof(pinch_mail) == PINCH_MAIL_BYTES) ? 1 : -1];

void pinch_session_hook(void);
u32 pinch_sender(pinch_mail *mail);
void pinch_live_bind(void);
u32 into_mail(void);
