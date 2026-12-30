#include "dipo.h"
#include "pinch.h"
#include "into.h"
#include "pinch_live.h"
#include "../third_party/carplay-core/core/inside.h"

#define HERE __attribute__((section(".text$in_m"), used))
#define LIB(at) (p->lib + (at))

u32 inside_on_report(inside *p, u32 *r);

/* Same entry as the library hooks in inside.c: keep the registers, then go on or return. */
#define HOOK(name, does) \
  __attribute__((naked, section(".text$in_m"), used)) void name(void) { \
    __asm__("push {r0-r11, lr}\n mov r4, sp\n bic r5, r4, #7\n mov sp, r5\n mov r1, r4\n mov r0, r12\n bl " #does "\n mov sp, r4\n mov r12, r0\n cbz r0, 1f\n pop {r0-r11, lr}\n bx r12\n 1: pop {r0-r11, pc}\n"); }

static u32 token, bound_session;
static int closed;
static u32 sample_finger, sample_time;
static u32 place_was[5];

HERE static pinch_mail *mail_from(inside *p)
{
  pinch_mail *mail;
  if (!p || p->bytes < PINCH_MAIL_BYTES) return 0;
  mail = (pinch_mail *)((u8 *)p + p->bytes - PINCH_MAIL_BYTES);
  return mail->magic == PINCH_MAIL_MAGIC ? mail : 0;
}

/* deviceEvent on the library thread. A posted app report is sent as it stands.
   Otherwise the donor hook adds the second finger from DiPO's list. */
HERE u32 pinch_on_report(inside *p, u32 *r)
{
  enum { REPORT = 2 };
  pinch_mail *mail = mail_from(p);
  if (mail && mail->live && mail->seq && p->fingers == TOLD_TWO &&
      r[1] == REPORT && !r[2] && r[14] == p->client_session) {
    u32 i, seq = mail->seq;
    for (i = 0; i < PINCH_REPORT_BYTES; i++) p->report[i] = mail->report[i];
    r[13] = PINCH_REPORT_BYTES;
    r[3] = (u32)p->report;
    mail->pending = 0;
    mail->ok = 1;
    mail->done = seq;
    return LIB(p->at.event);
  }
  return inside_on_report(p, r);
}

HOOK(pinch_report_hook, pinch_on_report)

static int mail_read(pinch_mail *mail)
{
  u32 at = into_mail();
  return at && dipo_read(at, mail, sizeof *mail) && mail->magic == PINCH_MAIL_MAGIC;
}

static int tell_place(void)
{
  u32 p[4], of[6], placed, where = into_at;
  if (!where || !dipo_st.input || !dipo_st.settings) return 0;
  if (!dipo_read(dipo_st.input + 0xC, p, 8) || !dipo_read(dipo_st.settings, p + 2, 8)) return 0;
  if (!p[2] || !p[3] || p[2] > 4096 || p[3] > 4096) return 0;
  if (place_was[4] == where && p[0] == place_was[0] && p[1] == place_was[1] &&
      p[2] == place_was[2] && p[3] == place_was[3]) return 1;
  of[0] = p[0]; of[1] = p[1]; of[2] = p[2]; of[3] = p[3];
  of[4] = (32767u << 16) / p[2];
  of[5] = (32767u << 16) / p[3];
  placed = 0;
  if (!dipo_write(where + (u32)__builtin_offsetof(inside, placed), &placed, 4)) return 0;
  if (!dipo_write(where + (u32)__builtin_offsetof(inside, area), of, sizeof of)) return 0;
  placed = 1;
  if (!dipo_write(where + (u32)__builtin_offsetof(inside, placed), &placed, 4)) return 0;
  place_was[0] = p[0]; place_was[1] = p[1]; place_was[2] = p[2]; place_was[3] = p[3];
  place_was[4] = where;
  return 1;
}

static int pass_busy(void)
{
  u32 thread = 0, hdr = 0;
  if (!dipo_st.input || !dipo_read(dipo_st.input + 8, &thread, 4) || !thread) return 0;
  return dipo_read(thread + 0x100, &hdr, 4) && hdr;
}

static int name_finger(void)
{
  if (!sample_finger || pass_busy()) return 1;
  return touch_prepare() && touch_name_finger(sample_finger, sample_time);
}

static u32 live_offer(const u8 *descriptor, u32 bytes)
{
  u32 one = 1, mail = 0;
  if (bytes != SCREEN_BYTES || !descriptor || dipo_st.session > 1) return 0;
  if (into_ready(GetTickCount()) != 1 || !(mail = into_mail())) return 0;
  if (!dipo_write(into_at + (u32)__builtin_offsetof(inside, screen), descriptor, SCREEN_BYTES)) return 0;
  if (!dipo_write(into_at + (u32)__builtin_offsetof(inside, pinch), &one, 4)) return 0;
  if (!dipo_write(mail + (u32)__builtin_offsetof(pinch_mail, live), &one, 4)) return 0;
  tell_place();
  closed = 0;
  bound_session = 0;
  token = token + 1 ? token + 1 : 1;
  return token;
}

static int live_accepted(u32 connection)
{
  u32 fingers = 0, session = 0, missed = 0;
  if (!connection || connection != token || closed || !into_at) return 0;
  tell_place();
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
  u32 at, seq, start, release;
  if (!connection || connection != token || closed || bytes != PINCH_REPORT_BYTES || !data) return 0;
  at = into_mail();
  if (!at || !mail_read(&mail) || !mail.live) return 0;
  tell_place();
  if (!dipo_write(at + (u32)__builtin_offsetof(pinch_mail, report), data, PINCH_REPORT_BYTES)) return 0;
  if (sample_finger) {
    if (!dipo_write(at + (u32)__builtin_offsetof(pinch_mail, finger), &sample_finger, 4)) return 0;
    if (!dipo_write(at + (u32)__builtin_offsetof(pinch_mail, time), &sample_time, 4)) return 0;
  }
  seq = mail.seq + 1;
  if (!dipo_write(at + (u32)__builtin_offsetof(pinch_mail, seq), &seq, 4)) return 0;
  {
    u32 pending = 1;
    if (!dipo_write(at + (u32)__builtin_offsetof(pinch_mail, pending), &pending, 4)) return 0;
  }
  if (!name_finger()) return 0;
  release = !data[1] && !data[7];
  start = GetTickCount();
  while (GetTickCount() - start < 20) {
    u32 done = 0;
    if (!dipo_read(at + (u32)__builtin_offsetof(pinch_mail, done), &done, 4)) return 0;
    if (done == seq) return 1;
    Sleep(1);
  }
  /* A drag can post the next place before the library asks again. The hook
     sends the latest report when that call arrives. A release has to land. */
  return release ? 0 : 1;
}

static void live_close(u32 connection)
{
  u32 at, zero = 0;
  (void)connection;
  closed = 1;
  bound_session = 0;
  place_was[4] = 0;
  at = into_mail();
  if (at) dipo_write(at + (u32)__builtin_offsetof(pinch_mail, live), &zero, 4);
  if (into_at) {
    dipo_write(into_at + (u32)__builtin_offsetof(inside, pinch), &zero, 4);
    dipo_write(into_at + (u32)__builtin_offsetof(inside, placed), &zero, 4);
  }
  if (!dipo_is_alive()) into_gone();
}

void pinch_live_sample(u32 finger, u32 time)
{
  if (!finger) return;
  sample_finger = finger;
  sample_time = time;
}

void pinch_live_bind(void)
{
  if (multitouch.offer || multitouch.accepted || multitouch.report || multitouch.close) return;
  multitouch.offer = live_offer;
  multitouch.accepted = live_accepted;
  multitouch.report = live_report;
  multitouch.close = live_close;
}
