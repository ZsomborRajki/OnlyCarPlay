#include "dipo.h"
#include "pinch.h"
#include "into.h"
#include "pinch_live.h"
#include "../third_party/carplay-core/core/inside.h"

#define HERE __attribute__((section(".text$in_m"), used))
#define FN(type, at) ((type)(at))

typedef u32 (*f1)(u32);
typedef u32 (*f6)(u32, u32, u32, u32, u32, u32);
typedef u32 (*event_fn)(u32, u32, u32, u32, u32, u32);
typedef u32 (*read_fn)(u32, u32, void *, u32, u32 *);

static u32 token, bound_session;
static int closed;

HERE static pinch_mail *mail_from(inside *p)
{
  pinch_mail *mail;
  if (!p || p->bytes < PINCH_MAIL_BYTES) return 0;
  mail = (pinch_mail *)((u8 *)p + p->bytes - PINCH_MAIL_BYTES);
  return mail->magic == PINCH_MAIL_MAGIC ? mail : 0;
}

HERE static int look(inside *p, u32 at, void *to, u32 n)
{
  u32 got = 0;
  return at && FN(read_fn, p->does[DO_READ])(0x42, at, to, n, &got) && got == n;
}

HERE static u32 pinch_send(inside *p, const u8 *report)
{
  u32 client = 0, screen = 0;
  if (p->fingers != TOLD_TWO || !p->client_session) return 0;
  if (!look(p, p->lib + p->at.client, &client, 4) || !client) return 0;
  if (!look(p, client + p->at.touch, &screen, 4) || !screen) return 0;
  for (u32 i = 0; i < PINCH_REPORT_BYTES; i++) p->report[i] = report[i];
  FN(event_fn, p->lib + p->at.event)(screen, 2, 0, (u32)p->report, PINCH_REPORT_BYTES, p->client_session);
  return 1;
}

HERE u32 pinch_sender(pinch_mail *mail)
{
  inside *p = (inside *)mail->inside;
  u32 seen = mail->done;
  for (;;) {
    u32 seq = mail->seq;
    if (seq != seen) {
      u8 report[PINCH_REPORT_BYTES];
      for (u32 i = 0; i < PINCH_REPORT_BYTES; i++) report[i] = mail->report[i];
      seen = seq;
      mail->ok = mail->live ? pinch_send(p, report) : 0;
      mail->done = seq;
    } else FN(f1, p->does[DO_SLEEP])(2);
  }
}

HERE u32 pinch_session_start(inside *p)
{
  pinch_mail *mail = mail_from(p);
  if (!mail) return 0;
  if (!mail->thread)
    mail->thread = FN(f6, p->does[DO_THREAD])(0, 16384, (u32)mail->thread_thunk, (u32)mail, 0, 0);
  return mail->session_next;
}

__attribute__((naked, section(".text$in_m"), used)) void pinch_session_hook(void)
{
  __asm__(
    "push {r0-r5, r12, lr}\n"
    "mov r4, r12\n"
    "mov r0, r4\n"
    "bl pinch_session_start\n"
    "mov r5, r0\n"
    "ldr r0, [sp, #0]\n"
    "ldr r1, [sp, #4]\n"
    "ldr r2, [sp, #8]\n"
    "ldr r3, [sp, #12]\n"
    "ldr r4, [sp, #16]\n"
    "ldr r12, [sp, #24]\n"
    "cmp r5, #0\n"
    "beq 1f\n"
    "ldr lr, [sp, #28]\n"
    "push {r5}\n"
    "ldr r5, [sp, #24]\n"
    "add sp, #36\n"
    "ldr pc, [sp, #-4]\n"
    "1:\n"
    "ldr r5, [sp, #20]\n"
    "ldr lr, [sp, #28]\n"
    "add sp, #32\n"
    "bx lr\n");
}

static int mail_read(pinch_mail *mail)
{
  u32 at = into_mail();
  return at && dipo_read(at, mail, sizeof *mail) && mail->magic == PINCH_MAIL_MAGIC;
}

static u32 live_offer(const u8 *descriptor, u32 bytes)
{
  pinch_mail mail;
  u32 at, one = 1;
  if (bytes != SCREEN_BYTES || !descriptor || dipo_st.session > 1) return 0;
  if (into_ready(GetTickCount()) != 1) return 0;
  at = into_mail();
  if (!at || !mail_read(&mail)) return 0;
  if (!dipo_write(into_at + (u32)__builtin_offsetof(inside, screen), descriptor, SCREEN_BYTES)) return 0;
  if (!dipo_write(into_at + (u32)__builtin_offsetof(inside, pinch), &one, 4)) return 0;
  one = 1;
  if (!dipo_write(at + (u32)__builtin_offsetof(pinch_mail, live), &one, 4)) return 0;
  closed = 0;
  bound_session = 0;
  token = token + 1 ? token + 1 : 1;
  return token;
}

static int live_accepted(u32 connection)
{
  u32 fingers = 0, session = 0, missed = 0;
  if (!connection || connection != token || closed || !into_at) return 0;
  if (!dipo_read(into_at + (u32)__builtin_offsetof(inside, fingers), &fingers, 4)) return 0;
  if (!dipo_read(into_at + (u32)__builtin_offsetof(inside, client_session), &session, 4)) return 0;
  if (!dipo_read(into_at + (u32)__builtin_offsetof(inside, missed), &missed, 4)) return 0;
  if (fingers == TOLD_NOTHING) return -1;
  if (fingers != TOLD_TWO || !session || missed) return 0;
  if (bound_session && bound_session != session) return 0;
  bound_session = session;
  return 1;
}

static int live_report(u32 connection, const u8 *data, u32 bytes)
{
  pinch_mail mail;
  u32 at, seq, start;
  if (!connection || connection != token || closed || bytes != PINCH_REPORT_BYTES || !data) return 0;
  at = into_mail();
  if (!at || !mail_read(&mail) || !mail.live || !mail.thread) return 0;
  if (!dipo_write(at + (u32)__builtin_offsetof(pinch_mail, report), data, PINCH_REPORT_BYTES)) return 0;
  seq = mail.seq + 1;
  if (!dipo_write(at + (u32)__builtin_offsetof(pinch_mail, seq), &seq, 4)) return 0;
  start = GetTickCount();
  while (GetTickCount() - start < 20) {
    u32 done = 0, ok = 0;
    if (!dipo_read(at + (u32)__builtin_offsetof(pinch_mail, done), &done, 4)) return 0;
    if (done == seq) {
      if (!dipo_read(at + (u32)__builtin_offsetof(pinch_mail, ok), &ok, 4)) return 0;
      return ok == 1;
    }
    Sleep(1);
  }
  return 0;
}

static void live_close(u32 connection)
{
  u32 at, zero = 0;
  (void)connection;
  closed = 1;
  bound_session = 0;
  at = into_mail();
  if (at) dipo_write(at + (u32)__builtin_offsetof(pinch_mail, live), &zero, 4);
  if (into_at) dipo_write(into_at + (u32)__builtin_offsetof(inside, pinch), &zero, 4);
  if (!dipo_is_alive()) into_gone();
}

void pinch_live_bind(void)
{
  if (multitouch.offer || multitouch.accepted || multitouch.report || multitouch.close) return;
  multitouch.offer = live_offer;
  multitouch.accepted = live_accepted;
  multitouch.report = live_report;
  multitouch.close = live_close;
}
